import { execFile } from "node:child_process";
import path from "node:path";
import { FPA_DB_PATH } from "./fpaDb";
import { getStateDb, now } from "./fpaState";

/**
 * Executor de jobs do motor Python (ADR-005 §5): `execFile` SEM shell, argumentos
 * fixos (o usuário nunca controla o comando), payload JSON já validado por zod e
 * enviado por stdin, timeout, limite de saída e concorrência máxima. Cada job fica
 * registrado (queued → running → succeeded/failed) com idempotency key opcional.
 */
const PYTHON_BIN = process.env.FPA_PYTHON_BIN ?? "python";
const CLI = path.resolve(__dirname, "../../../../data-platform/fpa/cli.py");
const TIMEOUT_MS = Number(process.env.FPA_JOB_TIMEOUT_MS ?? 180_000);
const MAX_CONCURRENT = Number(process.env.FPA_MAX_CONCURRENT_JOBS ?? 2);
const KINDS = ["scenario", "close-recheck", "import-assumptions", "campaign"] as const;
export type JobKind = (typeof KINDS)[number];

let running = 0;

export class JobFailed extends Error {
  constructor(message: string, public readonly jobId: number, public readonly status = 422) {
    super(message);
  }
}

function runCli(kind: JobKind, payload: unknown): Promise<{ code: number; stdout: string; stderr: string }> {
  return new Promise((resolve) => {
    const child = execFile(
      PYTHON_BIN,
      [CLI, kind, "--db", FPA_DB_PATH],
      { timeout: TIMEOUT_MS, maxBuffer: 20 * 1024 * 1024, windowsHide: true, env: { ...process.env, PYTHONIOENCODING: "utf-8" } },
      (err, stdout, stderr) => {
        const code = err ? (typeof (err as any).code === "number" ? (err as any).code : 1) : 0;
        resolve({ code, stdout: String(stdout), stderr: String(stderr) });
      }
    );
    child.stdin?.end(JSON.stringify(payload));
  });
}

export async function runJob(kind: JobKind, payload: unknown, actor: string, idempotencyKey?: string) {
  if (!KINDS.includes(kind)) throw new Error("tipo de job inválido");
  const db = getStateDb();
  if (idempotencyKey) {
    const prev = db.prepare("SELECT id, status, result_json, error FROM jobs WHERE idempotency_key = ?").get(idempotencyKey) as any;
    if (prev) {
      if (prev.status === "succeeded") return { jobId: prev.id, result: JSON.parse(prev.result_json), replayed: true };
      if (prev.status === "failed") throw new JobFailed(prev.error ?? "job falhou", prev.id);
      throw new JobFailed("job com esta chave ainda em execução", prev.id, 409);
    }
  }
  const info = db
    .prepare("INSERT INTO jobs (kind, status, idempotency_key, payload_json, created_by, created_at) VALUES (?,?,?,?,?,?)")
    .run(kind, "queued", idempotencyKey ?? null, JSON.stringify(payload), actor, now());
  const jobId = Number(info.lastInsertRowid);
  if (running >= MAX_CONCURRENT) {
    db.prepare("UPDATE jobs SET status='failed', error=?, finished_at=? WHERE id=?").run("fila cheia: tente novamente", now(), jobId);
    throw new JobFailed("Muitos cálculos em andamento; tente novamente em instantes.", jobId, 429);
  }
  running += 1;
  const t0 = Date.now();
  db.prepare("UPDATE jobs SET status='running' WHERE id=?").run(jobId);
  try {
    const { code, stdout, stderr } = await runCli(kind, payload);
    let parsed: any = null;
    try {
      parsed = JSON.parse(stdout.trim().split("\n").pop() ?? "null");
    } catch {
      parsed = null;
    }
    if (code !== 0 || !parsed || parsed.error) {
      // mensagem de validação do motor (exit 3) é segura para o usuário; stack trace não é exposto
      const msg = parsed?.error ?? (code === 3 ? "payload rejeitado" : "falha no motor de cálculo");
      db.prepare("UPDATE jobs SET status='failed', error=?, finished_at=?, duration_ms=? WHERE id=?").run(msg, now(), Date.now() - t0, jobId);
      if (code !== 3) console.error(`[fpa-job ${jobId}] exit ${code}:`, stderr.slice(-2000));
      throw new JobFailed(msg, jobId, code === 3 ? 422 : 500);
    }
    db.prepare("UPDATE jobs SET status='succeeded', result_json=?, finished_at=?, duration_ms=? WHERE id=?")
      .run(JSON.stringify(parsed), now(), Date.now() - t0, jobId);
    return { jobId, result: parsed, replayed: false };
  } finally {
    running -= 1;
  }
}

export function getJob(id: number) {
  return getStateDb().prepare("SELECT id, kind, status, error, created_by, created_at, finished_at, duration_ms FROM jobs WHERE id = ?").get(id);
}
