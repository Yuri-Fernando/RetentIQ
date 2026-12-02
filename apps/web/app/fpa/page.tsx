"use client";

import Link from "next/link";
import { useState } from "react";
import { CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Badge, Btn, Card, DataTable, Kpi, StateBox, Term } from "../../components/fpa/ui";
import { can, favorClass, FPA, fpaRequest, millions, money, num, pct, useFpaContext, useSnapshot } from "../../lib/fpa";

const TOUR = [
  ["/fpa", "Overview: KPIs YTD vs budget, outlook do ano e alertas"],
  ["/fpa/dre", "DRE: hierarquia expansível, % da RL, Δ e favorabilidade"],
  ["/fpa/variance", "Variance/PVM: ponte budget → actual (volume, mix, preço, custo)"],
  ["/fpa/budget", "Budget: what-if, versão draft → submit → aprovação → lock"],
  ["/fpa/forecast", "Forecast: backtest rolling-origin e campeão por WAPE"],
  ["/fpa/closing", "Fechamento: ago/2026 bloqueado → ajuste → reconciliação"],
  ["/fpa/actions", "Ações: hipótese, dono, prazo, evidência"],
  ["/fpa/benchmark", "Benchmark CVM: Magalu × Casas Bahia (dados públicos reais)"],
];

function LabOverview() {
  const { caseId, user } = useFpaContext();
  const { data, error, isLoading } = useSnapshot(caseId, "overview");
  const [msg, setMsg] = useState<string | null>(null);
  const d = data?.data;
  async function createAction(a: any) {
    try {
      await fpaRequest(`${FPA}/${caseId}/actions`, { method: "POST", body: { kpi: String(a.kpi).slice(0, 80), title: a.message.slice(0, 200), hypothesis: "a investigar (hipótese, não causa)" } });
      setMsg("Ação criada — acompanhe em 9 · Ações.");
    } catch (e) {
      setMsg((e as Error).message);
    }
  }
  return (
    <StateBox loading={isLoading} error={error}>
      {d && (
        <div className="space-y-4">
          <div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-6">
            {d.kpis.map((k: any) => {
              const delta = k.actual_ytd !== null && k.budget_ytd !== null ? k.actual_ytd - k.budget_ytd : null;
              return (
                <Kpi key={k.code} label={<Term k={k.code}>{k.name}</Term>} value={money(k.actual_ytd, "BRL", true)}
                  sub={<><span className={favorClass(delta)}>Δ vs budget {money(delta, "BRL", true)}</span><br />margem {pct(k.margin_actual)} (budget {pct(k.margin_budget)})</>} />
              );
            })}
          </div>
          <Card title="Receita líquida e EBITDA — actual × budget × forecast (R$ mi)">
            <div style={{ height: 300 }}>
              <ResponsiveContainer>
                <LineChart data={d.trend.map((t: any) => ({ ...t, RLa: millions(t.RL_actual), RLb: millions(t.RL_budget), RLf: millions(t.RL_forecast), Ea: millions(t.EBITDA_actual), Eb: millions(t.EBITDA_budget) }))}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#ffffff14" />
                  <XAxis dataKey="period" tick={{ fill: "#9ca3af", fontSize: 11 }} />
                  <YAxis tick={{ fill: "#9ca3af", fontSize: 11 }} />
                  <Tooltip contentStyle={{ background: "#111827", border: "1px solid #374151" }} />
                  <Legend />
                  <Line dataKey="RLa" name="RL actual" stroke="#6366f1" dot={false} />
                  <Line dataKey="RLb" name="RL budget" stroke="#a3a3a3" strokeDasharray="5 3" dot={false} />
                  <Line dataKey="RLf" name="RL forecast" stroke="#22d3ee" strokeDasharray="2 2" dot={false} />
                  <Line dataKey="Ea" name="EBITDA actual" stroke="#10b981" dot={false} />
                  <Line dataKey="Eb" name="EBITDA budget" stroke="#f59e0b" strokeDasharray="5 3" dot={false} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </Card>
          <div className="grid gap-4 lg:grid-cols-2">
            <Card title={`Alertas (${d.alerts.length}) — hipóteses, não causas`}>
              {msg && <p className="mb-2 text-xs text-sky-300">{msg}</p>}
              <ul className="space-y-2 text-sm">
                {d.alerts.map((a: any, i: number) => (
                  <li key={i} className="flex items-start justify-between gap-2 border-b border-white/5 pb-2">
                    <span><Badge text={a.severity} tone={a.severity === "alta" ? "red" : "amber"} /> {a.message}</span>
                    {can(user?.role, "actions:write") && <Btn tone="ghost" onClick={() => createAction(a)}>criar ação</Btn>}
                  </li>
                ))}
              </ul>
            </Card>
            <Card title="Maiores desvios YTD (linhas da DRE)">
              <DataTable rows={d.top_deviations} pageSize={8} columns={[
                { key: "name", label: "Linha" },
                { key: "delta_cents", label: "Δ", align: "right", render: (r: any) => <span className={favorClass(r.delta_cents)}>{money(r.delta_cents, "BRL", true)}</span> },
                { key: "delta_pct", label: "Δ %", align: "right", render: (r: any) => pct(r.delta_pct) },
                { key: "material", label: "Material", render: (r: any) => (r.material ? <Badge text="sim" tone="red" /> : "não") },
              ]} />
              <p className="mt-2 text-xs text-gray-500">Materialidade: |Δ| ≥ {money(d.materiality_abs_cents, "BRL", true)} e |Δ%| ≥ 5%.</p>
            </Card>
          </div>
          <Card title="Status do fechamento (últimos 6 meses)">
            <div className="flex flex-wrap gap-2">
              {d.close_status.map((c: any) => <Badge key={c.period} text={`${c.period}: ${c.status}`} tone={c.status === "blocked" ? "red" : "green"} />)}
            </div>
          </Card>
        </div>
      )}
    </StateBox>
  );
}

