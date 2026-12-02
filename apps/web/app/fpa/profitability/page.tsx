"use client";

import { CartesianGrid, ResponsiveContainer, Scatter, ScatterChart, Tooltip, XAxis, YAxis, ZAxis } from "recharts";
import { Badge, Card, DataTable, NA, StateBox } from "../../../components/fpa/ui";
import { favorClass, money, num, pct, useFpaContext, useSnapshot } from "../../../lib/fpa";

const abcTone = (c: string) => (c === "A" ? "green" : c === "B" ? "blue" : c === "C" ? "gray" : "red") as any;

function marginCols(cur: string, dimLabel: string, dimKey: string) {
  return [
    { key: dimKey, label: dimLabel },
    { key: "qty", label: "Unidades", align: "right" as const, render: (r: any) => num(r.qty) },
    { key: "net_cents", label: "Receita líquida", align: "right" as const, render: (r: any) => money(r.net_cents, cur, true) },
    { key: "gross_margin_pct", label: "Margem bruta", align: "right" as const, render: (r: any) => pct(r.gross_margin_pct) },
    { key: "contribution_cents", label: "Contribuição", align: "right" as const, render: (r: any) => <span className={favorClass(r.contribution_cents)}>{money(r.contribution_cents, cur, true)}</span> },
    { key: "contribution_pct", label: "MC %", align: "right" as const, render: (r: any) => pct(r.contribution_pct) },
    { key: "return_rate_qty", label: "Devolução", align: "right" as const, render: (r: any) => pct(r.return_rate_qty) },
    { key: "abc_class", label: "ABC", render: (r: any) => <Badge text={r.abc_class} tone={abcTone(r.abc_class)} /> },
  ];
}

