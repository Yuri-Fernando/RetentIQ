import { Router, type NextFunction, type Response } from "express";
import fs from "node:fs";
import path from "node:path";
import { z } from "zod";
import type { AuthedRequest } from "../middleware/auth";
import {
  FpaUnavailable, getSnapshot, isCaseId, isSnapshotKey, listCases, listRuns, planVersions, qualityChecks, sources,
  type CaseId,
} from "../fpa/fpaDb";
import { audit, events, getStateDb, now } from "../fpa/fpaState";
import { getJob, JobFailed, runJob } from "../fpa/pythonJobs";
import { requirePermission } from "../fpa/rbac";
import {
  actionTransition, budgetTransition, closeTransition, WorkflowError, type ActionStatus, type BudgetAction,
  type BudgetStatus, type CloseStatus,
} from "../fpa/workflow";

/**
 * Retail FP&A — /api/fpa/v1 (ver docs/fpa/API.md). Toda rota exige JWT (montada atrás
 * de requireAuth) e uma permissão. Os números vêm de snapshots publicados pelo motor
 * Python; what-if, importação e rechecagem de fechamento rodam como jobs Python.
 */
export const fpaRouter = Router();

const LAB: CaseId = "lab_omni_brl";
const EXPORT_DIR = path.resolve(__dirname, "../../", process.env.FPA_EXPORT_DIR ?? "../../data-platform/warehouse/fpa_exports");

type Handler = (req: AuthedRequest, res: Response) => unknown | Promise<unknown>;
const wrap = (fn: Handler) => (req: AuthedRequest, res: Response, next: NextFunction) =>
  Promise.resolve(fn(req, res)).catch(next);

function caseParam(req: AuthedRequest, res: Response): CaseId | null {
  const c = req.params.caseId;
  if (!isCaseId(c)) {
    res.status(404).json({ error: "Caso desconhecido." });
    return null;
  }
  return c;
}

const actor = (req: AuthedRequest) => ({ email: req.user!.email, role: req.user!.role });

// ------------------------------------------------------------------ leitura

fpaRouter.get("/me", requirePermission("read"), (req: AuthedRequest, res) => res.json(req.user));

fpaRouter.get("/cases", requirePermission("read"), wrap((_req, res) => res.json(listCases())));

fpaRouter.get("/:caseId/snapshots/:key", requirePermission("read"), wrap((req, res) => {
  const c = caseParam(req, res);
  if (!c) return;
  const key = req.params.key;
  if (!isSnapshotKey(key)) return res.status(404).json({ error: "Snapshot desconhecido." });
  const snap = getSnapshot(c, key);
  if (!snap) return res.status(404).json({ error: `Snapshot '${key}' indisponível para ${c}.`, na: true });
  res.setHeader("X-FPA-Run-Id", snap.run_id);
  res.json({ case_id: c, key, run_id: snap.run_id, created_at: snap.created_at, origin: snap.origin, data: snap.payload });
}));

fpaRouter.get("/:caseId/runs", requirePermission("read"), wrap((req, res) => {
  const c = caseParam(req, res);
  if (!c) return;
  const runs = listRuns(c) as any[];
  res.json(runs.map((r) => ({ ...r, checks: qualityChecks(r.run_id) })));
}));

fpaRouter.get("/:caseId/sources", requirePermission("read"), wrap((req, res) => {
  const c = caseParam(req, res);
  if (!c) return;
  res.json(sources(c));
}));

// ------------------------------------------------------------------ what-if

const overridesSchema = z.object({
  volume_change: z.number().min(-0.5).max(1).optional(),
  price_change: z.number().min(-0.5).max(0.5).optional(),
  cost_change: z.number().min(-0.5).max(0.5).optional(),
  discount_rate_delta: z.number().min(-0.2).max(0.3).optional(),
  opex_change: z.number().min(-0.5).max(0.5).optional(),
  volume_growth_by_category: z.record(z.string().max(60), z.number().min(-0.5).max(1)).optional(),
}).strict();
const versionId = z.string().regex(/^[A-Z0-9][A-Z0-9-]{1,30}$/);

