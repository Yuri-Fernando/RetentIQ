"use client";

import { useEffect, useState } from "react";
import { Badge, Btn, Card, DataTable, Field, inputCls, Kpi, NA, StateBox, Term } from "../../../components/fpa/ui";
import { can, favorClass, FPA, fpaRequest, money, num, pct, useFpaContext, useSnapshot } from "../../../lib/fpa";

const PCT_FIELDS = ["uplift_pct", "discount_pct", "baseline_discount_pct", "tax_rate", "variable_cost_pct", "return_rate", "cannibalization_pct"];
const LABELS: Record<string, string> = {
  baseline_units: "Unidades baseline (mês)", uplift_pct: "Uplift de volume (%)", list_price: "Preço de lista (R$)",
  discount_pct: "Desconto da campanha (%)", baseline_discount_pct: "Desconto baseline (%)", unit_cost: "Custo unitário (R$)",
  tax_rate: "Tributos s/ venda (%)", variable_cost_pct: "Custos variáveis (% receita)", return_rate: "Devolução (%)",
  cannibalization_pct: "Canibalização (%)", media_cost: "Mídia (R$)", fixed_incremental_cost: "Custo fixo incremental (R$)",
};
const brl = (v: number | null | undefined) => (v === null || v === undefined ? "N/A" : money(Math.round(v * 100)));

