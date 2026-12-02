"""
Exportações a partir dos snapshots publicados (mesmo run_id em todos os arquivos):

- Excel (`fpa_workbook_<run>.xlsx`, xlsxwriter): abas Readme/Provenance, Inputs, Data (tabela
  longa), Actual, Budget, Forecast, P&L (SUMIFS sobre Data), Variance, PVM, Profitability,
  Campaigns (simulador em fórmulas), Reconciliation, Actions, Benchmark, KPIs e Checks.
  O xlsxwriter não calcula fórmulas: cada fórmula tem ao lado o valor do motor Python e a
  aba Checks compara os dois quando o arquivo é aberto/recalculado no Excel/LibreOffice.
  A paridade foi verificada fora do Excel com o avaliador `formulas` quando instalado
  (ver docs/fpa/EVIDENCE_MANIFEST.json); tabelas dinâmicas nativas NÃO são geradas.
- BI (`bi/`): star schema em CSV + Parquet, calendário, `measures.dax`, `load.pq` (Power Query M).
- Pacote executivo: `management_pack_<run>.pptx` e `monthly_report_<run>.html`.
"""
from __future__ import annotations

import hashlib
import html
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List

import pandas as pd

from . import POLICY_VERSION
from .warehouse import latest_snapshot

LAB = "lab_omni_brl"
KPI = ["RL", "LB", "MC", "EBITDA", "EBIT", "LL"]


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _snaps(con, case: str, keys: List[str]) -> Dict[str, object]:
    return {k: latest_snapshot(con, case, k) for k in keys}


def _brl(c):
    return None if c is None else c / 100.0


# ---------------------------------------------------------------------------
# Excel
# ---------------------------------------------------------------------------