function idemKey(req: AuthedRequest): string | undefined {
  const k = req.header("Idempotency-Key");
  return k && /^[A-Za-z0-9_-]{8,64}$/.test(k) ? `${req.user!.email}:${k}` : undefined;
}

function sendJobError(res: Response, err: unknown) {
  if (err instanceof JobFailed) return res.status(err.status).json({ error: err.message, job_id: err.jobId });
  throw err;
}

fpaRouter.post("/lab_omni_brl/scenarios", requirePermission("scenario:run"), wrap(async (req, res) => {
  const body = z.object({ base_version: versionId, overrides: overridesSchema }).safeParse(req.body);
  if (!body.success) return res.status(400).json({ error: "Payload inválido", details: body.error.flatten() });
  try {
    const r = await runJob("scenario", { case_id: LAB, ...body.data }, req.user!.email, idemKey(req));
    res.json({ job_id: r.jobId, replayed: r.replayed, result: r.result });
  } catch (e) {
    sendJobError(res, e);
  }
}));

const campaignInputs = z.object({
  baseline_units: z.number().min(0).max(1e9),
  uplift_pct: z.number().min(-0.9).max(5),
  list_price: z.number().min(0.01).max(1e7),
  discount_pct: z.number().min(0).max(0.95),
  unit_cost: z.number().min(0).max(1e7),
  tax_rate: z.number().min(0).max(0.6).optional(),
  variable_cost_pct: z.number().min(0).max(0.9).optional(),
  return_rate: z.number().min(0).max(0.9).optional(),
  cannibalization_pct: z.number().min(0).max(1).optional(),
  media_cost: z.number().min(0).max(1e10).optional(),
  fixed_incremental_cost: z.number().min(0).max(1e10).optional(),
  baseline_discount_pct: z.number().min(0).max(0.95).optional(),
}).strict();

fpaRouter.post("/campaign-simulations", requirePermission("scenario:run"), wrap(async (req, res) => {
  const body = z.object({ inputs: campaignInputs }).strict().safeParse(req.body);
  if (!body.success) return res.status(400).json({ error: "Payload inválido", details: body.error.flatten() });
  try {
    const r = await runJob("campaign", body.data, req.user!.email, idemKey(req));
    res.json({ job_id: r.jobId, result: r.result });
  } catch (e) {
    sendJobError(res, e);
  }
}));

fpaRouter.get("/jobs/:id", requirePermission("read"), (req: AuthedRequest, res) => {
  const id = Number(req.params.id);
  const j = Number.isInteger(id) ? getJob(id) : null;
  if (!j) return res.status(404).json({ error: "Job não encontrado." });
  res.json(j);
});

// ------------------------------------------------------------------ budget

const budgetRow = (id: number) => getStateDb().prepare("SELECT * FROM budget_versions WHERE id = ? AND case_id = ?").get(id, LAB) as any;
const publicBudget = (b: any) => b && ({ ...b, overrides: JSON.parse(b.overrides_json), result: b.result_json ? JSON.parse(b.result_json) : null, overrides_json: undefined, result_json: undefined });

fpaRouter.get("/lab_omni_brl/budgets", requirePermission("read"), wrap((_req, res) => {
  const engine = planVersions(LAB);
  const ui = (getStateDb().prepare("SELECT * FROM budget_versions WHERE case_id = ? ORDER BY id DESC").all(LAB) as any[])
    .map((b) => ({ ...publicBudget(b), result: undefined }));
  res.json({ engine_versions: engine, workflow_versions: ui });
}));