function ObservedOverview() {
  const { caseId, current } = useFpaContext();
  const { data, error, isLoading } = useSnapshot(caseId, "overview");
  const d = data?.data;
  const cur = current?.currency ?? "BRL";
  if (caseId === "cvm_public_brl") {
    return (
      <StateBox loading={isLoading} error={error}>
        {d && (
          <Card title="Demonstrações públicas consolidadas (CVM) — razões por exercício">
            <DataTable rows={d.ratios} pageSize={12} columns={[
              { key: "entity_name", label: "Entidade" }, { key: "fy", label: "Exercício" },
              { key: "receita_liquida", label: "Receita líquida", align: "right", render: (r: any) => money(r.receita_liquida, "BRL", true) },
              { key: "gross_margin", label: "Margem bruta", align: "right", render: (r: any) => pct(r.gross_margin) },
              { key: "ebit_margin", label: "Margem EBIT", align: "right", render: (r: any) => pct(r.ebit_margin) },
              { key: "lucro_liquido", label: "Lucro líquido", align: "right", render: (r: any) => <span className={favorClass(r.lucro_liquido)}>{money(r.lucro_liquido, "BRL", true)}</span> },
              { key: "ebitda_calc_margin", label: "EBITDA calculado %", align: "right", render: (r: any) => pct(r.ebitda_calc_margin) },
            ]} />
          </Card>
        )}
      </StateBox>
    );
  }
  const monthly = caseId === "olist_brl"
    ? (d?.monthly ?? []).map((m: any) => ({ period: m.purchase_period, valor: millions(m.gmv_cents), incompleto: m.incomplete_month }))
    : (d?.monthly ?? []).map((m: any) => ({ period: m.period, valor: millions(m.net_cents), incompleto: m.incomplete_month }));
  return (
    <StateBox loading={isLoading} error={error}>
      {d && (
        <div className="space-y-4">
          <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
            {caseId === "olist_brl" ? (
              <>
                <Kpi label={<Term k="GMV">GMV (itens, todos os status)</Term>} value={money(d.totals.items_price_cents, cur, true)} />
                <Kpi label="Frete informado" value={money(d.totals.items_freight_cents, cur, true)} sub="não é despesa de frete" />
                <Kpi label="Pedidos" value={num(d.totals.orders)} sub={`${num(d.totals.items)} itens`} />
                <Kpi label="Lead time mediano (entregues)" value={`${num(d.lead_time_median_days, 1)} dias`} sub={`recompra: ${pct(d.repeat_customers_share)}`} />
              </>
            ) : (
              d.kpis.map((k: any) => <Kpi key={k.code} label={k.name} value={money(k.value, cur, true)} sub={k.na_reason} />)
            )}
          </div>
          <Card title={`${caseId === "olist_brl" ? "GMV de itens entregues por mês de compra" : "Receita líquida de estornos por mês"} (${cur === "GBP" ? "£" : "R$"} mi)`}>
            <div style={{ height: 280 }}>
              <ResponsiveContainer>
                <LineChart data={monthly}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#ffffff14" />
                  <XAxis dataKey="period" tick={{ fill: "#9ca3af", fontSize: 11 }} />
                  <YAxis tick={{ fill: "#9ca3af", fontSize: 11 }} />
                  <Tooltip contentStyle={{ background: "#111827", border: "1px solid #374151" }} />
                  <Line dataKey="valor" name="valor (mi)" stroke="#6366f1" dot={(p: any) => (p.payload.incompleto ? <circle key={p.key} cx={p.cx} cy={p.cy} r={4} fill="#f59e0b" /> : <g key={p.key} />)} />
                </LineChart>
              </ResponsiveContainer>
            </div>
            <p className="text-xs text-gray-500">Pontos laranja = meses incompletos (excluídos do forecast).</p>
          </Card>
          {d.status_mix && (
            <Card title="Pedidos por grupo de status">
              <div className="flex flex-wrap gap-2">{Object.entries(d.status_mix).map(([k, v]) => <Badge key={k} text={`${k}: ${num(v as number)}`} />)}</div>
              <p className="mt-2 text-xs text-gray-500">Cancelado não implica estorno comprovado.</p>
            </Card>
          )}
        </div>
      )}
    </StateBox>
  );
}

export default function OverviewPage() {
  const { caseId, current } = useFpaContext();
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-2">
        <div>
          <h1 className="text-2xl font-bold">Overview executivo</h1>
          <p className="text-sm text-gray-400">{current?.label}</p>
        </div>
      </div>
      {caseId === "lab_omni_brl" ? <LabOverview /> : <ObservedOverview />}
      <Card title="Tour de demonstração">
        <ol className="grid gap-1 text-sm md:grid-cols-2">
          {TOUR.map(([href, text], i) => (
            <li key={href}><span className="text-gray-500">{i + 1}.</span> <Link className="text-indigo-300 hover:underline" href={href}>{text}</Link></li>
          ))}
        </ol>
        <p className="mt-2 text-xs text-gray-500">Personas fictícias: analista@, gestor@, controller@, viewer@retentiq.dev (senha em FPA_DEMO_PASSWORD).</p>
      </Card>
    </div>
  );
}