def build_workbook(con, out: Path) -> Path:
    import xlsxwriter

    s = _snaps(con, LAB, ["meta", "overview", "pnl", "budget", "forecast", "variance", "profitability",
                          "campaigns", "closing", "alerts", "quality"])
    if not s["meta"]:
        raise RuntimeError("caso laboratório sem snapshot publicado")
    cvm = _snaps(con, "cvm_public_brl", ["meta", "benchmark"])
    run_id = s["meta"]["run_id"]
    path = out / f"fpa_workbook_{run_id}.xlsx"
    wb = xlsxwriter.Workbook(str(path))
    money = wb.add_format({"num_format": "#,##0.00;[Red]-#,##0.00"})
    pct = wb.add_format({"num_format": "0.0%"})
    bold = wb.add_format({"bold": True})
    head = wb.add_format({"bold": True, "bg_color": "#1F2937", "font_color": "#FFFFFF"})
    warn = wb.add_format({"bold": True, "font_color": "#B91C1C"})
    inp = wb.add_format({"bg_color": "#FEF3C7", "num_format": "0.00%"})
    inpn = wb.add_format({"bg_color": "#FEF3C7", "num_format": "#,##0.00"})
    good = wb.add_format({"bg_color": "#DCFCE7"})
    bad = wb.add_format({"bg_color": "#FEE2E2"})

    # Readme / Provenance
    ws = wb.add_worksheet("Readme")
    lines = [
        ("RetentIQ — Retail FP&A (workbook gerado pelo motor Python)", bold),
        (f"run_id: {run_id}", None), (f"caso: {s['meta']['case']['label']}", None),
        (f"moeda: BRL · política: {POLICY_VERSION} · corte do actual: {s['meta']['cutoff']}", None),
        ("ORIGEM: DADOS SINTÉTICOS (empresa fictícia). Nenhum valor representa empresa real.", warn),
        ("Fórmulas: P&L usa SUMIFS sobre a tabela Data; Variance/PVM/Campaigns usam fórmulas auditáveis.", None),
        ("Cada fórmula tem ao lado o 'valor do motor' (Python). A aba Checks compara os dois.", None),
        ("Células amarelas (Inputs/Campaigns) são premissas editáveis; as demais são calculadas.", None),
        ("Proteção de planilha é organizacional (sem senha), não segurança criptográfica.", None),
        ("Tabelas dinâmicas nativas não são geradas por esta biblioteca: ver docs/fpa/BI_GUIDE.md.", None),
        (f"gerado em {datetime.now(timezone.utc).isoformat(timespec='seconds')}", None),
    ]
    for i, (t, f) in enumerate(lines):
        ws.write(i, 0, t, f)
    ws.set_column(0, 0, 110)

    # Data (tabela longa): cenário × período × linha
    data = []
    for scen, key in (("Actual", "monthly_actual"), ("Budget", "monthly_budget"), ("Forecast", "monthly_forecast")):
        for r in s["pnl"][key]:
            if r["value_cents"] is not None:
                data.append([scen, r["period"], r["period"][:4], r["code"], r["name"], _brl(r["value_cents"])])
    wd = wb.add_worksheet("Data")
    wd.add_table(0, 0, len(data), 5, {"name": "tData", "data": data, "style": "Table Style Light 9",
                                       "columns": [{"header": h} for h in ("Cenario", "Periodo", "Ano", "Codigo", "Linha", "Valor")]})
    wd.set_column(0, 4, 14)
    wd.set_column(5, 5, 18, money)

    # P&L YTD com SUMIFS + valor do motor
    cutoff = s["meta"]["cutoff"]
    year = cutoff[:4]
    wp = wb.add_worksheet("P&L")
    hdr = ["Código", "Linha", "Actual YTD (fórmula)", "Budget YTD (fórmula)", "Δ", "Δ %", "Favorável?",
           "Actual YTD (motor)", "Budget YTD (motor)", "Paridade"]
    for j, h in enumerate(hdr):
        wp.write(0, j, h, head)
    ytd_a = {r["code"]: r["value_cents"] for r in s["pnl"]["ytd_actual"]}
    ytd_b = {r["code"]: r["value_cents"] for r in s["pnl"]["ytd_budget"]}
    for i, a in enumerate(s["pnl"]["template"], start=1):
        r = i + 1
        wp.write(i, 0, a["code"])
        wp.write(i, 1, a["name"], bold if a["kind"] != "leaf" else None)
        crit = f'tData[Codigo],$A{r},tData[Ano],"{year}",tData[Periodo],"<={cutoff}"'
        wp.write_formula(i, 2, f'=SUMIFS(tData[Valor],tData[Cenario],"Actual",{crit})', money)
        wp.write_formula(i, 3, f'=SUMIFS(tData[Valor],tData[Cenario],"Budget",{crit})', money)
        wp.write_formula(i, 4, f"=C{r}-D{r}", money)
        wp.write_formula(i, 5, f'=IF(D{r}=0,"N/A",(C{r}-D{r})/ABS(D{r}))', pct)
        wp.write_formula(i, 6, f'=IF(E{r}>0,"sim",IF(E{r}<0,"não","—"))')
        wp.write(i, 7, _brl(ytd_a.get(a["code"])), money)
        wp.write(i, 8, _brl(ytd_b.get(a["code"])), money)
        wp.write_formula(i, 9, f"=AND(ABS(C{r}-H{r})<0.005,ABS(D{r}-I{r})<0.005)")
    n_pl = len(s["pnl"]["template"])
    wp.conditional_format(1, 4, n_pl, 4, {"type": "cell", "criteria": "<", "value": 0, "format": bad})
    wp.conditional_format(1, 4, n_pl, 4, {"type": "cell", "criteria": ">", "value": 0, "format": good})
    wp.set_column(0, 0, 9)
    wp.set_column(1, 1, 46)
    wp.set_column(2, 9, 18)
    wp.autofilter(0, 0, n_pl, 9)
    wp.freeze_panes(1, 2)

    # Actual / Budget / Forecast mensais (KPIs)
    for name, key in (("Actual", "monthly_actual"), ("Budget", "monthly_budget"), ("Forecast", "monthly_forecast")):
        w = wb.add_worksheet(name)
        rows = [r for r in s["pnl"][key] if r["code"] in KPI]
        periods = sorted({r["period"] for r in rows})
        w.write(0, 0, "Linha", head)
        for j, p in enumerate(periods, 1):
            w.write(0, j, p, head)
        for i, k in enumerate(KPI, 1):
            w.write(i, 0, k, bold)
            vals = {r["period"]: r["value_cents"] for r in rows if r["code"] == k}
            for j, p in enumerate(periods, 1):
                w.write(i, j, _brl(vals.get(p)), money)
        w.set_column(0, 0, 10)
        w.set_column(1, len(periods), 14)
        ch = wb.add_chart({"type": "line"})
        for i, k in enumerate(("RL", "EBITDA"), 1):
            row = KPI.index(k) + 1
            ch.add_series({"name": k, "categories": [name, 0, 1, 0, len(periods)], "values": [name, row, 1, row, len(periods)]})
        ch.set_title({"name": f"{name}: RL e EBITDA (R$)"})
        w.insert_chart(8, 1, ch, {"x_scale": 2, "y_scale": 1.2})

    # Inputs (premissas do budget) com validação de dados
    wi = wb.add_worksheet("Inputs")
    wi.write_row(0, 0, ["Versão", "Driver", "Valor", "Unidade", "Autor", "Fonte", "Justificativa"], head)
    for i, a in enumerate(s["budget"]["assumptions"], 1):
        wi.write_row(i, 0, [a["version_id"], a["driver"]])
        wi.write(i, 2, a["value"], inp)
        wi.write_row(i, 3, [a["unit"], a["author"], a["source"], a["justification"]])
    wi.data_validation(1, 2, len(s["budget"]["assumptions"]), 2,
                       {"validate": "decimal", "criteria": "between", "minimum": -0.5, "maximum": 1.0,
                        "error_message": "Premissa fora da faixa permitida (−50% a +100%)."})
    wi.set_column(0, 6, 20)

    # Variance YTD com fórmulas
    wv = wb.add_worksheet("Variance")
    wv.write_row(0, 0, ["Código", "Linha", "Actual", "Budget", "Δ (fórmula)", "Δ % (fórmula)", "Material (motor)", "Δ (motor)", "Paridade"], head)
    vr = s["variance"]["ytd_vs_budget"]
    for i, r in enumerate(vr, 1):
        x = i + 1
        wv.write_row(i, 0, [r["code"], r["name"]])
        wv.write(i, 2, _brl(r["actual_cents"]), money)
        wv.write(i, 3, _brl(r["base_cents"]), money)
        wv.write_formula(i, 4, f'=IF(OR(C{x}="",D{x}=""),"N/A",C{x}-D{x})', money)
        wv.write_formula(i, 5, f'=IF(OR(D{x}="",D{x}=0),"N/A",(C{x}-D{x})/ABS(D{x}))', pct)
        wv.write(i, 6, "sim" if r["material"] else "não")
        wv.write(i, 7, _brl(r["delta_cents"]), money)
        wv.write_formula(i, 8, f'=IF(H{x}="",TRUE,ABS(E{x}-H{x})<0.005)')
    wv.conditional_format(1, 4, len(vr), 4, {"type": "data_bar", "bar_color": "#60A5FA"})
    wv.set_column(1, 1, 44)
    wv.set_column(2, 8, 16)

    # PVM: bridge + fórmula de fechamento
    wpv = wb.add_worksheet("PVM")
    row = 0
    for title, key in (("PVM da receita líquida — Actual YTD vs Budget YTD (categoria × canal)", "pvm_vs_budget"),
                       ("Bridge de lucro bruto — Actual vs Budget", "gp_bridge_vs_budget"),
                       ("Bridge de lucro bruto YoY por SKU", "gp_bridge_yoy_sku")):
        wpv.write(row, 0, title, bold)
        row += 1
        start = row
        for b in s["variance"][key]:
            wpv.write(row, 0, b["step"])
            wpv.write(row, 1, _brl(b["value_cents"]), money)
            wpv.write(row, 2, b["kind"])
            row += 1
        end = row - 1
        wpv.write(row, 0, "Checagem: base + Σ efeitos = atual")
        wpv.write_formula(row, 1, f'=ROUND(B{start + 1}+SUMIFS(B{start + 1}:B{end + 1},C{start + 1}:C{end + 1},"delta")-B{end + 1},2)=0')
        ch = wb.add_chart({"type": "column"})
        ch.add_series({"name": title[:30], "categories": ["PVM", start, 0, end, 0], "values": ["PVM", start, 1, end, 1]})
        ch.set_legend({"none": True})
        wpv.insert_chart(start, 4, ch, {"x_scale": 1.3, "y_scale": 0.9})
        row += 14
    wpv.set_column(0, 0, 40)
    wpv.set_column(1, 1, 18)

    # Profitability
    wr = wb.add_worksheet("Profitability")
    wr.write_row(0, 0, ["Categoria", "Unidades", "Receita líquida", "Lucro bruto", "Contribuição", "Margem bruta %",
                        "Contribuição % (fórmula)", "ABC"], head)
    for i, r in enumerate(s["profitability"]["by_category"], 1):
        x = i + 1
        wr.write(i, 0, r["category"])
        wr.write(i, 1, r["qty"])
        wr.write(i, 2, _brl(r["net_cents"]), money)
        wr.write(i, 3, _brl(r["gross_profit_cents"]), money)
        wr.write(i, 4, _brl(r["contribution_cents"]), money)
        wr.write(i, 5, r["gross_margin_pct"], pct)
        wr.write_formula(i, 6, f'=IF(C{x}=0,"N/A",E{x}/C{x})', pct)
        wr.write(i, 7, r["abc_class"])
    n = len(s["profitability"]["by_category"])
    wr.conditional_format(1, 5, n, 5, {"type": "3_color_scale"})
    wr.set_column(0, 7, 18)

    # Campaigns: simulador em fórmulas (espelha fpa.viability.simulate_campaign)
    wc = wb.add_worksheet("Campaigns")
    pre = s["campaigns"]["presets"][0]
    labels = [("Unidades baseline/mês", pre["baseline_units_month"], inpn), ("Uplift de volume", 0.25, inp),
              ("Preço de lista (R$)", pre["list_price"], inpn), ("Desconto campanha", 0.15, inp),
              ("Desconto baseline", pre["baseline_discount_pct"], inp), ("Custo unitário (R$)", pre["unit_cost"], inpn),
              ("Tributos s/ venda", pre["tax_rate"], inp), ("Custos variáveis % receita", pre["variable_cost_pct"], inp),
              ("Taxa de devolução", pre["return_rate"], inp), ("Canibalização", 0.10, inp),
              ("Mídia (R$)", 50000.0, inpn), ("Custo fixo incremental (R$)", 10000.0, inpn)]
    wc.write(0, 0, f"Simulador de campanha — preset da categoria {pre['category']} (premissas editáveis em amarelo)", bold)
    for i, (lab, val, f) in enumerate(labels, 2):
        wc.write(i, 0, lab)
        wc.write(i, 1, val, f)
    # B3..B14 = entradas
    calc = [
        ("Contribuição unitária baseline", "=B5*(1-B7)*(1-B11)*(1-B9)-B5*(1-B7)*B10-B8*(1-B11)"),
        ("Contribuição unitária campanha", "=B5*(1-B6)*(1-B11)*(1-B9)-B5*(1-B6)*B10-B8*(1-B11)"),
        ("Unidades incrementais", "=B3*B4*(1-B12)"),
        ("Contribuição incremental antes do investimento", "=(B3+B19)*B18-B3*B17"),
        ("Investimento", "=B13+B14"),
        ("Lucro incremental", "=B20-B21"),
        ("ROI incremental", '=IF(B21>0,(B20-B21)/B21,"N/A")'),
        ("ROAS (receita/mídia — não é lucro)", '=IF(B13>0,(B3+B19)*B5*(1-B6)/B13,"N/A")'),
        ("Break-even (unidades incrementais)", '=IF(B18>0,(B21+B3*(B17-B18))/B18,"inviável: contribuição ≤ 0")'),
    ]
    for i, (lab, fml) in enumerate(calc, 16):
        wc.write(i, 0, lab, bold)
        wc.write_formula(i, 1, fml, money if "ROI" not in lab and "ROAS" not in lab else wb.add_format({"num_format": "0.00"}))
    from .viability import CampaignInput, simulate_campaign
    py = simulate_campaign(CampaignInput(baseline_units=pre["baseline_units_month"], uplift_pct=0.25, list_price=pre["list_price"],
                                         discount_pct=0.15, unit_cost=pre["unit_cost"], tax_rate=pre["tax_rate"],
                                         variable_cost_pct=pre["variable_cost_pct"], return_rate=pre["return_rate"],
                                         cannibalization_pct=0.10, media_cost=50000.0, fixed_incremental_cost=10000.0,
                                         baseline_discount_pct=pre["baseline_discount_pct"]))
    wc.write(15, 2, "Motor Python", head)
    wc.write(15, 3, "Paridade", head)
    pyvals = [py["unit_contribution_baseline"], py["unit_contribution_campaign"], py["incremental_units"],
              py["incremental_contribution_before_investment"], py["investment"], py["incremental_profit"],
              py["roi_incremental"], py["roas"], py["break_even_incremental_units"]]
    for i, v in enumerate(pyvals, 16):
        wc.write(i, 2, v)
        wc.write_formula(i, 3, f'=IF(ISNUMBER(B{i + 1}),ABS(B{i + 1}-C{i + 1})<0.01,B{i + 1}=C{i + 1})')
    wc.write(26, 0, "Observado (laboratório): campanhas históricas — uplift vs meses vizinhos é ASSOCIAÇÃO, não causalidade", warn)
    wc.write_row(27, 0, ["Campanha", "Período", "Receita líquida", "Mídia", "ROAS observado", "Uplift ingênuo"], head)
    for i, c in enumerate(s["campaigns"]["observed"], 28):
        wc.write_row(i, 0, [c["campaign_name"], c["period"]])
        wc.write(i, 2, _brl(c["net_cents"]), money)
        wc.write(i, 3, _brl(c["media_cents"]), money)
        wc.write(i, 4, c["roas_observed"])
        wc.write(i, 5, c["naive_uplift_vs_neighbors"], pct)
    wc.set_column(0, 0, 46)
    wc.set_column(1, 5, 18)

    # Reconciliation
    wrc = wb.add_worksheet("Reconciliation")
    wrc.write_row(0, 0, ["Período", "Status proposto", "Falhas críticas", "Alertas"], head)
    for i, c in enumerate(s["closing"]["summary"], 1):
        wrc.write_row(i, 0, [c["period"], c["status"], ",".join(c["critical_failures"]), ",".join(c["warnings"])])
    wrc.conditional_format(1, 1, len(s["closing"]["summary"]), 1,
                           {"type": "text", "criteria": "containing", "value": "blocked", "format": bad})
    wrc.set_column(0, 3, 20)

    # Actions (modelo; o workflow vivo fica na API)
    wa = wb.add_worksheet("Actions")
    wa.write_row(0, 0, ["Alerta", "Hipótese", "Dono (fictício)", "Prazo", "Status", "Evidência"], head)
    for i, a in enumerate(s["alerts"], 1):
        wa.write_row(i, 0, [a["message"], "a investigar (hipótese, não causa)", "", "", "aberta", ""])
    wa.data_validation(1, 4, max(len(s["alerts"]), 1) + 50, 4,
                       {"validate": "list", "source": ["aberta", "em andamento", "concluída", "cancelada"]})
    wa.set_column(0, 0, 70)
    wa.set_column(1, 5, 22)

    # Benchmark CVM (caso D — nunca somado com o laboratório)
    wbm = wb.add_worksheet("Benchmark")
    wbm.write(0, 0, "Caso D — CVM (real, público). Somente razões; não misturar com o laboratório.", warn)
    wbm.write_row(1, 0, ["Entidade", "Exercício", "Margem bruta", "Margem EBIT", "Margem líquida", "EBITDA calculado %", "SG&A / RL"], head)
    for i, r in enumerate((cvm["benchmark"] or {}).get("ratios", []), 2):
        wbm.write_row(i, 0, [r["entity_name"], r["fy"]])
        for j, k in enumerate(("gross_margin", "ebit_margin", "net_margin", "ebitda_calc_margin", "sga_to_revenue"), 2):
            wbm.write(i, j, r[k], pct)
    wbm.set_column(0, 0, 52)
    wbm.set_column(1, 6, 16)

    # KPIs
    wk = wb.add_worksheet("KPIs")
    wk.write_row(0, 0, ["KPI", "Actual YTD", "Budget YTD", "Outlook FY", "Budget FY", "Margem actual", "Margem budget"], head)
    for i, k in enumerate(s["overview"]["kpis"], 1):
        wk.write(i, 0, k["name"])
        for j, f in enumerate(("actual_ytd", "budget_ytd", "outlook_fy", "budget_fy"), 1):
            wk.write(i, j, _brl(k[f]), money)
        wk.write(i, 5, k["margin_actual"], pct)
        wk.write(i, 6, k["margin_budget"], pct)
    wk.set_column(0, 0, 30)
    wk.set_column(1, 6, 18)

    # Checks
    wch = wb.add_worksheet("Checks")
    wch.write_row(0, 0, ["Checagem", "Resultado (fórmula)"], head)
    checks = [
        ("P&L: todas as linhas com paridade fórmula × motor", f"=AND('P&L'!J2:J{n_pl + 1})"),
        ("P&L: RL = Receita bruta + Deduções (Actual)", "=ABS(INDEX('P&L'!C:C,MATCH(\"RL\",'P&L'!A:A,0))-INDEX('P&L'!C:C,MATCH(\"RB\",'P&L'!A:A,0))-INDEX('P&L'!C:C,MATCH(\"DED\",'P&L'!A:A,0)))<0.005"),
        ("Variance: paridade Δ fórmula × motor", f"=AND(Variance!I2:I{len(vr) + 1})"),
        ("Campaigns: paridade simulador Excel × motor", "=AND(Campaigns!D17:D25)"),
    ]
    for i, (lab, fml) in enumerate(checks, 1):
        wch.write(i, 0, lab)
        wch.write_formula(i, 1, fml)
    wch.conditional_format(1, 1, len(checks), 1, {"type": "cell", "criteria": "==", "value": "FALSE", "format": bad})
    wch.set_column(0, 0, 60)
    wch.set_column(1, 1, 22)
    for w in wb.worksheets():
        if w.name not in ("Inputs", "Campaigns", "Actions"):
            w.protect("", {"autofilter": True, "sort": True, "select_locked_cells": True})
    wb.close()
    return path