fpaRouter.get("/lab_omni_brl/budgets/:id", requirePermission("read"), (req: AuthedRequest, res) => {
  const b = budgetRow(Number(req.params.id));
  if (!b) return res.status(404).json({ error: "Versão não encontrada." });
  res.json({ ...publicBudget(b), events: events("budget", b.id) });
});

const createBudget = z.object({
  name: z.string().trim().min(3).max(80),
  base_version: versionId,
  overrides: overridesSchema,
  revision_of: z.number().int().positive().optional(),
}).strict();

fpaRouter.post("/lab_omni_brl/budgets", requirePermission("budget:edit"), wrap(async (req, res) => {
  const body = createBudget.safeParse(req.body);
  if (!body.success) return res.status(400).json({ error: "Payload inválido", details: body.error.flatten() });
  const base = (planVersions(LAB) as any[]).find((v) => v.version_id === body.data.base_version);
  if (!base) return res.status(404).json({ error: "Versão base inexistente no motor." });
  try {
    const r = await runJob("scenario", { case_id: LAB, base_version: body.data.base_version, overrides: body.data.overrides },
      req.user!.email, idemKey(req));
    const t = now();
    const info = getStateDb().prepare(
      "INSERT INTO budget_versions (case_id, name, base_version, status, overrides_json, result_json, result_run_job, revision_of, created_by, created_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)"
    ).run(LAB, body.data.name, body.data.base_version, "draft", JSON.stringify(body.data.overrides), JSON.stringify(r.result),
      r.jobId, body.data.revision_of ?? null, req.user!.email, t, t);
    const id = Number(info.lastInsertRowid);
    audit("budget", id, "create", actor(req), null, "draft", { base_version: body.data.base_version, overrides: body.data.overrides, job_id: r.jobId });
    res.status(201).json(publicBudget(budgetRow(id)));
  } catch (e) {
    sendJobError(res, e);
  }
}));

fpaRouter.patch("/lab_omni_brl/budgets/:id", requirePermission("budget:edit"), wrap(async (req, res) => {
  const b = budgetRow(Number(req.params.id));
  if (!b) return res.status(404).json({ error: "Versão não encontrada." });
  const body = z.object({ overrides: overridesSchema }).strict().safeParse(req.body);
  if (!body.success) return res.status(400).json({ error: "Payload inválido", details: body.error.flatten() });
  try {
    budgetTransition(b, "edit", actor(req));
    const r = await runJob("scenario", { case_id: LAB, base_version: b.base_version, overrides: body.data.overrides }, req.user!.email);
    getStateDb().prepare("UPDATE budget_versions SET overrides_json=?, result_json=?, result_run_job=?, updated_at=? WHERE id=? AND status='draft'")
      .run(JSON.stringify(body.data.overrides), JSON.stringify(r.result), r.jobId, now(), b.id);
    audit("budget", b.id, "edit", actor(req), "draft", "draft", { overrides: body.data.overrides, job_id: r.jobId });
    res.json(publicBudget(budgetRow(b.id)));
  } catch (e) {
    if (e instanceof WorkflowError) return res.status(e.status).json({ error: e.message });
    sendJobError(res, e);
  }
}));

for (const action of ["submit", "approve", "reject", "lock"] as BudgetAction[]) {
  const perm = action === "submit" ? "budget:submit" : "budget:approve";
  fpaRouter.post(`/lab_omni_brl/budgets/:id/${action}`, requirePermission(perm), (req: AuthedRequest, res) => {
    const b = budgetRow(Number(req.params.id));
    if (!b) return res.status(404).json({ error: "Versão não encontrada." });
    const reason = typeof req.body?.reason === "string" ? req.body.reason.slice(0, 500) : undefined;
    if (action === "reject" && (!reason || reason.trim().length < 5)) {
      return res.status(400).json({ error: "Rejeição exige motivo." });
    }
    try {
      const to: BudgetStatus = budgetTransition(b, action, actor(req));
      getStateDb().prepare("UPDATE budget_versions SET status=?, updated_at=? WHERE id=?").run(to, now(), b.id);
      audit("budget", b.id, action, actor(req), b.status, to, reason ? { reason } : undefined);
      res.json(publicBudget(budgetRow(b.id)));
    } catch (e) {
      if (e instanceof WorkflowError) return res.status(e.status).json({ error: e.message });
      throw e;
    }
  });
}