export default function ProfitabilityPage() {
  const { caseId, current } = useFpaContext();
  const s = useSnapshot(caseId === "cvm_public_brl" ? null : caseId, "profitability");
  const cur = current?.currency ?? "BRL";
  const d = s.data?.data;
  if (caseId === "cvm_public_brl") return <div className="space-y-4"><h1 className="text-2xl font-bold">Rentabilidade</h1><NA reason="A DRE pública não desce a SKU/loja; é proibido alocá-la a SKUs de outros casos." /></div>;
  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-bold">Rentabilidade comercial</h1>
      <StateBox loading={s.isLoading} error={s.error}>
        {d && caseId === "lab_omni_brl" && (
          <>
            <p className="text-sm text-gray-400">Período {d.period}. Contribuição = receita líquida − CMV − despesas variáveis atribuíveis. SKUs deficitários: <strong>{d.sku_deficit_count}</strong>.</p>
            <div className="grid gap-4 xl:grid-cols-2">
              <Card title="Por categoria"><DataTable rows={d.by_category} columns={marginCols(cur, "Categoria", "category")} /></Card>
              <Card title="Volume × margem de contribuição por SKU (top 30)">
                <div style={{ height: 320 }}>
                  <ResponsiveContainer>
                    <ScatterChart>
                      <CartesianGrid strokeDasharray="3 3" stroke="#ffffff14" />
                      <XAxis type="number" dataKey="qty" name="unidades" tick={{ fill: "#9ca3af", fontSize: 11 }} />
                      <YAxis type="number" dataKey="mc" name="MC %" unit="%" tick={{ fill: "#9ca3af", fontSize: 11 }} />
                      <ZAxis type="number" dataKey="net" range={[40, 400]} name="receita (R$ mi)" />
                      <Tooltip contentStyle={{ background: "#111827", border: "1px solid #374151" }} />
                      <Scatter data={[...d.sku_top, ...d.sku_bottom].map((r: any) => ({ qty: r.qty, mc: r.contribution_pct === null ? 0 : +(r.contribution_pct * 100).toFixed(2), net: r.net_cents / 1e8, sku: r.product_key }))} fill="#6366f1" />
                    </ScatterChart>
                  </ResponsiveContainer>
                </div>
              </Card>
            </div>
            <Card title="Por canal"><DataTable rows={d.by_channel} columns={marginCols(cur, "Canal", "channel_key")} /></Card>
            <Card title="Lojas — resultado antes e depois do rateio de overhead (separados)">
              <DataTable rows={d.by_store} columns={[
                { key: "store_key", label: "Loja" },
                { key: "net_cents", label: "Receita líquida", align: "right", render: (r: any) => money(r.net_cents, cur, true) },
                { key: "contribution_cents", label: "Contribuição", align: "right", render: (r: any) => money(r.contribution_cents, cur, true) },
                { key: "store_direct_fixed_cents", label: "Fixos diretos da loja", align: "right", render: (r: any) => money(r.store_direct_fixed_cents, cur, true) },
                { key: "store_result_before_alloc_cents", label: "Resultado antes do rateio", align: "right", render: (r: any) => <span className={favorClass(r.store_result_before_alloc_cents)}>{money(r.store_result_before_alloc_cents, cur, true)}</span> },
                { key: "overhead_alloc_cents", label: "Rateio overhead", align: "right", render: (r: any) => money(r.overhead_alloc_cents, cur, true) },
                { key: "store_result_after_alloc_cents", label: "Após rateio", align: "right", render: (r: any) => <span className={favorClass(r.store_result_after_alloc_cents)}>{money(r.store_result_after_alloc_cents, cur, true)}</span> },
              ]} />
              <p className="mt-2 text-xs text-gray-500">Overhead central {money(d.overhead_total_cents, cur, true)} rateado pela receita líquida (maior resto: soma alocada = total). O CD de e-commerce recebe rateio como qualquer unidade.</p>
            </Card>
            <div className="grid gap-4 xl:grid-cols-2">
              <Card title="SKUs — maiores contribuições"><DataTable rows={d.sku_top} pageSize={10} columns={marginCols(cur, "SKU", "product_key")} /></Card>
              <Card title="SKUs — menores contribuições"><DataTable rows={d.sku_bottom} pageSize={10} columns={marginCols(cur, "SKU", "product_key")} /></Card>
            </div>
          </>
        )}
        {d && caseId === "olist_brl" && (
          <>
            <p className="text-sm text-amber-200">{d.note}</p>
            <div className="grid gap-4 xl:grid-cols-2">
              <Card title="GMV por categoria (entregues)">
                <DataTable rows={d.by_category} columns={[
                  { key: "category", label: "Categoria" },
                  { key: "gmv_cents", label: "GMV", align: "right", render: (r: any) => money(r.gmv_cents, cur, true) },
                  { key: "items", label: "Itens", align: "right", render: (r: any) => num(r.items) },
                  { key: "avg_price_cents", label: "Preço médio", align: "right", render: (r: any) => money(r.avg_price_cents, cur) },
                  { key: "freight_share", label: "Frete/GMV", align: "right", render: (r: any) => pct(r.freight_share) },
                  { key: "sellers", label: "Vendedores", align: "right", render: (r: any) => num(r.sellers) },
                ]} />
              </Card>
              <Card title="GMV por UF do cliente">
                <DataTable rows={d.by_state} columns={[
                  { key: "customer_state", label: "UF" },
                  { key: "gmv_cents", label: "GMV", align: "right", render: (r: any) => money(r.gmv_cents, cur, true) },
                  { key: "orders", label: "Pedidos", align: "right", render: (r: any) => num(r.orders) },
                ]} />
              </Card>
              <Card title="Maiores vendedores (seller_id truncado — vendedor, não loja)">
                <DataTable rows={d.top_sellers} columns={[
                  { key: "seller_id", label: "Vendedor" },
                  { key: "gmv_cents", label: "GMV", align: "right", render: (r: any) => money(r.gmv_cents, cur, true) },
                  { key: "items", label: "Itens", align: "right", render: (r: any) => num(r.items) },
                ]} />
              </Card>
              <Card title="Meios de pagamento (grão: linha de pagamento)">
                <DataTable rows={d.payment_types} columns={[
                  { key: "payment_type", label: "Tipo" },
                  { key: "payment_cents", label: "Valor pago", align: "right", render: (r: any) => money(r.payment_cents, cur, true) },
                  { key: "lines", label: "Linhas", align: "right", render: (r: any) => num(r.lines) },
                ]} />
              </Card>
            </div>
          </>
        )}
        {d && caseId === "uci_gbp" && (
          <>
            <p className="text-sm text-amber-200">{d.note}</p>
            <div className="grid gap-4 xl:grid-cols-2">
              <Card title="Receita líquida de estornos por país">
                <DataTable rows={d.by_country} columns={[
                  { key: "country", label: "País" },
                  { key: "net_cents", label: "Receita líquida", align: "right", render: (r: any) => money(r.net_cents, cur, true) },
                  { key: "share", label: "Participação", align: "right", render: (r: any) => pct(r.share) },
                  { key: "customers", label: "Clientes", align: "right", render: (r: any) => num(r.customers) },
                ]} />
              </Card>
              <Card title="Produtos com maior receita bruta">
                <DataTable rows={d.top_products} columns={[
                  { key: "stock_code", label: "Stock code" },
                  { key: "gross_cents", label: "Receita bruta", align: "right", render: (r: any) => money(r.gross_cents, cur, true) },
                  { key: "qty", label: "Unidades", align: "right", render: (r: any) => num(r.qty) },
                ]} />
              </Card>
            </div>
          </>
        )}
      </StateBox>
    </div>
  );
}