# ---------------------------------------------------------------------------
# BI (star schema + DAX + Power Query)
# ---------------------------------------------------------------------------

MEASURES_DAX = """// RetentIQ FP&A — medidas DAX (modelo estrela exportado por `fpa export`)
// Convenção: valores com sinal (receitas +, custos/despesas −). Filtre SEMPRE um único CaseId.
Revenue Net := CALCULATE(SUM(fact_pnl[amount]), dim_account[code] IN {"RB.01","DED.01","DED.02","DED.03"})
Gross Revenue := CALCULATE(SUM(fact_pnl[amount]), dim_account[code] = "RB.01")
CMV := -CALCULATE(SUM(fact_pnl[amount]), dim_account[code] = "CMV.01")
Gross Profit := [Revenue Net] - [CMV]
Gross Margin % := DIVIDE([Gross Profit], [Revenue Net])
Contribution := [Gross Profit] + CALCULATE(SUM(fact_pnl[amount]), dim_account[code] IN {"DV.01","DV.02","DV.03"})
Contribution % := DIVIDE([Contribution], [Revenue Net])
Actual := CALCULATE([Revenue Net], fact_pnl[scenario] = "Actual")
Budget := CALCULATE([Revenue Net], fact_pnl[scenario] = "Budget")
Forecast := CALCULATE([Revenue Net], fact_pnl[scenario] = "Forecast")
Variance vs Budget := [Actual] - [Budget]
Variance % := DIVIDE([Variance vs Budget], ABS([Budget]))
Revenue YTD := TOTALYTD([Actual], dim_date[date])
WAPE := DIVIDE(SUMX(fact_backtest, ABS(fact_backtest[actual] - fact_backtest[pred])), SUMX(fact_backtest, ABS(fact_backtest[actual])))
Case Guard := IF(HASONEVALUE(dim_case[case_id]), 1, BLANK())   // use como filtro visual: impede somar casos
"""