fpaRouter.post("/lab_omni_brl/budgets/import", requirePermission("budget:edit"), wrap(async (req, res) => {
  const body = z.object({
    filename: z.string().max(120).regex(/\.xlsx$/i),
    content_base64: z.string().max(1_400_000),
  }).strict().safeParse(req.body);
  if (!body.success) return res.status(400).json({ error: "Envie {filename: *.xlsx, content_base64} (até 1 MB)." });
  try {
    const r = await runJob("import-assumptions", body.data, req.user!.email);
    res.json({ job_id: r.jobId, ...r.result });
  } catch (e) {
    sendJobError(res, e);
  }
}));

// ------------------------------------------------------------------ fechamento (laboratório)

const periodRe = /^20\d{2}-(0[1-9]|1[0-2])$/;

function closeState(period: string): { status: CloseStatus; last_check: any } {
  const row = getStateDb().prepare("SELECT status, last_check_json FROM close_runs WHERE case_id=? AND period=?").get(LAB, period) as any;
  return { status: (row?.status ?? "open") as CloseStatus, last_check: row?.last_check_json ? JSON.parse(row.last_check_json) : null };
}

function saveClose(period: string, status: CloseStatus, check: any, who: string) {
  getStateDb().prepare(
    `INSERT INTO close_runs (case_id, period, status, last_check_json, updated_by, updated_at) VALUES (?,?,?,?,?,?)
     ON CONFLICT(case_id, period) DO UPDATE SET status=excluded.status, last_check_json=COALESCE(excluded.last_check_json, close_runs.last_check_json), updated_by=excluded.updated_by, updated_at=excluded.updated_at`
  ).run(LAB, period, status, check ? JSON.stringify(check) : null, who, now());
}

fpaRouter.get("/lab_omni_brl/close-runs", requirePermission("read"), wrap((_req, res) => {
  const snap = getSnapshot(LAB, "closing");
  const summary = ((snap?.payload as any)?.summary ?? []) as any[];
  const state = new Map((getStateDb().prepare("SELECT period, status, updated_by, updated_at FROM close_runs WHERE case_id=?").all(LAB) as any[]).map((r) => [r.period, r]));
  res.json({
    run_id: snap?.run_id,
    periods: summary.map((s) => ({ ...s, engine_status: s.status, workflow: state.get(s.period) ?? { status: "open" } })),
    proposals: (snap?.payload as any)?.proposals ?? [],
  });
}));

fpaRouter.get("/lab_omni_brl/close-runs/:period", requirePermission("read"), (req: AuthedRequest, res) => {
  const p = req.params.period;
  if (!periodRe.test(p)) return res.status(400).json({ error: "Período inválido." });
  const adjustments = getStateDb().prepare("SELECT * FROM close_adjustments WHERE case_id=? AND period=? ORDER BY id").all(LAB, p);
  const snap = getSnapshot(LAB, "closing");
  res.json({ period: p, ...closeState(p), engine_checks: (snap?.payload as any)?.detail?.[p] ?? null, adjustments, events: events("close", p) });
});

const adjustmentSchema = z.object({
  account_code: z.string().regex(/^[0-9](\.[0-9]{1,2}){1,3}$/),
  debit_cents: z.number().int().min(0).max(1e13),
  credit_cents: z.number().int().min(0).max(1e13),
  reason: z.string().trim().min(5).max(300),
}).strict();

