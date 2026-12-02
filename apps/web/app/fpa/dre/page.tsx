"use client";

import { useMemo, useState } from "react";
import { Card, DataTable, inputCls, StateBox, Term } from "../../../components/fpa/ui";
import { favorClass, money, pct, useFpaContext, useSnapshot } from "../../../lib/fpa";

interface Row { code: string; name: string; kind: string; parent: string | null; value_cents: number | null; pct_of_base: number | null; na_reason: string }

function Tree({ actual, base, currency, baseLabel }: { actual: Row[]; base?: Row[]; currency: string; baseLabel?: string }) {
  const [open, setOpen] = useState<Record<string, boolean>>({});
  const b = useMemo(() => Object.fromEntries((base ?? []).map((r) => [r.code, r.value_cents])), [base]);
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-sm">
        <thead>
          <tr className="border-b border-white/10 text-xs uppercase text-gray-400">
            <th className="px-2 py-2 text-left">Linha</th>
            <th className="px-2 py-2 text-right">Actual</th>
            {base && <th className="px-2 py-2 text-right">{baseLabel}</th>}
            {base && <th className="px-2 py-2 text-right">Δ</th>}
            {base && <th className="px-2 py-2 text-right">Δ %</th>}
            <th className="px-2 py-2 text-right">% base</th>
          </tr>
        </thead>
        <tbody>
          {actual.map((r) => {
            if (r.kind === "leaf" && r.parent && !open[r.parent]) return null;
            const bv = b[r.code];
            const delta = r.value_cents !== null && bv !== null && bv !== undefined ? r.value_cents - bv : null;
            const hasKids = actual.some((x) => x.parent === r.code);
            return (
              <tr key={r.code} className={`border-b border-white/5 ${r.kind === "subtotal" ? "bg-white/5 font-semibold" : ""}`}>
                <td className={`px-2 py-1.5 ${r.kind === "leaf" ? "pl-8 text-gray-300" : ""}`}>
                  {hasKids ? (
                    <button className="mr-1 text-gray-400" aria-expanded={!!open[r.code]} aria-label={`expandir ${r.name}`}
                      onClick={() => setOpen((o) => ({ ...o, [r.code]: !o[r.code] }))}>{open[r.code] ? "▾" : "▸"}</button>
                  ) : null}
                  <Term k={r.code}>{r.name}</Term>
                  {r.value_cents === null && r.na_reason && <span className="ml-2 text-xs text-amber-300">N/A — {r.na_reason}</span>}
                </td>
                <td className="px-2 py-1.5 text-right tabular-nums">{money(r.value_cents, currency)}</td>
                {base && <td className="px-2 py-1.5 text-right tabular-nums text-gray-300">{money(bv ?? null, currency)}</td>}
                {base && <td className={`px-2 py-1.5 text-right tabular-nums ${favorClass(delta)}`}>{money(delta, currency)}</td>}
                {base && <td className="px-2 py-1.5 text-right tabular-nums">{delta === null || !bv ? "N/A" : pct(delta / Math.abs(bv))}</td>}
                <td className="px-2 py-1.5 text-right tabular-nums text-gray-400">{pct(r.pct_of_base)}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
      <p className="mt-2 text-xs text-gray-500">Convenção: receitas positivas, custos/despesas negativos — Δ positivo é favorável em qualquer linha (verde).</p>
    </div>
  );
}

function sliceMonth(rows: any[], period: string): Row[] {
  return rows.filter((r) => r.period === period);
}

export default function DrePage() {
  const { caseId, current } = useFpaContext();
  const pnl = useSnapshot(caseId === "cvm_public_brl" ? null : caseId, "pnl");
  const st = useSnapshot(caseId === "cvm_public_brl" ? caseId : null, "statements");
  const [view, setView] = useState<"ytd" | "fy" | "month">("ytd");
  const [month, setMonth] = useState<string>("");
  const [entity, setEntity] = useState<number | null>(null);
  const currency = current?.currency ?? "BRL";
  const d = pnl.data?.data;
  const months: string[] = useMemo(() => (d ? Array.from(new Set<string>(d.monthly_actual.map((r: any) => r.period))).sort() : []), [d]);
  const m = month || months[months.length - 1] || "";

  if (caseId === "cvm_public_brl") {
    const a = st.data?.data?.annual ?? [];
    const ents = Array.from(new Map<number, string>(a.map((r: any) => [r.cd_cvm, r.entity_name])).entries());
    const e = entity ?? ents[0]?.[0];
    const years = Array.from(new Set<number>(a.map((r: any) => r.fy))).sort();
    const lines = Array.from(new Map<string, string>(a.filter((r: any) => r.cd_cvm === e).map((r: any) => [r.account_code, r.account_name])).entries());
    return (
      <div className="space-y-4">
        <h1 className="text-2xl font-bold">DRE pública (DFP consolidada)</h1>
        <StateBox loading={st.isLoading} error={st.error}>
          <Card title="Demonstração anual — valores publicados (R$)" right={
            <select aria-label="entidade" className={inputCls} value={e ?? ""} onChange={(ev) => setEntity(Number(ev.target.value))}>
              {ents.map(([id, n]) => <option key={id} value={id}>{n}</option>)}
            </select>}>
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead><tr className="border-b border-white/10 text-xs uppercase text-gray-400"><th className="px-2 py-2 text-left">Conta CVM</th>{years.map((y) => <th key={y} className="px-2 py-2 text-right">{y}</th>)}</tr></thead>
                <tbody>
                  {lines.map(([code, name]) => (
                    <tr key={code} className="border-b border-white/5">
                      <td className="px-2 py-1.5"><code className="text-gray-500">{code}</code> {name}</td>
                      {years.map((y) => {
                        const v = a.find((r: any) => r.cd_cvm === e && r.fy === y && r.account_code === code)?.value_cents ?? null;
                        return <td key={y} className="px-2 py-1.5 text-right tabular-nums">{money(v, "BRL", true)}</td>;
                      })}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <p className="mt-2 text-xs text-gray-500">Mapeamento auditável conta CVM → linha gerencial em docs/fpa/FINANCIAL_POLICY.md. EBITDA não é mostrado aqui por não constar nos arquivos CVM (ver Benchmark: EBITDA calculado).</p>
          </Card>
        </StateBox>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <h1 className="text-2xl font-bold">DRE gerencial</h1>
        <div className="flex flex-wrap gap-2 text-sm">
          {caseId === "lab_omni_brl" && (
            <select aria-label="visão" className={inputCls} value={view} onChange={(e) => setView(e.target.value as any)}>
              <option value="ytd">YTD actual × budget</option>
              <option value="fy">Ano: outlook (actual + forecast) × budget</option>
              <option value="month">Mês: actual × budget</option>
            </select>
          )}
          {(view === "month" || caseId !== "lab_omni_brl") && (
            <select aria-label="mês" className={inputCls} value={m} onChange={(e) => setMonth(e.target.value)}>
              {months.map((p) => <option key={p} value={p}>{p}</option>)}
            </select>
          )}
        </div>
      </div>
      <StateBox loading={pnl.isLoading} error={pnl.error}>
        {d && caseId === "lab_omni_brl" && (
          <>
            <Card title={view === "ytd" ? `Acumulado do ano até ${current?.cutoff}` : view === "fy" ? "Ano fiscal 2026 — outlook × budget aprovado" : `Mês ${m}`}>
              {view === "ytd" && <Tree actual={d.ytd_actual} base={d.ytd_budget} currency={currency} baseLabel="Budget" />}
              {view === "fy" && <Tree actual={d.fy_outlook} base={d.fy_budget} currency={currency} baseLabel="Budget FY" />}
              {view === "month" && <Tree actual={sliceMonth(d.monthly_actual, m)} base={sliceMonth(d.monthly_budget, m)} currency={currency} baseLabel="Budget" />}
            </Card>
            <div className="grid gap-4 lg:grid-cols-2">
              {(["by_category_ytd", "by_channel_ytd"] as const).map((k) => {
                const dim = k === "by_category_ytd" ? "category" : "channel_key";
                const rows = d[k] as any[];
                const keys = Array.from(new Set<string>(rows.map((r) => r[dim])));
                const table = keys.map((key) => {
                  const g = Object.fromEntries(rows.filter((r) => r[dim] === key).map((r) => [r.code, r]));
                  return { key, RL: g.RL?.value_cents, LB: g.LB?.value_cents, MC: g.MC?.value_cents, gm: g.LB?.pct_of_base, mc: g.MC?.pct_of_base };
                });
                return (
                  <Card key={k} title={`Drill-down YTD por ${dim === "category" ? "categoria" : "canal"} (até MC)`}>
                    <DataTable rows={table} columns={[
                      { key: "key", label: dim === "category" ? "Categoria" : "Canal" },
                      { key: "RL", label: "RL", align: "right", render: (r) => money(r.RL, currency, true) },
                      { key: "LB", label: "LB", align: "right", render: (r) => money(r.LB, currency, true) },
                      { key: "gm", label: "Margem bruta", align: "right", render: (r) => pct(r.gm) },
                      { key: "mc", label: "MC %", align: "right", render: (r) => pct(r.mc) },
                    ]} />
                  </Card>
                );
              })}
            </div>
            <p className="text-xs text-gray-500">Despesas fixas, D&A, resultado financeiro e IR não são rateados no drill-down (rateio explícito só em 6 · Rentabilidade).</p>
          </>
        )}
        {d && caseId !== "lab_omni_brl" && (
          <Card title={`Mês ${m} — template observado (${current?.currency})`}>
            <Tree actual={sliceMonth(d.monthly_actual, m)} currency={currency} />
            <div className="mt-4">
              <h3 className="mb-2 text-xs uppercase text-gray-400">Total do período</h3>
              <Tree actual={d.total} currency={currency} />
            </div>
          </Card>
        )}
      </StateBox>
    </div>
  );
}