LOAD_PQ = """// Power Query M — carregar os CSVs exportados (ajuste a pasta)
let
    Pasta = "C:\\\\caminho\\\\para\\\\fpa_exports\\\\bi\\\\",
    Ler = (nome as text) => Csv.Document(File.Contents(Pasta & nome & ".csv"), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
    fact_pnl = Table.TransformColumnTypes(Table.PromoteHeaders(Ler("fact_pnl")),
        {{"amount", type number}, {"period", type text}, {"scenario", type text}, {"code", type text}, {"case_id", type text}})
in
    fact_pnl
"""


def export_bi(con, out: Path) -> List[Path]:
    bi = out / "bi"
    bi.mkdir(parents=True, exist_ok=True)
    files = []
    pnl = latest_snapshot(con, LAB, "pnl")
    rows = []
    for scen, key in (("Actual", "monthly_actual"), ("Budget", "monthly_budget"), ("Forecast", "monthly_forecast")):
        for r in pnl[key]:
            if r["kind"] == "leaf" and r["value_cents"] is not None:
                rows.append({"case_id": LAB, "scenario": scen, "period": r["period"], "code": r["code"], "amount": r["value_cents"] / 100})
    tables = {
        "fact_pnl": pd.DataFrame(rows),
        "dim_account": pd.read_sql_query("SELECT * FROM dim_account", con),
        "dim_case": pd.read_sql_query("SELECT * FROM dim_case", con),
        "dim_product": pd.read_sql_query("SELECT * FROM dim_product WHERE case_id = ?", con, params=(LAB,)),
        "dim_store": pd.read_sql_query("SELECT * FROM dim_store WHERE case_id = ?", con, params=(LAB,)),
        "fact_retail_sales": pd.read_sql_query("SELECT * FROM fact_retail_sales WHERE case_id = ?", con, params=(LAB,)),
        "plan_version": pd.read_sql_query("SELECT case_id, version_id, kind, fiscal_year, status FROM plan_version", con),
        "fact_public_statement_dre": pd.read_sql_query(
            "SELECT * FROM fact_public_statement WHERE statement = 'DRE'", con),
    }
    fcst = latest_snapshot(con, LAB, "forecast")
    tables["dim_date"] = pd.DataFrame({"date": pd.date_range("2023-11-01", "2028-12-01", freq="MS")})
    tables["dim_date"]["period"] = tables["dim_date"].date.dt.strftime("%Y-%m")
    tables["dim_date"]["year"] = tables["dim_date"].date.dt.year
    tables["dim_date"]["quarter"] = tables["dim_date"].date.dt.quarter
    tables["fact_backtest_by_h"] = pd.DataFrame(fcst["backtest_by_h"])
    for name, df in tables.items():
        p = bi / f"{name}.csv"
        df.to_csv(p, index=False, encoding="utf-8")
        files.append(p)
        pq = bi / f"{name}.parquet"
        df.to_parquet(pq, index=False)
        files.append(pq)
    (bi / "measures.dax").write_text(MEASURES_DAX, encoding="utf-8")
    (bi / "load.pq").write_text(LOAD_PQ, encoding="utf-8")
    files += [bi / "measures.dax", bi / "load.pq"]
    return files