fpaRouter.post("/lab_omni_brl/close-runs/:period/adjustments", requirePermission("close:prepare"), (req: AuthedRequest, res) => {
  const p = req.params.period;
  if (!periodRe.test(p)) return res.status(400).json({ error: "Período inválido." });
  if (closeState(p).status === "closed") return res.status(409).json({ error: "Período fechado: reabra antes de ajustar." });
  const items = z.array(adjustmentSchema).min(1).max(20).safeParse(req.body?.lines);
  if (!items.success) return res.status(400).json({ error: "Linhas de ajuste inválidas", details: items.error.flatten() });
  const deb = items.data.reduce((s, l) => s + l.debit_cents, 0);
  const cred = items.data.reduce((s, l) => s + l.credit_cents, 0);
  if (deb !== cred) return res.status(400).json({ error: `Ajuste desbalanceado: débito ${deb} ≠ crédito ${cred}.` });
  const ins = getStateDb().prepare("INSERT INTO close_adjustments (case_id, period, account_code, debit_cents, credit_cents, reason, status, author, created_at) VALUES (?,?,?,?,?,?,?,?,?)");
  const ids = items.data.map((l) => Number(ins.run(LAB, p, l.account_code, l.debit_cents, l.credit_cents, l.reason, "proposed", req.user!.email, now()).lastInsertRowid));
  audit("close", p, "adjustment_proposed", actor(req), null, null, { ids, lines: items.data });
  res.status(201).json({ ids });
});

fpaRouter.post("/lab_omni_brl/close-runs/:period/adjustments/:id/:decision", requirePermission("close:approve"), (req: AuthedRequest, res) => {
  const p = req.params.period;
  const decision = req.params.decision;
  if (!periodRe.test(p) || !["approve", "reject"].includes(decision)) return res.status(400).json({ error: "Requisição inválida." });
  const a = getStateDb().prepare("SELECT * FROM close_adjustments WHERE id=? AND case_id=? AND period=?").get(Number(req.params.id), LAB, p) as any;
  if (!a) return res.status(404).json({ error: "Ajuste não encontrado." });
  if (a.status !== "proposed") return res.status(409).json({ error: "Ajuste já decidido." });
  if (a.author === req.user!.email) return res.status(403).json({ error: "Segregação de funções: o autor não aprova o próprio ajuste." });
  const to = decision === "approve" ? "approved" : "rejected";
  getStateDb().prepare("UPDATE close_adjustments SET status=?, approved_by=? WHERE id=?").run(to, req.user!.email, a.id);
  audit("adjustment", a.id, decision, actor(req), "proposed", to, { period: p });
  res.json({ id: a.id, status: to });
});

fpaRouter.post("/lab_omni_brl/close-runs/:period/validate", requirePermission("close:prepare"), wrap(async (req, res) => {
  const p = req.params.period;
  if (!periodRe.test(p)) return res.status(400).json({ error: "Período inválido." });
  const st = closeState(p);
  const adj = getStateDb().prepare("SELECT account_code, debit_cents, credit_cents, reason, author FROM close_adjustments WHERE case_id=? AND period=? AND status='approved'").all(LAB, p);
  try {
    closeTransition(st.status, "validate", req.user!.role, { can_close: false, critical_failures: [] }); // checa papel/estado antes do job
    const r = await runJob("close-recheck", { case_id: LAB, period: p, adjustments: adj }, req.user!.email);
    const to = closeTransition(st.status, "validate", req.user!.role, r.result);
    saveClose(p, to, r.result, req.user!.email);
    audit("close", p, "validate", actor(req), st.status, to, { job_id: r.jobId, critical_failures: r.result.critical_failures, approved_adjustments: adj.length });
    res.json({ period: p, status: to, check: r.result });
  } catch (e) {
    if (e instanceof WorkflowError) return res.status(e.status).json({ error: e.message });
    sendJobError(res, e);
  }
}));

