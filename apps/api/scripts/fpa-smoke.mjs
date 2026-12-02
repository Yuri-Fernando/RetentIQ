// Smoke test ponta a ponta da API FP&A (servidor já rodando).
// Uso: BASE_URL=http://localhost:4100 FPA_DEMO_PASSWORD=... node scripts/fpa-smoke.mjs [saida.json]
// Percorre: login por papel → snapshots dos 4 casos → what-if → budget draft/submit/approve/lock
// (com negações de RBAC e SoD) → fechamento bloqueado → ajuste → aprovação → validação → fechamento →
// reabertura → ações → exportações. Grava cada passo (status HTTP e resumo) em JSON.
import fs from "node:fs";

const BASE = process.env.BASE_URL ?? "http://localhost:4100";
const PWD = process.env.FPA_DEMO_PASSWORD;
const out = process.argv[2];
if (!PWD) {
  console.error("defina FPA_DEMO_PASSWORD");
  process.exit(2);
}
const steps = [];
let failures = 0;

async function call(name, method, path, token, body, expect) {
  const t0 = Date.now();
  const res = await fetch(BASE + path, {
    method,
    headers: { "Content-Type": "application/json", ...(token ? { Authorization: `Bearer ${token}` } : {}) },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const text = await res.text();
  let json = null;
  try { json = JSON.parse(text); } catch { /* não JSON */ }
  const ok = Array.isArray(expect) ? expect.includes(res.status) : res.status === expect;
  if (!ok) failures += 1;
  steps.push({ name, method, path, status: res.status, expected: expect, ok, ms: Date.now() - t0,
    summary: json?.error ?? (json && typeof json === "object" ? Object.keys(json).slice(0, 6).join(",") : text.slice(0, 80)) });
  console.log(`${ok ? "OK  " : "FAIL"} ${res.status} ${method} ${path} — ${name}`);
  return json;
}

const login = async (email) => (await call(`login ${email}`, "POST", "/auth/login", null, { email, password: PWD }, 200)).token;

const analyst = await login("analista@retentiq.dev");
const manager = await login("gestor@retentiq.dev");
const controller = await login("controller@retentiq.dev");
const viewer = await login("viewer@retentiq.dev");
await call("login com senha errada", "POST", "/auth/login", null, { email: "viewer@retentiq.dev", password: "x" }, 401);
await call("sem token", "GET", "/api/fpa/v1/cases", null, undefined, 401);

const cases = await call("lista de casos", "GET", "/api/fpa/v1/cases", viewer, undefined, 200);
for (const c of ["lab_omni_brl", "olist_brl", "uci_gbp", "cvm_public_brl"]) {
  await call(`meta ${c}`, "GET", `/api/fpa/v1/${c}/snapshots/meta`, viewer, undefined, 200);
}
await call("overview lab", "GET", "/api/fpa/v1/lab_omni_brl/snapshots/overview", viewer, undefined, 200);
await call("budget N/A no Olist (sem snapshot)", "GET", "/api/fpa/v1/olist_brl/snapshots/budget", viewer, undefined, 404);
await call("caso inexistente / injeção", "GET", "/api/fpa/v1/x';DROP%20TABLE%20fpa_run;--/snapshots/meta", viewer, undefined, 404);
await call("snapshot fora da allowlist", "GET", "/api/fpa/v1/lab_omni_brl/snapshots/sqlite_master", viewer, undefined, 404);

const scen = await call("what-if +5% preço", "POST", "/api/fpa/v1/lab_omni_brl/scenarios", analyst,
  { base_version: "FY2027-B1", overrides: { price_change: 0.05 } }, 200);
await call("what-if negado ao viewer", "POST", "/api/fpa/v1/lab_omni_brl/scenarios", viewer,
  { base_version: "FY2027-B1", overrides: {} }, 403);
await call("what-if fora da faixa", "POST", "/api/fpa/v1/lab_omni_brl/scenarios", analyst,
  { base_version: "FY2027-B1", overrides: { price_change: 3 } }, 400);
await call("what-if chave não permitida", "POST", "/api/fpa/v1/lab_omni_brl/scenarios", analyst,
  { base_version: "FY2027-B1", overrides: { "__proto__": 1, rm: 1 } }, 400);

const b = await call("criar budget draft", "POST", "/api/fpa/v1/lab_omni_brl/budgets", analyst,
  { name: "FY2027 revisão comercial (demo)", base_version: "FY2027-B1", overrides: { volume_change: 0.02, cost_change: 0.03 } }, 201);
await call("viewer não cria budget", "POST", "/api/fpa/v1/lab_omni_brl/budgets", viewer,
  { name: "x", base_version: "FY2027-B1", overrides: {} }, [400, 403]);
await call("editar draft", "PATCH", `/api/fpa/v1/lab_omni_brl/budgets/${b.id}`, analyst, { overrides: { volume_change: 0.03 } }, 200);
await call("analista não aprova", "POST", `/api/fpa/v1/lab_omni_brl/budgets/${b.id}/approve`, analyst, {}, 403);
await call("submeter (gestor)", "POST", `/api/fpa/v1/lab_omni_brl/budgets/${b.id}/submit`, manager, {}, 200);
await call("editar após submit é bloqueado", "PATCH", `/api/fpa/v1/lab_omni_brl/budgets/${b.id}`, analyst, { overrides: {} }, 409);
await call("aprovar (controller)", "POST", `/api/fpa/v1/lab_omni_brl/budgets/${b.id}/approve`, controller, {}, 200);
await call("travar (controller)", "POST", `/api/fpa/v1/lab_omni_brl/budgets/${b.id}/lock`, controller, {}, 200);
await call("travado não volta a draft", "POST", `/api/fpa/v1/lab_omni_brl/budgets/${b.id}/submit`, manager, {}, 409);
const bd = await call("detalhe + trilha", "GET", `/api/fpa/v1/lab_omni_brl/budgets/${b.id}`, viewer, undefined, 200);

const cr = await call("lista de fechamentos", "GET", "/api/fpa/v1/lab_omni_brl/close-runs", viewer, undefined, 200);
const v1 = await call("validar 2026-08 (bloqueia)", "POST", "/api/fpa/v1/lab_omni_brl/close-runs/2026-08/validate", analyst, {}, 200);
await call("fechar período bloqueado", "POST", "/api/fpa/v1/lab_omni_brl/close-runs/2026-08/close", controller, {}, 409);
const prop = cr.proposals.find((p) => p.period === "2026-08");
const lines = prop.adjustments.map((a) => ({ account_code: a.account_code, debit_cents: a.debit_cents, credit_cents: a.credit_cents, reason: a.reason }));
const adj = await call("propor ajuste (estorno da duplicidade)", "POST", "/api/fpa/v1/lab_omni_brl/close-runs/2026-08/adjustments", analyst, { lines }, 201);
await call("ajuste desbalanceado rejeitado", "POST", "/api/fpa/v1/lab_omni_brl/close-runs/2026-08/adjustments", analyst,
  { lines: [{ account_code: "3.1.01", debit_cents: 10, credit_cents: 0, reason: "teste desbalanceado" }] }, 400);
await call("analista não aprova ajuste", "POST", `/api/fpa/v1/lab_omni_brl/close-runs/2026-08/adjustments/${adj.ids[0]}/approve`, analyst, {}, 403);
for (const id of adj.ids) {
  await call(`aprovar ajuste ${id}`, "POST", `/api/fpa/v1/lab_omni_brl/close-runs/2026-08/adjustments/${id}/approve`, controller, {}, 200);
}
const v2 = await call("revalidar 2026-08 com ajuste", "POST", "/api/fpa/v1/lab_omni_brl/close-runs/2026-08/validate", analyst, {}, 200);
await call("analista não fecha", "POST", "/api/fpa/v1/lab_omni_brl/close-runs/2026-08/close", analyst, {}, 403);
await call("fechar (controller)", "POST", "/api/fpa/v1/lab_omni_brl/close-runs/2026-08/close", controller, {}, 200);
await call("ajuste em período fechado", "POST", "/api/fpa/v1/lab_omni_brl/close-runs/2026-08/adjustments", analyst, { lines }, 409);
await call("reabrir sem motivo", "POST", "/api/fpa/v1/lab_omni_brl/close-runs/2026-08/reopen", controller, {}, 400);
await call("reabrir com motivo", "POST", "/api/fpa/v1/lab_omni_brl/close-runs/2026-08/reopen", controller,
  { reason: "revisão de competência solicitada pela controladoria (simulação)" }, 200);
const cdet = await call("detalhe do fechamento + trilha", "GET", "/api/fpa/v1/lab_omni_brl/close-runs/2026-08", viewer, undefined, 200);

const act = await call("criar ação", "POST", "/api/fpa/v1/lab_omni_brl/actions", manager,
  { kpi: "margem bruta — Smartphones", period: "2026-10", title: "Investigar queda de margem em Smartphones", hypothesis: "custo de aquisição subiu (hipótese)", owner: "comprador (fictício)", due_date: "2026-12-15" }, 201);
await call("concluir sem evidência", "PATCH", `/api/fpa/v1/lab_omni_brl/actions/${act.id}`, manager, { status: "em_andamento" }, 200);
await call("concluir sem evidência (bloqueia)", "PATCH", `/api/fpa/v1/lab_omni_brl/actions/${act.id}`, manager, { status: "concluida" }, 400);
await call("concluir com evidência", "PATCH", `/api/fpa/v1/lab_omni_brl/actions/${act.id}`, manager,
  { status: "concluida", evidence: "bridge de lucro bruto: efeito custo unitário −R$ 0,8 mi (snapshot)", confirmed_cause: "choque de custo AN-01 (gabarito do laboratório)" }, 200);
await call("comentar", "POST", `/api/fpa/v1/lab_omni_brl/actions/${act.id}/comments`, controller, { message: "Ok, registrar no pacote executivo." }, 201);
await call("viewer não comenta", "POST", `/api/fpa/v1/lab_omni_brl/actions/${act.id}/comments`, viewer, { message: "x" }, 403);
await call("exportações (manifesto)", "GET", "/api/fpa/v1/exports", viewer, undefined, 200);
await call("download fora do manifesto", "GET", "/api/fpa/v1/exports/file?path=../../.env", viewer, undefined, 404);

const result = {
  generated_at: new Date().toISOString(), base_url: BASE, failures, total: steps.length,
  facts: {
    cases: cases?.map((c) => ({ case_id: c.case_id, badge: c.badge, run_id: c.latest_run?.run_id })),
    scenario_rl_delta_cents: scen?.result?.deltas?.find((d) => d.code === "RL")?.delta_cents,
    budget_final_status: bd?.status, budget_events: bd?.events?.map((e) => `${e.event}:${e.from_status ?? "-"}→${e.to_status ?? "-"}@${e.role}`),
    close_first_validation: { status: v1?.status, critical: v1?.check?.critical_failures },
    close_after_adjustment: { status: v2?.status, critical: v2?.check?.critical_failures },
    close_events: cdet?.events?.map((e) => `${e.event}:${e.from_status ?? "-"}→${e.to_status ?? "-"}@${e.role}`),
  },
  steps,
};
if (out) fs.writeFileSync(out, JSON.stringify(result, null, 2));
console.log(`\n${steps.length - failures}/${steps.length} passos OK`);
process.exit(failures ? 1 : 0);