export default function CampaignsPage() {
  const { caseId, user } = useFpaContext();
  const lab = caseId === "lab_omni_brl";
  const s = useSnapshot(lab ? caseId : null, "campaigns");
  const d = s.data?.data;
  const [cat, setCat] = useState<string>("");
  const [form, setForm] = useState<Record<string, string>>({});
  const [res, setRes] = useState<any>(null);
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!d?.presets?.length) return;
    const p = d.presets.find((x: any) => x.category === cat) ?? d.presets[0];
    setCat(p.category);
    setForm({
      baseline_units: String(p.baseline_units_month), uplift_pct: "25", list_price: String(p.list_price), discount_pct: "15",
      baseline_discount_pct: String(+(p.baseline_discount_pct * 100).toFixed(2)), unit_cost: String(p.unit_cost),
      tax_rate: String(+(p.tax_rate * 100).toFixed(2)), variable_cost_pct: String(+(p.variable_cost_pct * 100).toFixed(2)),
      return_rate: String(+(p.return_rate * 100).toFixed(2)), cannibalization_pct: "10", media_cost: "50000", fixed_incremental_cost: "10000",
    });
    setRes(null);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [d, cat]);

  if (!lab) return <div className="space-y-4"><h1 className="text-2xl font-bold">Campanhas e viabilidade</h1><NA reason="Os casos observados não têm custo de mídia, margem nem desenho experimental; o simulador roda sobre o laboratório (premissas rotuladas)." /></div>;

  async function simulate() {
    setBusy(true);
    setErr(null);
    try {
      const inputs: Record<string, number> = {};
      for (const [k, v] of Object.entries(form)) {
        const n = parseFloat(String(v).replace(",", "."));
        if (!Number.isNaN(n)) inputs[k] = PCT_FIELDS.includes(k) ? n / 100 : n;
      }
      const r = await fpaRequest<any>(`${FPA}/campaign-simulations`, { method: "POST", body: { inputs } });
      setRes(r.result);
    } catch (e) {
      setErr((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-bold">Campanhas, promoções e viabilidade</h1>
      <StateBox loading={s.isLoading} error={s.error}>
        {d && (
          <>
            <Card title="Simulador de campanha (motor Python)" right={
              <select aria-label="preset de categoria" className={inputCls} value={cat} onChange={(e) => setCat(e.target.value)}>
                {d.presets.map((p: any) => <option key={p.category}>{p.category}</option>)}
              </select>}>
              <div className="grid grid-cols-2 gap-2 md:grid-cols-4">
                {Object.keys(LABELS).map((k) => (
                  <Field key={k} label={LABELS[k]}><input className={inputCls} inputMode="decimal" value={form[k] ?? ""} onChange={(e) => setForm({ ...form, [k]: e.target.value })} /></Field>
                ))}
              </div>
              <div className="mt-3 flex items-center gap-3">
                <Btn onClick={simulate} disabled={busy || !can(user?.role, "scenario:run")}>{busy ? "Simulando…" : "Simular"}</Btn>
                <span className="text-xs text-gray-500">Preset = médias YTD da categoria no laboratório (sintético). Uplift é premissa, não efeito medido.</span>
              </div>
              {err && <p role="alert" className="mt-2 text-sm text-rose-400">{err}</p>}
              {res && (
                <div className="mt-4 space-y-3">
                  <div className="grid grid-cols-2 gap-3 md:grid-cols-5">
                    <Kpi label="Lucro incremental" value={brl(res.incremental_profit)} tone={favorClass(res.incremental_profit)} sub={`investimento ${brl(res.investment)}`} />
                    <Kpi label="ROI incremental" value={res.roi_incremental === null ? "N/A" : pct(res.roi_incremental)} sub="(contrib. incr. − invest.) / invest." />
                    <Kpi label={<Term k="ROAS">ROAS</Term>} value={res.roas === null ? "N/A" : num(res.roas, 2)} sub="receita/mídia — não é lucro" />
                    <Kpi label="Break-even (un. incrementais)" value={res.break_even_viable ? num(res.break_even_incremental_units) : "inviável"} sub={`incremento previsto ${num(res.incremental_units)}`} />
                    <Kpi label="Contribuição unitária" value={`${brl(res.unit_contribution_campaign)}`} sub={`baseline ${brl(res.unit_contribution_baseline)}`} />
                  </div>
                  {res.flags?.map((f: string) => <Badge key={f} text={f} tone="red" />)}
                  <h3 className="text-xs uppercase text-gray-400">Sensibilidade: lucro incremental por uplift × desconto</h3>
                  <div className="overflow-x-auto">
                    <table className="text-xs">
                      <thead><tr><th className="px-2 py-1 text-left">uplift \ desconto</th>{Array.from(new Set(res.sensitivity.map((x: any) => x.discount_pct))).map((dd: any) => <th key={dd} className="px-2 py-1">{pct(dd, 0)}</th>)}</tr></thead>
                      <tbody>
                        {Array.from(new Set(res.sensitivity.map((x: any) => x.uplift_pct))).map((u: any) => (
                          <tr key={u}><td className="px-2 py-1">{pct(u, 0)}</td>
                            {res.sensitivity.filter((x: any) => x.uplift_pct === u).map((x: any) => (
                              <td key={x.discount_pct} className={`px-2 py-1 text-right tabular-nums ${x.incremental_profit >= 0 ? "bg-emerald-500/10 text-emerald-300" : "bg-rose-500/10 text-rose-300"}`}>{brl(x.incremental_profit)}</td>
                            ))}
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                  <p className="text-xs text-gray-500">{res.causal_note}</p>
                </div>
              )}
            </Card>
            <Card title="Campanhas históricas do laboratório — observacional">
              <DataTable rows={d.observed} columns={[
                { key: "campaign_name", label: "Campanha" }, { key: "period", label: "Mês" },
                { key: "net_cents", label: "Receita líquida", align: "right", render: (r: any) => money(r.net_cents, "BRL", true) },
                { key: "gross_profit_cents", label: "Lucro bruto", align: "right", render: (r: any) => money(r.gross_profit_cents, "BRL", true) },
                { key: "media_cents", label: "Mídia", align: "right", render: (r: any) => money(r.media_cents, "BRL", true) },
                { key: "roas_observed", label: "ROAS obs.", align: "right", render: (r: any) => num(r.roas_observed, 1) },
                { key: "naive_uplift_vs_neighbors", label: "Uplift ingênuo", align: "right", render: (r: any) => pct(r.naive_uplift_vs_neighbors) },
              ]} />
              <p className="mt-2 text-xs text-amber-200">{d.note}</p>
            </Card>
            <div className="grid gap-4 lg:grid-cols-2">
              <Card title="Evidência experimental (A/B SINTÉTICO via experimentation/)">
                <p className="text-sm">Controle {num(d.ab_test_example.control_conversions)}/{num(d.ab_test_example.n_per_arm)} · Tratamento {num(d.ab_test_example.treatment_conversions)}/{num(d.ab_test_example.n_per_arm)}</p>
                <p className="text-sm">Δ conversão {pct(d.ab_test_example.diff, 2)} · IC95% [{pct(d.ab_test_example.ci_low, 2)}; {pct(d.ab_test_example.ci_high, 2)}] · p = {num(d.ab_test_example.p_value, 4)} · {d.ab_test_example.significant ? <Badge text="significativo" tone="green" /> : <Badge text="não significativo" />}</p>
                <p className="mt-2 text-xs text-gray-500">{d.ab_test_example.note}</p>
              </Card>
              <Card title="Business case (exemplo): VPL, TIR e payback">
                <p className="text-sm">Investimento R$ 3,6 mi; fluxos anuais {d.business_case_example.cashflows.slice(1).map((c: number) => `R$ ${(c / 1e6).toFixed(2)} mi`).join(", ")}; taxa {pct(d.business_case_example.rate)}.</p>
                <p className="text-sm">VPL <strong className={favorClass(d.business_case_example.npv)}>R$ {(d.business_case_example.npv / 1e6).toFixed(2)} mi</strong> · TIR {pct(d.business_case_example.irr)} · payback {num(d.business_case_example.payback, 2)} anos (descontado {num(d.business_case_example.payback_discounted, 2)})</p>
                <p className="mt-2 text-xs text-gray-500">Fluxos sintéticos de laboratório; decisão registrada no workflow de ações.</p>
              </Card>
            </div>
          </>
        )}
      </StateBox>
    </div>
  );
}