# ---------------------------------------------------------------------------
# Pacote executivo (PPTX + HTML)
# ---------------------------------------------------------------------------

def _fmt_mi(c):
    return "N/A" if c is None else f"R$ {c / 100 / 1e6:,.2f} mi".replace(",", "X").replace(".", ",").replace("X", ".")


def build_pack(con, out: Path) -> List[Path]:
    s = _snaps(con, LAB, ["meta", "overview", "variance", "closing", "alerts", "forecast"])
    run_id = s["meta"]["run_id"]
    try:  # python-pptx é opcional (requirements-optional.txt): sem ele, gera só o HTML
        from pptx import Presentation
        from pptx.chart.data import CategoryChartData
        from pptx.enum.chart import XL_CHART_TYPE
        from pptx.util import Inches, Pt
    except ImportError:
        return [_monthly_html(s, out)]
    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(13.33), Inches(7.5)

    def slide(title, subtitle=None):
        sl = prs.slides.add_slide(prs.slide_layouts[5])
        sl.shapes.title.text = title
        if subtitle:
            tb = sl.shapes.add_textbox(Inches(0.5), Inches(6.8), Inches(12.3), Inches(0.5)).text_frame
            tb.text = subtitle
            tb.paragraphs[0].runs[0].font.size = Pt(11)
        return sl

    tag = f"DADOS SINTÉTICOS · run_id {run_id} · corte {s['meta']['cutoff']} · BRL"
    sl = prs.slides.add_slide(prs.slide_layouts[0])
    sl.shapes.title.text = "Varejo Lab — Pacote executivo FP&A"
    sl.placeholders[1].text = f"Empresa fictícia (laboratório). {tag}"

    sl = slide("KPIs — Actual YTD vs Budget e Outlook do ano", tag)
    rows = s["overview"]["kpis"]
    tbl = sl.shapes.add_table(len(rows) + 1, 5, Inches(0.5), Inches(1.5), Inches(12.3), Inches(3.5)).table
    for j, h in enumerate(["KPI", "Actual YTD", "Budget YTD", "Outlook FY (actual + forecast)", "Budget FY"]):
        tbl.cell(0, j).text = h
    for i, k in enumerate(rows, 1):
        for j, v in enumerate([k["name"], _fmt_mi(k["actual_ytd"]), _fmt_mi(k["budget_ytd"]), _fmt_mi(k["outlook_fy"]),
                               _fmt_mi(k["budget_fy"])]):
            tbl.cell(i, j).text = v

    for title, key in (("Bridge de receita líquida (PVM) — Budget → Actual YTD", "pvm_vs_budget"),
                       ("Bridge de lucro bruto — Budget → Actual YTD", "gp_bridge_vs_budget")):
        sl = slide(title, tag + " · convenção sequencial volume → mix → preço")
        cd = CategoryChartData()
        br = [b for b in s["variance"][key] if b["kind"] == "total" or b["value_cents"] != 0]
        cd.categories = [b["step"] for b in br]
        cd.add_series("R$ mi", [round(b["value_cents"] / 100 / 1e6, 3) for b in br])
        ch = sl.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(0.7), Inches(1.4), Inches(12), Inches(5.2), cd).chart
        ch.has_legend = False
        ch.plots[0].has_data_labels = True

    sl = slide("Alertas e ações (hipóteses a validar — não são causas confirmadas)", tag)
    tb = sl.shapes.add_textbox(Inches(0.6), Inches(1.4), Inches(12), Inches(5)).text_frame
    tb.word_wrap = True
    for i, a in enumerate(s["alerts"][:10]):
        p = tb.paragraphs[0] if i == 0 else tb.add_paragraph()
        p.text = f"• {a['message']} — dono/prazo: definir no workflow de ações (simulado)"
        p.runs[0].font.size = Pt(14)

    sl = slide("Metodologia, riscos e limitações", tag)
    tb = sl.shapes.add_textbox(Inches(0.6), Inches(1.4), Inches(12), Inches(5)).text_frame
    tb.word_wrap = True
    fc = s["forecast"]["total_scores"]
    items = ["Motor único em Python; dinheiro em centavos; DRE com sinais (Δ>0 = favorável).",
             "PVM exato (Fraction) com itens novos/descontinuados separados e linha explícita de arredondamento.",
             f"Forecast de volume: campeão por WAPE fora da amostra (total WAPE {fc['wape']:.1%}, viés {fc['bias']:+.1%}).",
             "Budget FY2026 travado (imutável no banco); outlook = actual até o corte + forecast.",
             *s["meta"]["limitations"]]
    for i, t in enumerate(items):
        p = tb.paragraphs[0] if i == 0 else tb.add_paragraph()
        p.text = "• " + t
        p.runs[0].font.size = Pt(14)
    pp = out / f"management_pack_{run_id}.pptx"
    prs.save(str(pp))
    return [pp, _monthly_html(s, out)]


