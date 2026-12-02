"use client";

import { useState } from "react";
import { Badge, Btn, Card, DataTable, Field, inputCls, NA, StateBox } from "../../../components/fpa/ui";
import { can, favorClass, FPA, fpaRequest, money, pct, useFpa, useFpaContext, useSnapshot } from "../../../lib/fpa";

const KPI = ["RB", "RL", "CMV", "LB", "DV", "MC", "DF", "EBITDA", "EBIT", "LL"];
const FIELDS: [string, string, number][] = [
  ["volume_change", "Volume (%)", 0], ["price_change", "Preço (%)", 0], ["cost_change", "Custo unitário (%)", 0],
  ["discount_rate_delta", "Desconto (p.p.)", 0], ["opex_change", "OPEX fixo (%)", 0],
];
const statusTone = (s: string) => (s === "locked" ? "blue" : s === "approved" ? "green" : s === "rejected" ? "red" : s === "submitted" ? "amber" : "gray") as any;

function toOverrides(form: Record<string, string>) {
  const o: Record<string, number> = {};
  for (const [k] of FIELDS) {
    const v = parseFloat((form[k] ?? "").replace(",", "."));
    if (!Number.isNaN(v) && v !== 0) o[k] = v / 100;
  }
  return o;
}

function Compare({ result }: { result: any }) {
  const base = Object.fromEntries(result.base_statement.map((r: any) => [r.code, r]));
  const rows = result.scenario_statement.filter((r: any) => KPI.includes(r.code)).map((r: any) => ({
    ...r, base: base[r.code]?.value_cents, delta: r.value_cents !== null && base[r.code]?.value_cents !== null ? r.value_cents - base[r.code].value_cents : null,
  }));
  return (
    <DataTable rows={rows} pageSize={12} columns={[
      { key: "name", label: "Linha" },
      { key: "base", label: "Versão base", align: "right", render: (r: any) => money(r.base, "BRL", true) },
      { key: "value_cents", label: "Cenário", align: "right", render: (r: any) => money(r.value_cents, "BRL", true) },
      { key: "delta", label: "Δ", align: "right", render: (r: any) => <span className={favorClass(r.delta)}>{money(r.delta, "BRL", true)}</span> },
      { key: "pct_of_base", label: "% RL", align: "right", render: (r: any) => pct(r.pct_of_base) },
    ]} />
  );
}

