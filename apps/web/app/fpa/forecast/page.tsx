"use client";

import { Area, CartesianGrid, ComposedChart, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Badge, Card, DataTable, Kpi, StateBox, Term } from "../../../components/fpa/ui";
import { favorClass, money, num, pct, useFpaContext, useSnapshot } from "../../../lib/fpa";

const ax = { tick: { fill: "#9ca3af", fontSize: 11 } };
const tip = { contentStyle: { background: "#111827", border: "1px solid #374151" } };

function ScoresByH({ rows }: { rows: any[] }) {
  const hs = Array.from(new Set(rows.map((r) => r.h))).sort((a, b) => a - b);
  const data = hs.map((h) => ({ h: `h=${h}`, ...Object.fromEntries(rows.filter((r) => r.h === h).map((r) => [r.model, r.wape === null ? null : +(r.wape * 100).toFixed(2)])) }));
  return (
    <div style={{ height: 240 }}>
      <ResponsiveContainer>
        <LineChart data={data}>
          <CartesianGrid strokeDasharray="3 3" stroke="#ffffff14" />
          <XAxis dataKey="h" {...ax} />
          <YAxis {...ax} unit="%" />
          <Tooltip {...tip} />
          <Legend />
          <Line dataKey="naive" stroke="#a3a3a3" />
          <Line dataKey="seasonal_naive" stroke="#f59e0b" />
          <Line dataKey="ets" stroke="#22d3ee" />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}

function LabForecast({ d }: { d: any }) {
  const hist = d.units_history.map((r: any) => ({ period: r.period, real: r.qty }));
  const fc = d.units_total.map((r: any) => ({ period: r.period, previsto: Math.round(r.pred), banda: r.lo !== null ? [Math.round(r.lo), Math.round(r.hi)] : null }));
  const t = d.total_scores;
  return (
    <div className="space-y-4">
      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        <Kpi label={<Term k="WAPE">WAPE total (backtest)</Term>} value={pct(t.wape)} sub={`seasonal naive puro: ${pct(t.wape_seasonal_naive_only)}`} />
        <Kpi label="Viés (bias)" value={pct(t.bias)} sub="negativo = previsão abaixo do real" />
        <Kpi label="Campeões por série" value={Object.entries(d.champion_counts).map(([k, v]) => `${k}: ${v}`).join(" · ")} />
        <Kpi label="Corte / horizonte" value={`${d.cutoff} / ${d.horizon_months} meses`} sub="treino só com dados ≤ corte" />
      </div>
      <Card title="Unidades — histórico, previsão e banda (quantis empíricos 10–90%)">
        <div style={{ height: 300 }}>
          <ResponsiveContainer>
            <ComposedChart data={[...hist, ...fc]}>
              <CartesianGrid strokeDasharray="3 3" stroke="#ffffff14" />
              <XAxis dataKey="period" {...ax} />
              <YAxis {...ax} />
              <Tooltip {...tip} />
              <Legend />
              <Area dataKey="banda" name="banda 10–90%" fill="#22d3ee33" stroke="none" />
              <Line dataKey="real" stroke="#6366f1" dot={false} />
              <Line dataKey="previsto" stroke="#22d3ee" strokeDasharray="4 3" dot={false} />
            </ComposedChart>
          </ResponsiveContainer>
        </div>
      </Card>
      <div className="grid gap-4 lg:grid-cols-2">
        <Card title="WAPE por horizonte e modelo (todas as séries)"><ScoresByH rows={d.backtest_by_h} /></Card>
        <Card title="Outlook do ano (actual até o corte + forecast) × budget">
          <DataTable rows={d.fy_outlook_vs_budget.filter((r: any) => ["RL", "LB", "MC", "EBITDA", "EBIT", "LL"].includes(r.code))} columns={[
            { key: "name", label: "Linha" },
            { key: "actual_cents", label: "Outlook", align: "right", render: (r: any) => money(r.actual_cents, "BRL", true) },
            { key: "base_cents", label: "Budget", align: "right", render: (r: any) => money(r.base_cents, "BRL", true) },
            { key: "delta_cents", label: "Δ", align: "right", render: (r: any) => <span className={favorClass(r.delta_cents)}>{money(r.delta_cents, "BRL", true)}</span> },
          ]} />
        </Card>
      </div>
      <Card title="Séries folha (categoria × canal) — seleção por validação temporal">
        <DataTable rows={d.leaves} columns={[
          { key: "category", label: "Categoria" }, { key: "channel_key", label: "Canal" },
          { key: "champion", label: "Campeão", render: (r: any) => <Badge text={r.champion} tone="blue" /> },
          { key: "wape_naive", label: "WAPE naive", align: "right", render: (r: any) => pct(r.wape_naive) },
          { key: "wape_seasonal_naive", label: "WAPE sazonal", align: "right", render: (r: any) => pct(r.wape_seasonal_naive) },
          { key: "wape_ets", label: "WAPE ETS", align: "right", render: (r: any) => pct(r.wape_ets) },
          { key: "coverage", label: "Cobertura banda", align: "right", render: (r: any) => <span className={r.coverage !== null && r.coverage < 0.65 ? "text-amber-300" : ""}>{pct(r.coverage)}</span> },
        ]} />
        <p className="mt-2 text-xs text-gray-500">{d.method_note} Cobertura nominal 80%; cobertura medida fora da amostra (2ª metade das origens). Abaixo do nominal = banda estreita demais (registrado no MODEL_CARD).</p>
      </Card>
    </div>
  );
}

function ObservedForecast({ d, currency }: { d: any; currency: string }) {
  const hist = d.history.map((r: any) => ({ period: r.period, real: Math.round(r.value / 1e4) / 1e4 }));
  const fc = d.forecast.map((r: any) => ({ period: r.period, previsto: Math.round(r.pred / 1e4) / 1e4, banda: r.lo !== null ? [r.lo / 1e8, r.hi / 1e8] : null }));
  const s0 = d.scores.filter((s: any) => s.h === 0);
  return (
    <div className="space-y-4">
      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        <Kpi label="Campeão (WAPE fora da amostra)" value={d.champion} />
        {s0.map((s: any) => <Kpi key={s.model} label={`WAPE ${s.model}`} value={pct(s.wape)} sub={`viés ${pct(s.bias)} · n=${num(s.n)}`} />)}
      </div>
      <Card title={`Série mensal (${currency === "GBP" ? "£" : "R$"} mi) e previsão de ${d.horizon} meses`}>
        <div style={{ height: 300 }}>
          <ResponsiveContainer>
            <ComposedChart data={[...hist, ...fc]}>
              <CartesianGrid strokeDasharray="3 3" stroke="#ffffff14" />
              <XAxis dataKey="period" {...ax} />
              <YAxis {...ax} />
              <Tooltip {...tip} />
              <Legend />
              <Area dataKey="banda" name="banda 10–90%" fill="#22d3ee33" stroke="none" />
              <Line dataKey="real" stroke="#6366f1" dot={false} />
              <Line dataKey="previsto" stroke="#22d3ee" strokeDasharray="4 3" />
            </ComposedChart>
          </ResponsiveContainer>
        </div>
        <p className="text-xs text-gray-500">Cobertura da banda fora da amostra: {pct(d.calibration.coverage)} (nominal {pct(d.calibration.nominal)}, n={d.calibration.n_test}). {d.note}</p>
      </Card>
      <Card title="WAPE por horizonte"><ScoresByH rows={d.scores.filter((s: any) => s.h > 0)} /></Card>
    </div>
  );
}

export default function ForecastPage() {
  const { caseId, current } = useFpaContext();
  const s = useSnapshot(caseId === "cvm_public_brl" ? null : caseId, "forecast");
  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-bold">Forecast e backtests</h1>
      {caseId === "cvm_public_brl" ? (
        <p className="text-sm text-amber-200">Para a CVM, a projeção é uma estimativa autoral de cenários em 10 · Benchmark (não é forecast estatístico nem guidance).</p>
      ) : (
        <StateBox loading={s.isLoading} error={s.error}>
          {s.data && (caseId === "lab_omni_brl" ? <LabForecast d={s.data.data} /> : <ObservedForecast d={s.data.data} currency={current?.currency ?? "BRL"} />)}
        </StateBox>
      )}
    </div>
  );
}