def _monthly_html(s: Dict[str, object], out: Path) -> Path:
    """Relatório mensal em HTML (mesmos números do PPTX; não depende de biblioteca opcional)."""
    run_id = s["meta"]["run_id"]
    k = {x["code"]: x for x in s["overview"]["kpis"]}
    trs = "".join(f"<tr><td>{html.escape(x['name'])}</td><td>{_fmt_mi(x['actual_ytd'])}</td><td>{_fmt_mi(x['budget_ytd'])}</td>"
                  f"<td>{_fmt_mi(x['outlook_fy'])}</td><td>{_fmt_mi(x['budget_fy'])}</td></tr>" for x in s["overview"]["kpis"])
    al = "".join(f"<li>{html.escape(a['message'])}</li>" for a in s["alerts"])
    br = "".join(f"<tr><td>{html.escape(b['step'])}</td><td>{_fmt_mi(b['value_cents'])}</td></tr>" for b in s["variance"]["pvm_vs_budget"])
    doc = f"""<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Relatório mensal FP&A — {html.escape(run_id)}</title>
<style>body{{font-family:system-ui,sans-serif;max-width:960px;margin:2rem auto;padding:0 1rem;color:#111}}
.badge{{background:#fde68a;padding:.2rem .5rem;border-radius:.3rem;font-weight:600}}table{{border-collapse:collapse;width:100%;margin:1rem 0}}
td,th{{border-bottom:1px solid #ddd;padding:.4rem;text-align:right}}td:first-child,th:first-child{{text-align:left}}</style></head><body>
<h1>Relatório mensal — Varejo Lab</h1><p><span class="badge">DADOS SINTÉTICOS</span> run_id <code>{html.escape(run_id)}</code> ·
corte {s['meta']['cutoff']} · BRL · política {POLICY_VERSION}</p>
<h2>Resultado</h2><table><tr><th>KPI</th><th>Actual YTD</th><th>Budget YTD</th><th>Outlook FY</th><th>Budget FY</th></tr>{trs}</table>
<p>Margem bruta YTD: {k['LB']['margin_actual']:.1%} (budget {k['LB']['margin_budget']:.1%}).</p>
<h2>Bridge PVM da receita líquida</h2><table><tr><th>Etapa</th><th>Valor</th></tr>{br}</table>
<h2>Alertas (hipóteses a investigar)</h2><ul>{al}</ul>
<p><small>Gerado pelo motor Python do RetentIQ. Empresa fictícia: nenhum número representa empresa real.</small></p></body></html>"""
    hp = out / f"monthly_report_{run_id}.html"
    hp.write_text(doc, encoding="utf-8")
    return hp