for (const action of ["close", "reopen"] as const) {
  fpaRouter.post(`/lab_omni_brl/close-runs/:period/${action}`, requirePermission(action === "close" ? "close:approve" : "close:reopen"), (req: AuthedRequest, res) => {
    const p = req.params.period;
    if (!periodRe.test(p)) return res.status(400).json({ error: "Período inválido." });
    const st = closeState(p);
    const reason = typeof req.body?.reason === "string" ? req.body.reason.slice(0, 500) : undefined;
    try {
      const to = closeTransition(st.status, action, req.user!.role, st.last_check, reason);
      saveClose(p, to, null, req.user!.email);
      audit("close", p, action, actor(req), st.status, to, reason ? { reason } : undefined);
      res.json({ period: p, status: to });
    } catch (e) {
      if (e instanceof WorkflowError) return res.status(e.status).json({ error: e.message });
      throw e;
    }
  });
}

// ------------------------------------------------------------------ ações (business partnering, simulado)

const actionCreate = z.object({
  kpi: z.string().trim().min(2).max(80),
  period: z.string().regex(periodRe).optional(),
  title: z.string().trim().min(5).max(200),
  hypothesis: z.string().max(1000).optional(),
  owner: z.string().max(120).optional(),
  due_date: z.string().regex(/^\d{4}-\d{2}-\d{2}$/).optional(),
  impact_estimated_cents: z.number().int().optional(),
}).strict();

fpaRouter.get("/:caseId/actions", requirePermission("read"), (req: AuthedRequest, res) => {
  const c = caseParam(req, res);
  if (!c) return;
  res.json(getStateDb().prepare("SELECT * FROM actions WHERE case_id=? ORDER BY id DESC").all(c));
});

fpaRouter.post("/:caseId/actions", requirePermission("actions:write"), (req: AuthedRequest, res) => {
  const c = caseParam(req, res);
  if (!c) return;
  const body = actionCreate.safeParse(req.body);
  if (!body.success) return res.status(400).json({ error: "Payload inválido", details: body.error.flatten() });
  const t = now();
  const d = body.data;
  const info = getStateDb().prepare(
    "INSERT INTO actions (case_id, kpi, period, title, hypothesis, owner, due_date, status, impact_estimated_cents, created_by, created_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)"
  ).run(c, d.kpi, d.period ?? null, d.title, d.hypothesis ?? null, d.owner ?? null, d.due_date ?? null, "aberta", d.impact_estimated_cents ?? null, req.user!.email, t, t);
  audit("action", Number(info.lastInsertRowid), "create", actor(req), null, "aberta", d);
  res.status(201).json(getStateDb().prepare("SELECT * FROM actions WHERE id=?").get(info.lastInsertRowid));
});

const actionPatch = z.object({
  status: z.enum(["aberta", "em_andamento", "concluida", "cancelada"]).optional(),
  owner: z.string().max(120).optional(),
  due_date: z.string().regex(/^\d{4}-\d{2}-\d{2}$/).optional(),
  evidence: z.string().max(2000).optional(),
  confirmed_cause: z.string().max(1000).optional(),
  impact_actual_cents: z.number().int().optional(),
}).strict();

fpaRouter.patch("/:caseId/actions/:id", requirePermission("actions:write"), (req: AuthedRequest, res) => {
  const c = caseParam(req, res);
  if (!c) return;
  const a = getStateDb().prepare("SELECT * FROM actions WHERE id=? AND case_id=?").get(Number(req.params.id), c) as any;
  if (!a) return res.status(404).json({ error: "Ação não encontrada." });
  const body = actionPatch.safeParse(req.body);
  if (!body.success) return res.status(400).json({ error: "Payload inválido", details: body.error.flatten() });
  const d = body.data;
  try {
    const evidence = d.evidence ?? a.evidence;
    const status = d.status ? actionTransition(a.status as ActionStatus, d.status, evidence) : a.status;
    getStateDb().prepare(
      "UPDATE actions SET status=?, owner=COALESCE(?,owner), due_date=COALESCE(?,due_date), evidence=COALESCE(?,evidence), confirmed_cause=COALESCE(?,confirmed_cause), impact_actual_cents=COALESCE(?,impact_actual_cents), updated_at=? WHERE id=?"
    ).run(status, d.owner ?? null, d.due_date ?? null, d.evidence ?? null, d.confirmed_cause ?? null, d.impact_actual_cents ?? null, now(), a.id);
    audit("action", a.id, "update", actor(req), a.status, status, d);
    res.json(getStateDb().prepare("SELECT * FROM actions WHERE id=?").get(a.id));
  } catch (e) {
    if (e instanceof WorkflowError) return res.status(e.status).json({ error: e.message });
    throw e;
  }
});

