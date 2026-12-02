// Latência local dos endpoints de leitura do FP&A (cache quente após 1 aquecimento).
// Uso: BASE_URL=http://localhost:4100 FPA_DEMO_PASSWORD=... node scripts/fpa-latency.mjs [N] [saida.json]
import fs from "node:fs";
import os from "node:os";

const BASE = process.env.BASE_URL ?? "http://localhost:4100";
const N = Number(process.argv[2] ?? 100);
const out = process.argv[3];
const tok = (await (await fetch(BASE + "/auth/login", { method: "POST", headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ email: "viewer@retentiq.dev", password: process.env.FPA_DEMO_PASSWORD }) })).json()).token;
const paths = ["/api/fpa/v1/cases", "/api/fpa/v1/lab_omni_brl/snapshots/overview", "/api/fpa/v1/lab_omni_brl/snapshots/pnl",
  "/api/fpa/v1/lab_omni_brl/snapshots/variance", "/api/fpa/v1/olist_brl/snapshots/overview", "/api/fpa/v1/cvm_public_brl/snapshots/benchmark"];
const q = (arr, p) => arr[Math.min(arr.length - 1, Math.floor(p * arr.length))];
const results = [];
// O rate limit global da API é 120 req/min: N ≤ 100 por endpoint e pausa de 61 s entre endpoints,
// e TODA resposta precisa ser 200 (um 429 invalidaria a medição — bug real da 1ª versão deste script).
for (const [idx, p] of paths.entries()) {
  if (idx > 0) await new Promise((r) => setTimeout(r, 61_000));
  const h = { Authorization: `Bearer ${tok}` };
  const r0 = await fetch(BASE + p, { headers: h });
  if (r0.status !== 200) throw new Error(`${p}: aquecimento devolveu ${r0.status}`);
  const bytes = (await r0.arrayBuffer()).byteLength;
  const ts = [];
  for (let i = 0; i < N; i++) {
    const t = performance.now();
    const r = await fetch(BASE + p, { headers: h });
    await r.arrayBuffer();
    if (r.status !== 200) throw new Error(`${p}: requisição ${i} devolveu ${r.status}`);
    ts.push(performance.now() - t);
  }
  ts.sort((a, b) => a - b);
  results.push({ path: p, n: N, bytes, p50_ms: +q(ts, 0.5).toFixed(1), p95_ms: +q(ts, 0.95).toFixed(1), max_ms: +ts.at(-1).toFixed(1) });
  console.log(results.at(-1));
}
const env = { cpu: os.cpus()[0]?.model, cores: os.cpus().length, ram_gb: +(os.totalmem() / 1e9).toFixed(1), node: process.version,
  platform: `${os.platform()} ${os.release()}`, note: "cliente e servidor na mesma máquina; requisições sequenciais; SQLite em pasta do Google Drive" };
if (out) fs.writeFileSync(out, JSON.stringify({ generated_at: new Date().toISOString(), env, results }, null, 2));
