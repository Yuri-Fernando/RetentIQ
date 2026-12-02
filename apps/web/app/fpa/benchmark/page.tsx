"use client";

import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Badge, Card, DataTable, StateBox } from "../../../components/fpa/ui";
import { money, pct, useSnapshot } from "../../../lib/fpa";

const METRICS: [string, string][] = [["gross_margin", "Margem bruta"], ["ebit_margin", "Margem EBIT"], ["net_margin", "Margem líquida"], ["ebitda_calc_margin", "EBITDA calculado %"], ["sga_to_revenue", "Despesas vendas+G&A / RL"]];
const short = (n: string) => (n.includes("MAGAZINE") ? "Magalu" : n.includes("CASAS BAHIA") ? "Casas Bahia" : n);

export default function BenchmarkPage() {
  // Benchmark é sempre do caso D (CVM), independente do caso selecionado — sem misturar com outros casos.
  const b = useSnapshot("cvm_public_brl", "benchmark");
  const p = useSnapshot("cvm_public_brl", "projection");
  const q = useSnapshot("cvm_public_brl", "quality");
  const meta = useSnapshot("cvm_public_brl", "meta");
  const rows = b.data?.data?.ratios ?? [];
  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-bold">Benchmark público — CVM (DFP/ITR consolidados)</h1>
      <p className="text-sm text-gray-400">
        Caso D, dados públicos reais <Badge text="REAL — PÚBLICO" tone="blue" />. Companhias resolvidas pelo cadastro CVM:{" "}
        {(meta.data?.data?.entities ?? []).map((e: any) => `${e.name} (CD_CVM ${e.cd_cvm}, CNPJ ${e.cnpj})`).join(" · ")}. Referência de mercado, não cliente nem parceria.
      </p>
      <StateBox loading={b.isLoading} error={b.error}>
        <div className="grid gap-4 xl:grid-cols-2">
          {METRICS.slice(0, 4).map(([k, label]) => {
            const years = b.data?.data?.fiscal_years ?? [];
            const data = years.map((y: number) => ({ fy: String(y), ...Object.fromEntries(rows.filter((r: any) => r.fy === y).map((r: any) => [short(r.entity_name), r[k] === null ? null : +(r[k] * 100).toFixed(2)])) }));
            return (
              <Card key={k} title={`${label} (%)`}>
                <div style={{ height: 220 }}>
                  <ResponsiveContainer>
                    <BarChart data={data}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#ffffff14" />
                      <XAxis dataKey="fy" tick={{ fill: "#9ca3af", fontSize: 11 }} />
                      <YAxis tick={{ fill: "#9ca3af", fontSize: 11 }} unit="%" />
                      <Tooltip contentStyle={{ background: "#111827", border: "1px solid #374151" }} />
                      <Legend />
                      <Bar dataKey="Magalu" fill="#3b82f6" />
                      <Bar dataKey="Casas Bahia" fill="#f59e0b" />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </Card>
            );
          })}
        </div>
        <Card title="Razões por entidade e exercício">
          <DataTable rows={rows} pageSize={12} columns={[
            { key: "entity_name", label: "Entidade", render: (r: any) => short(r.entity_name) }, { key: "fy", label: "Exercício" },
            ...METRICS.map(([k, label]) => ({ key: k, label, align: "right" as const, render: (r: any) => pct(r[k]) })),
          ]} />
          <p className="mt-2 text-xs text-gray-500">{b.data?.data?.rule} EBITDA calculado = EBIT (conta 3.05) + D&A das linhas 6.01.01 da DFC; difere do EBITDA ajustado divulgado pelas companhias.</p>
        </Card>
      </StateBox>
      <StateBox loading={p.isLoading} error={p.error}>
        <Card title="Projeção autoral dos próximos 4 trimestres (cenários)">
          <DataTable rows={p.data?.data?.scenarios ?? []} columns={[
            { key: "cd_cvm", label: "Entidade", render: (r: any) => (r.cd_cvm === 22470 ? "Magalu" : "Casas Bahia") },
            { key: "scenario", label: "Cenário" }, { key: "last4q", label: "Base (últimos 4 tri)" },
            { key: "rl_last4q_cents", label: "RL últimos 4T", align: "right", render: (r: any) => money(r.rl_last4q_cents, "BRL", true) },
            { key: "growth_assumed", label: "Crescimento", align: "right", render: (r: any) => pct(r.growth_assumed) },
            { key: "rl_next4q_cents", label: "RL projetada", align: "right", render: (r: any) => money(r.rl_next4q_cents, "BRL", true) },
            { key: "gross_margin_assumed", label: "Margem bruta", align: "right", render: (r: any) => pct(r.gross_margin_assumed) },
          ]} />
          <p className="mt-2 text-xs text-amber-200">{p.data?.data?.note}</p>
        </Card>
      </StateBox>
      <StateBox loading={q.isLoading} error={q.error}>
        <Card title="Reapresentações detectadas (VERSAO > 1)">
          <DataTable rows={q.data?.data?.restatements ?? []} columns={[
            { key: "cd_cvm", label: "Entidade", render: (r: any) => (r.cd_cvm === 22470 ? "Magalu" : "Casas Bahia") },
            { key: "doc_type", label: "Documento" }, { key: "dt_refer", label: "Referência" }, { key: "max_version", label: "Versão" },
            { key: "last_pub", label: "Recebido em" },
          ]} />
          <p className="mt-2 text-xs text-gray-500">A visão padrão usa a última versão; a análise as-of usa a versão disponível na data (política em FINANCIAL_POLICY.md).</p>
        </Card>
      </StateBox>
    </div>
  );
}