export default function BudgetPage() {
  const { caseId, user } = useFpaContext();
  const lab = caseId === "lab_omni_brl";
  const list = useFpa<any>(lab ? `${FPA}/lab_omni_brl/budgets` : null);
  const snap = useSnapshot(lab ? caseId : null, "budget");
  const [form, setForm] = useState<Record<string, string>>({});
  const [base, setBase] = useState("FY2027-B1");
  const [name, setName] = useState("Revisão comercial FY2027");
  const [result, setResult] = useState<any>(null);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  const [sel, setSel] = useState<number | null>(null);
  const [importPrev, setImportPrev] = useState<any>(null);
  const detail = useFpa<any>(sel ? `${FPA}/lab_omni_brl/budgets/${sel}` : null);
  const role = user?.role;

  if (!lab) return <div className="space-y-4"><h1 className="text-2xl font-bold">Budget</h1><NA reason="Somente o caso laboratório tem orçamento (UCI, Olist e CVM não têm budget na fonte; não se inventa orçamento sobre dado real)." /></div>;

  async function run(save: boolean) {
    setBusy(true);
    setMsg(null);
    try {
      const overrides = toOverrides(form);
      if (save) {
        const b = await fpaRequest<any>(`${FPA}/lab_omni_brl/budgets`, { method: "POST", body: { name, base_version: base, overrides } });
        setResult(b.result);
        setSel(b.id);
        setMsg(`Versão #${b.id} salva como draft.`);
        list.mutate();
      } else {
        const r = await fpaRequest<any>(`${FPA}/lab_omni_brl/scenarios`, { method: "POST", body: { base_version: base, overrides } });
        setResult(r.result);
      }
    } catch (e) {
      setMsg((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function transition(action: string) {
    if (!sel) return;
    const body: any = {};
    if (action === "reject") {
      const reason = window.prompt("Motivo da rejeição:");
      if (!reason) return;
      body.reason = reason;
    }
    try {
      await fpaRequest(`${FPA}/lab_omni_brl/budgets/${sel}/${action}`, { method: "POST", body });
      setMsg(`Ação '${action}' registrada.`);
      detail.mutate();
      list.mutate();
    } catch (e) {
      setMsg((e as Error).message);
    }
  }

  async function onImport(file: File) {
    setMsg(null);
    const buf = await file.arrayBuffer();
    let bin = "";
    new Uint8Array(buf).forEach((b) => (bin += String.fromCharCode(b)));
    try {
      const r = await fpaRequest<any>(`${FPA}/lab_omni_brl/budgets/import`, { method: "POST", body: { filename: file.name, content_base64: btoa(bin) } });
      setImportPrev(r);
    } catch (e) {
      setMsg((e as Error).message);
    }
  }

  function applyImport() {
    const o = importPrev?.overrides ?? {};
    const f: Record<string, string> = {};
    for (const [k] of FIELDS) if (o[k] !== undefined) f[k] = String(Math.round(o[k] * 10000) / 100);
    setForm(f);
    setImportPrev(null);
    setMsg("Premissas importadas aplicadas ao formulário (crescimento por categoria: use a API/planilha).");
  }

  const b = detail.data;
  const rec = snap.data?.data?.reconciliation_fy2026;
  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-bold">Budget driver-based</h1>
      {msg && <p role="status" className="rounded bg-sky-500/10 px-3 py-2 text-sm text-sky-200">{msg}</p>}
      <div className="grid gap-4 lg:grid-cols-2">
        <Card title="Versões">
          <StateBox loading={list.isLoading} error={list.error}>
            <h3 className="mb-1 text-xs uppercase text-gray-400">Geradas pelo motor</h3>
            <ul className="mb-3 space-y-1 text-sm">
              {(list.data?.engine_versions ?? []).map((v: any) => (
                <li key={v.version_id}><Badge text={v.status} tone={statusTone(v.status)} /> <strong>{v.version_id}</strong> · FY{v.fiscal_year} · {v.approved_by ? `aprovado por ${v.approved_by}` : `criado por ${v.created_by}`}</li>
              ))}
            </ul>
            <h3 className="mb-1 text-xs uppercase text-gray-400">Workflow (criadas na interface)</h3>
            <ul className="space-y-1 text-sm">
              {(list.data?.workflow_versions ?? []).map((v: any) => (
                <li key={v.id}>
                  <button className={`text-left hover:underline ${sel === v.id ? "text-indigo-300" : ""}`} onClick={() => setSel(v.id)}>
                    <Badge text={v.status} tone={statusTone(v.status)} /> #{v.id} {v.name} · base {v.base_version} · {v.created_by}
                  </button>
                </li>
              ))}
              {!list.data?.workflow_versions?.length && <li className="text-gray-500">Nenhuma ainda — crie com o what-if ao lado.</li>}
            </ul>
          </StateBox>
        </Card>
        <Card title="What-if sobre uma versão">
          <div className="grid grid-cols-2 gap-2 md:grid-cols-3">
            <Field label="Versão base">
              <select className={inputCls} value={base} onChange={(e) => setBase(e.target.value)}>
                {(list.data?.engine_versions ?? []).map((v: any) => <option key={v.version_id}>{v.version_id}</option>)}
              </select>
            </Field>
            {FIELDS.map(([k, label]) => (
              <Field key={k} label={label}>
                <input className={inputCls} inputMode="decimal" value={form[k] ?? ""} placeholder="0" onChange={(e) => setForm({ ...form, [k]: e.target.value })} />
              </Field>
            ))}
          </div>
          <div className="mt-3 flex flex-wrap items-end gap-2">
            <Btn onClick={() => run(false)} disabled={busy || !can(role, "scenario:run")} title={can(role, "scenario:run") ? "" : "sem permissão"}>{busy ? "Calculando…" : "Calcular cenário"}</Btn>
            <input aria-label="nome da versão" className={`${inputCls} flex-1`} value={name} onChange={(e) => setName(e.target.value)} />
            <Btn tone="ghost" onClick={() => run(true)} disabled={busy || !can(role, "budget:edit")}>Salvar como draft</Btn>
          </div>
          <div className="mt-3 border-t border-white/10 pt-3 text-xs text-gray-400">
            Importar premissas (.xlsx, aba Premissas: driver | valor | categoria) — modelo em 12 · Exportações.
            <input aria-label="importar xlsx" className="mt-1 block text-xs" type="file" accept=".xlsx" disabled={!can(role, "budget:edit")}
              onChange={(e) => e.target.files?.[0] && onImport(e.target.files[0])} />
          </div>
          {importPrev && (
            <div className="mt-2">
              <DataTable rows={importPrev.preview} pageSize={8} columns={[
                { key: "row", label: "Linha" }, { key: "driver", label: "Driver" }, { key: "valor", label: "Valor" },
                { key: "categoria", label: "Categoria", render: (r: any) => r.categoria ?? "—" },
                { key: "status", label: "Status", render: (r: any) => <span className={r.status === "ok" ? "text-emerald-400" : "text-rose-400"}>{r.status}</span> },
              ]} />
              <Btn onClick={applyImport} disabled={!importPrev.valid}>{importPrev.valid ? "Aplicar ao formulário" : "Corrija os erros para aplicar"}</Btn>
            </div>
          )}
        </Card>
      </div>
      {result && <Card title={`Resultado do cenário (base ${result.base_version}) — ${result.origin}`}><Compare result={result} /><p className="mt-2 text-xs text-gray-500">{result.note}</p></Card>}
      {b && (
        <Card title={`Versão #${b.id} — ${b.name}`} right={<Badge text={b.status} tone={statusTone(b.status)} />}>
          <p className="mb-2 text-sm text-gray-300">Premissas: <code>{JSON.stringify(b.overrides)}</code> · criada por {b.created_by}</p>
          <div className="mb-3 flex flex-wrap gap-2">
            <Btn onClick={() => transition("submit")} disabled={b.status !== "draft" || !can(role, "budget:submit")}>Submeter</Btn>
            <Btn onClick={() => transition("approve")} disabled={b.status !== "submitted" || !can(role, "budget:approve") || user?.email === b.created_by}>Aprovar</Btn>
            <Btn tone="danger" onClick={() => transition("reject")} disabled={b.status !== "submitted" || !can(role, "budget:approve")}>Rejeitar</Btn>
            <Btn tone="ghost" onClick={() => transition("lock")} disabled={b.status !== "approved" || !can(role, "budget:approve")}>Travar</Btn>
          </div>
          {b.result && <Compare result={b.result} />}
          <h3 className="mt-3 text-xs uppercase text-gray-400">Trilha de auditoria</h3>
          <ul className="text-xs text-gray-300">
            {(b.events ?? []).map((e: any, i: number) => <li key={i}>{e.created_at} · {e.event} {e.from_status ?? "—"} → {e.to_status ?? "—"} · {e.actor} ({e.role})</li>)}
          </ul>
        </Card>
      )}
      {rec && (
        <Card title="Reconciliação top-down × bottom-up (FY2026, versão aprovada)">
          <div className="grid gap-2 text-sm md:grid-cols-4">
            <p>Bottom-up (drivers): <strong>{money(rec.rl_bottom_up_cents, "BRL", true)}</strong></p>
            <p>Top-down (+{pct(rec.top_down_growth)} sobre 12m): <strong>{money(rec.rl_top_down_cents, "BRL", true)}</strong></p>
            <p>Gap: <strong className={favorClass(rec.gap_cents)}>{money(rec.gap_cents, "BRL", true)}</strong></p>
            <p>Método: <code>{rec.method}</code></p>
          </div>
          <p className="mt-2 text-xs text-gray-500">Pesos de sazonalidade (somam 1): {Object.entries(rec.weights).map(([m, w]) => `${m}:${pct(w as number)}`).join(" · ")}</p>
        </Card>
      )}
    </div>
  );
}
