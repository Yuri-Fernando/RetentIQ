"use client";

import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Badge, Card, DataTable, NA, StateBox, Term, Waterfall } from "../../../components/fpa/ui";
import { favorClass, millions, money, num, pct, useFpaContext, useSnapshot } from "../../../lib/fpa";

function PvmMeta({ d }: { d: any }) {
  return (
    <p className="mt-1 text-xs text-gray-500">
      itens comparáveis {num(d.n_comparable)} · novos {num(d.n_new)} · descontinuados {num(d.n_discontinued)} · excluídos (qtd. negativa) {d.excluded?.length ?? 0} · arredondamento {money(d.rounding)}
    </p>
  );
}

export default function VariancePage() {
  const { caseId, current } = useFpaContext();
  const s = useSnapshot(caseId === "cvm_public_brl" ? null : caseId, "variance");
  const cur = current?.currency ?? "BRL";
  const d = s.data?.data;
  if (caseId === "cvm_public_brl") return <div className="space-y-4"><h1 className="text-2xl font-bold">Variance/PVM</h1><NA reason="Demonstrações públicas não têm preço/volume por item; compare razões em 10 · Benchmark." /></div>;
  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-bold">Variance analysis e <Term k="PVM">PVM</Term></h1>
      <StateBox loading={s.isLoading} error={s.error} empty={!d && "Sem variance para este caso."}>
        {d && caseId === "lab_omni_brl" && (
          <>
            <div className="grid gap-4 xl:grid-cols-2">
              <Card title="Receita líquida — Budget YTD → Actual YTD (categoria × canal)"><Waterfall steps={d.pvm_vs_budget} /><PvmMeta d={d.pvm_vs_budget_detail} /></Card>
              <Card title="Lucro bruto — Budget → Actual (com efeito de custo unitário)"><Waterfall steps={d.gp_bridge_vs_budget} /></Card>
            </div>
            <div className="grid gap-4 xl:grid-cols-2">
              <Card title="Lucro bruto YoY por SKU (jan–out 2025 → jan–out 2026)"><Waterfall steps={d.gp_bridge_yoy_sku} /><PvmMeta d={d.pvm_yoy_sku} /></Card>
              <Card title="PVM mensal vs budget (R$ mi)">
                <div style={{ height: 300 }}>
                  <ResponsiveContainer>
                    <BarChart data={d.pvm_monthly_vs_budget.map((m: any) => ({ period: m.period, Volume: millions(m.volume), Mix: millions(m.mix), Preço: millions(m.price) }))}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#ffffff14" />
                      <XAxis dataKey="period" tick={{ fill: "#9ca3af", fontSize: 11 }} />
                      <YAxis tick={{ fill: "#9ca3af", fontSize: 11 }} />
                      <Tooltip contentStyle={{ background: "#111827", border: "1px solid #374151" }} />
                      <Legend />
                      <Bar dataKey="Volume" fill="#6366f1" />
                      <Bar dataKey="Mix" fill="#f59e0b" />
                      <Bar dataKey="Preço" fill="#10b981" />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </Card>
            </div>
            <Card title="Desvios YTD por linha da DRE (actual × budget)">
              <DataTable rows={d.ytd_vs_budget} pageSize={40} columns={[
                { key: "name", label: "Linha" },
                { key: "actual_cents", label: "Actual", align: "right", render: (r: any) => money(r.actual_cents, cur, true) },
                { key: "base_cents", label: "Budget", align: "right", render: (r: any) => money(r.base_cents, cur, true) },
                { key: "delta_cents", label: "Δ", align: "right", render: (r: any) => <span className={favorClass(r.delta_cents)}>{money(r.delta_cents, cur, true)}</span> },
                { key: "delta_pct", label: "Δ %", align: "right", render: (r: any) => pct(r.delta_pct) },
                { key: "favorable", label: "Favorável", render: (r: any) => (r.favorable === null ? "—" : r.favorable ? "sim" : "não") },
                { key: "material", label: "Material", render: (r: any) => (r.material ? <Badge text="material" tone="red" /> : "") },
              ]} />
              <p className="mt-2 text-xs text-gray-500">Materialidade: |Δ| ≥ {money(d.materiality.abs_cents, cur, true)} e |Δ%| ≥ {pct(d.materiality.pct)}. Convenção: {d.convention}.</p>
            </Card>
            <Card title="Receita e margem bruta por categoria — actual × budget YTD">
              <DataTable rows={d.by_category} columns={[
                { key: "category", label: "Categoria" },
                { key: "rl_delta", label: "Δ RL", align: "right", render: (r: any) => <span className={favorClass(r.rl_delta)}>{money(r.rl_delta, cur, true)}</span> },
                { key: "gp_delta", label: "Δ lucro bruto", align: "right", render: (r: any) => <span className={favorClass(r.gp_delta)}>{money(r.gp_delta, cur, true)}</span> },
                { key: "gm_pp", label: "Δ margem (p.p.)", align: "right", render: (r: any) => <span className={favorClass(r.gm_pp)}>{r.gm_pp === null ? "N/A" : `${r.gm_pp.toFixed(2)} p.p.`}</span> },
              ]} />
              <p className="mt-2 text-xs text-gray-500">Causas são hipóteses até haver evidência; registre a investigação em 9 · Ações.</p>
            </Card>
          </>
        )}
        {d && caseId === "uci_gbp" && (
          <Card title="PVM YoY da receita (item = stock_code, GBP)"><Waterfall steps={d.pvm_yoy} currency="GBP" /><PvmMeta d={d.pvm_yoy_detail} /><p className="text-xs text-gray-500">{d.convention}. Sem budget na fonte: só comparação ano contra ano.</p></Card>
        )}
        {d && caseId === "olist_brl" && (
          <div className="grid gap-4 xl:grid-cols-2">
            <Card title="PVM YoY do GMV por produto (entregues, 1º semestre)"><Waterfall steps={d.pvm_yoy_product} /><PvmMeta d={d.pvm_yoy_product_detail} /></Card>
            <Card title="PVM YoY do GMV por categoria"><Waterfall steps={d.pvm_yoy_category} /><PvmMeta d={d.pvm_yoy_category_detail} /></Card>
            <p className="text-xs text-amber-200 xl:col-span-2">{d.warning} {d.convention}.</p>
          </div>
        )}
      </StateBox>
    </div>
  );
}