fpaRouter.get("/:caseId/actions/:id/comments", requirePermission("read"), (req: AuthedRequest, res) => {
  const c = caseParam(req, res);
  if (!c) return;
  const a = getStateDb().prepare("SELECT id FROM actions WHERE id=? AND case_id=?").get(Number(req.params.id), c);
  if (!a) return res.status(404).json({ error: "Ação não encontrada." });
  res.json({ comments: getStateDb().prepare("SELECT * FROM action_comments WHERE action_id=? ORDER BY id").all(Number(req.params.id)),
    events: events("action", Number(req.params.id)) });
});

fpaRouter.post("/:caseId/actions/:id/comments", requirePermission("comment"), (req: AuthedRequest, res) => {
  const c = caseParam(req, res);
  if (!c) return;
  const a = getStateDb().prepare("SELECT id FROM actions WHERE id=? AND case_id=?").get(Number(req.params.id), c);
  if (!a) return res.status(404).json({ error: "Ação não encontrada." });
  const body = z.object({ message: z.string().trim().min(1).max(2000) }).strict().safeParse(req.body);
  if (!body.success) return res.status(400).json({ error: "Comentário inválido." });
  getStateDb().prepare("INSERT INTO action_comments (action_id, author, message, created_at) VALUES (?,?,?,?)").run(Number(req.params.id), req.user!.email, body.data.message, now());
  res.status(201).json({ ok: true });
});

// ------------------------------------------------------------------ exportações

fpaRouter.get("/exports", requirePermission("read"), (_req: AuthedRequest, res) => {
  const mf = path.join(EXPORT_DIR, "export_manifest.json");
  if (!fs.existsSync(mf)) return res.status(404).json({ error: "Nenhuma exportação gerada. Rode: python data-platform/fpa/cli.py export" });
  res.json(JSON.parse(fs.readFileSync(mf, "utf-8")));
});

fpaRouter.get("/exports/file", requirePermission("read"), (req: AuthedRequest, res) => {
  // só arquivos listados no manifest (sem caminho arbitrário, sem expor diretório)
  const mf = path.join(EXPORT_DIR, "export_manifest.json");
  if (!fs.existsSync(mf)) return res.status(404).json({ error: "Nenhuma exportação gerada." });
  const wanted = String(req.query.path ?? "");
  const entry = (JSON.parse(fs.readFileSync(mf, "utf-8")).files as any[]).find((f) => f.path === wanted);
  if (!entry) return res.status(404).json({ error: "Arquivo não listado no manifesto." });
  const full = path.resolve(EXPORT_DIR, entry.path);
  if (!full.startsWith(EXPORT_DIR + path.sep)) return res.status(400).json({ error: "Caminho inválido." });
  res.download(full, path.basename(full));
});

// ------------------------------------------------------------------ erros

// eslint-disable-next-line @typescript-eslint/no-unused-vars
fpaRouter.use((err: Error, _req: AuthedRequest, res: Response, _next: NextFunction) => {
  if (err instanceof FpaUnavailable) return res.status(503).json({ error: err.message });
  console.error("[fpa] erro:", err);
  res.status(500).json({ error: "Erro interno no módulo FP&A." });
});