def budget_import_template(out: Path) -> Path:
    """Modelo de importação de premissas (aba Premissas: driver | valor | categoria)."""
    import xlsxwriter

    p = out / "budget_import_template.xlsx"
    wb = xlsxwriter.Workbook(str(p))
    ws = wb.add_worksheet("Premissas")
    head = wb.add_format({"bold": True})
    ws.write_row(0, 0, ["driver", "valor", "categoria"], head)
    rows = [("volume", 0.03, None), ("preco", 0.02, None), ("custo", 0.04, None), ("desconto_pp", 0.01, None),
            ("opex", 0.0, None), ("volume_categoria", 0.10, "Smartphones")]
    for i, r in enumerate(rows, 1):
        ws.write_row(i, 0, [r[0], r[1]] + ([r[2]] if r[2] else []))
    ws.data_validation(1, 0, 200, 0, {"validate": "list",
                                      "source": ["volume", "preco", "custo", "desconto_pp", "opex", "volume_categoria"]})
    ws.data_validation(1, 1, 200, 1, {"validate": "decimal", "criteria": "between", "minimum": -0.5, "maximum": 1.0})
    ws.write(9, 0, "Valores em fração (0,03 = +3%). desconto_pp = pontos percentuais somados à taxa. Dados sintéticos.")
    ws.set_column(0, 2, 22)
    wb.close()
    return p


def export_all(db: Path, out: Path) -> Dict[str, object]:
    out.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True)
    try:
        files = [build_workbook(con, out), *export_bi(con, out), *build_pack(con, out), budget_import_template(out)]
        run_id = latest_snapshot(con, LAB, "meta")["run_id"]
    finally:
        con.close()
    manifest = {"run_id": run_id, "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "files": [{"path": str(p.relative_to(out)).replace("\\", "/"), "sha256": _sha(p), "bytes": p.stat().st_size}
                          for p in files]}
    (out / "export_manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    return manifest
