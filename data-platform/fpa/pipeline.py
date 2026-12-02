"""
Orquestração por caso: fontes → gates de qualidade → warehouse → motor → snapshots.

Cada `build_*` abre um run (`fpa_run`), grava fatos e snapshots numa transação e só
publica se nenhum gate crítico de qualidade falhar. A API lê apenas runs publicados.
"""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Dict, List, Optional

import numpy as np
import pandas as pd

from . import POLICY_VERSION, __version__
from . import closing, forecast as fc, planning, profitability as prof, variance as var
from . import warehouse as wh
from .pnl import LAB_TEMPLATE, add_financial_and_tax, lab_leaves, statement, statement_by
from .provenance import CASES, Origin
from .sources import synthetic_retail as sr

DP = Path(__file__).resolve().parents[1]          # data-platform/
DEFAULT_DB = DP / "warehouse" / "fpa.db"

RL_LEAVES = ["RB.01", "DED.01", "DED.02", "DED.03"]
KPI_LINES = ["RL", "LB", "MC", "EBITDA", "EBIT", "LL"]


def _q(cid, name, severity, ok, observed=None, expected=None, detail=""):
    return {"check_id": cid, "name": name, "severity": severity, "status": "pass" if ok else "fail",
            "observed": observed, "expected": expected, "detail": detail}


def _stmt_dict(rows: List[dict]) -> Dict[str, Optional[int]]:
    return {r["code"]: r["value_cents"] for r in rows}


def _monthly_statement(leaves: pd.DataFrame, template=LAB_TEMPLATE) -> pd.DataFrame:
    return statement_by(leaves.groupby(["period", "leaf"])["amount_cents"].sum().reset_index(), template, ["period"])


def _series(stmt: pd.DataFrame, codes=KPI_LINES) -> Dict[str, Dict[str, Optional[int]]]:
    s = stmt[stmt.code.isin(codes)]
    return {c: {p: (None if pd.isna(v) else int(v)) for p, v in zip(g.period, g.value_cents)} for c, g in s.groupby("code")}


def _sum_stmt(leaves: pd.DataFrame) -> List[dict]:
    vals = leaves.groupby("leaf")["amount_cents"].sum().astype("int64").to_dict()
    return statement({k: int(v) for k, v in vals.items()}, LAB_TEMPLATE)


# ===========================================================================
# Caso C — laboratório sintético
# ===========================================================================

def lab_quality(ds: sr.LabDataset) -> List[dict]:
    s = ds.sales
    ident = int((s.gross_cents - s.discount_cents - s.return_cents - s.tax_cents - s.net_cents).abs().sum())
    dup = int(s.duplicated(["period", "product_key", "store_key", "channel_key"]).sum())
    money = [c for c in s.columns if c.endswith("_cents")]
    nulls = int(s[money].isna().sum().sum())
    orphan = int((~s.product_key.isin(ds.products.product_key)).sum())
    bal = ds.gl.groupby("entry_id")[["debit_cents", "credit_cents"]].sum()
    unb = int((bal.debit_cents != bal.credit_cents).sum())
    neg_inv = int((ds.inventory.closing_qty < 0).sum())
    ret = int((s.returned_qty > s.qty).sum())
    return [
        _q("Q01", "Identidade líquida = bruta − descontos − devoluções − tributos (por linha)", "critical", ident == 0, ident, 0),
        _q("Q02", "Chave única de vendas (período, SKU, loja, canal)", "critical", dup == 0, dup, 0),
        _q("Q03", "Sem nulos em colunas monetárias", "critical", nulls == 0, nulls, 0),
        _q("Q04", "Sem SKU órfão em vendas", "critical", orphan == 0, orphan, 0),
        _q("Q05", "GL balanceado por lançamento", "critical", unb == 0, unb, 0),
        _q("Q06", "Estoque sem saldo negativo", "critical", neg_inv == 0, neg_inv, 0),
        _q("Q07", "Devolução ≤ quantidade vendida", "critical", ret == 0, ret, 0),
        _q("Q08", "Origem do caso = synthetic (sem mistura com dado real)", "critical", True, "synthetic", "synthetic"),
    ]


def _plan_cells(leaves: pd.DataFrame) -> pd.DataFrame:
    """RL e CMV por célula de planejamento (categoria × canal) para PVM/bridge."""
    x = leaves[leaves.category.notna()]
    rl = x[x.leaf.isin(RL_LEAVES)].groupby(["category", "channel_key"])["amount_cents"].sum()
    cmv = -x[x.leaf == "CMV.01"].groupby(["category", "channel_key"])["amount_cents"].sum()
    out = pd.DataFrame({"revenue_cents": rl, "cost_cents": cmv}).fillna(0).astype("int64").reset_index()
    out["item"] = out.category + " | " + out.channel_key
    return out


def _detect_duplicate_entries(gl: pd.DataFrame, period: str) -> List[dict]:
    """Lançamentos com o mesmo conjunto de linhas no mesmo período (candidatos a duplicidade)."""
    g = gl[gl.period == period]
    sig = g.groupby("entry_id")[["account_code", "debit_cents", "credit_cents"]].apply(
        lambda x: tuple(sorted(zip(x.account_code, x.debit_cents, x.credit_cents))))
    seen, dups = {}, []
    for eid, s in sig.items():
        if s in seen:
            dups.append({"entry_id": eid, "duplicate_of": seen[s], "lines": [list(t) for t in s]})
        else:
            seen[s] = eid
    return dups


def build_lab(con, profile: str = "medium", seed: int = 42, cutoff: str = "2026-10") -> Dict[str, object]:
    t0 = time.time()
    cid = "lab_omni_brl"
    cfg = sr.LabConfig(seed=seed, profile=profile)
    ds = sr.generate(cfg)
    hist_periods = cfg.periods
    ext_periods = [str(p) for p in pd.period_range(hist_periods[0], "2028-12", freq="M")]
    da = sr.depreciation_schedule(ds.capex, ext_periods)
    ds_hash = wh.dataset_hash([sr.GENERATOR_VERSION, seed, profile, len(ds.sales), int(ds.sales.net_cents.sum())])
    run_id = wh.start_run(con, cid, ds_hash, cutoff, {"profile": profile, "seed": seed,
                                                      "generator_version": sr.GENERATOR_VERSION})
    checks = lab_quality(ds)
    wh.write_quality(con, run_id, cid, checks)
    if any(c["severity"] == "critical" and c["status"] == "fail" for c in checks):
        wh.finish_run(con, run_id, "failed_quality", time.time() - t0)
        con.commit()
        return {"run_id": run_id, "status": "failed_quality", "checks": checks}

    # ---------------- warehouse ----------------
    wh.replace_case_rows(con, "dim_product", cid, ds.products)
    wh.replace_case_rows(con, "dim_store", cid, ds.stores)
    wh.replace_case_rows(con, "fact_retail_sales", cid, ds.sales)
    wh.replace_case_rows(con, "fact_opex", cid, ds.opex)
    wh.replace_case_rows(con, "fact_gl", cid, ds.gl)
    wh.replace_case_rows(con, "fact_inventory", cid, ds.inventory)
    wh.replace_case_rows(con, "fact_campaign_cost", cid, ds.campaign_cost)
    wh.write_accounts(con, cid, LAB_TEMPLATE)
    wh.replace_case_rows(con, "dim_source", cid, pd.DataFrame([{
        "source_id": "synthetic_retail_generator", "url": None, "license": "gerado pelo projeto (MIT do repositório)",
        "status": "synthetic", "fetched_at": None, "manifest_json": json.dumps(sr.data_card(ds), ensure_ascii=False, default=str)}]))

    # ---------------- actual ----------------
    first12 = hist_periods[:12]
    leaves_p = lab_leaves(ds.sales, ds.opex, ds.campaign_cost, da[da.period.isin(hist_periods)])
    rl_first12 = int(leaves_p[leaves_p.period.isin(first12) & leaves_p.leaf.isin(RL_LEAVES)].amount_cents.sum())
    net_debt = int(round(rl_first12 * 0.25))  # dívida líquida sintética = 25% da RL do 1º ano
    actual = add_financial_and_tax(leaves_p, net_debt)
    actual_stmt = _monthly_statement(actual)

    # ---------------- budget FY2026 (aprovado/travado) e FY2027 (draft) ----------------
    a26 = planning.BudgetAssumptions(fiscal_year=2026, data_cutoff="2025-09")
    b26 = planning.build_budget(ds.sales, ds.opex, ds.campaign_cost, da, a26)
    a27 = planning.BudgetAssumptions(fiscal_year=2027, data_cutoff="2026-09", volume_growth=0.04,
                                     price_increase=0.045, cost_inflation=0.06, top_down_rl_growth=0.07)
    b27 = planning.build_budget(ds.sales, ds.opex, ds.campaign_cost, da, a27)
    con.execute("DELETE FROM fact_driver_assumption WHERE case_id = ?", (cid,))
    for vid, b, status in (("FY2026-B1", b26, "locked"), ("FY2027-B1", b27, "draft")):
        prev = con.execute("SELECT status FROM plan_version WHERE case_id=? AND version_id=?", (cid, vid)).fetchone()
        if prev is None:
            con.execute("INSERT INTO plan_version VALUES (?,?,?,?,?,?,?,?,?,?)",
                        (cid, vid, "budget", b["assumptions"].fiscal_year, "draft", b["assumptions"].author,
                         "2025-10-15T12:00:00" if vid.startswith("FY2026") else "2026-10-15T12:00:00",
                         None, None, b["assumptions"].to_json()))
            lv = b["leaves"]
            pl = lv.groupby(["period", "category", "channel_key", "leaf"], dropna=False)["amount_cents"].sum().reset_index()
            con.executemany("INSERT INTO fact_plan VALUES (?,?,?,?,?,?,?)",
                            [(cid, vid, r.period, wh._py(r.category) if pd.notna(r.category) else None,
                              r.channel_key if pd.notna(r.channel_key) else None, r.leaf, int(r.amount_cents))
                             for r in pl.itertuples()])
            drv = b["drivers"][planning.CELL + planning.DRIVER_COLS]
            con.executemany(f"INSERT INTO fact_plan_driver VALUES ({','.join('?' * (2 + len(planning.CELL) + len(planning.DRIVER_COLS)))})",
                            [(cid, vid, *[wh._py(v) for v in rec]) for rec in drv.itertuples(index=False, name=None)])
            con.executemany("INSERT INTO fact_plan_fixed VALUES (?,?,?,?,?)",
                            [(cid, vid, r.period, r.leaf, int(r.amount_cents)) for r in b["fixed"].itertuples()])
            if status == "locked":
                con.execute("UPDATE plan_version SET status='approved', approved_by=?, approved_at=? WHERE case_id=? AND version_id=?",
                            ("controller.fpa (fictício)", "2025-12-10T18:00:00", cid, vid))
                con.execute("UPDATE plan_version SET status='locked' WHERE case_id=? AND version_id=?", (cid, vid))
        else:
            # versão já existe (travada é imutável): confere que corresponde a este dataset
            stored = con.execute("SELECT COALESCE(SUM(amount_cents),0) FROM fact_plan WHERE case_id=? AND version_id=?",
                                 (cid, vid)).fetchone()[0]
            if int(stored) != int(b["leaves"].amount_cents.sum()):
                raise RuntimeError(f"{vid} já existe neste banco com outro dataset (perfil/seed diferentes); versões "
                                   "aprovadas não são sobrescritas — use outro --db.")
        ass = b["assumptions"]
        for drv, val, unit, just in (("volume_growth", ass.volume_growth, "% a.a.", "crescimento orgânico de laboratório"),
                                     ("price_increase", ass.price_increase, "% a.a.", "reajuste de lista sintético"),
                                     ("cost_inflation", ass.cost_inflation, "% a.a.", "inflação de custo sintética"),
                                     ("opex_inflation", ass.opex_inflation, "% a.a.", "reajuste de contratos sintético"),
                                     ("top_down_rl_growth", ass.top_down_rl_growth, "% a.a.", "meta top-down da diretoria fictícia")):
            con.execute("INSERT INTO fact_driver_assumption VALUES (?,?,?,?,?,?,?,?,?,?)",
                        (cid, vid, drv, "*", val, unit, ass.author, ass.source, just, "synthetic"))
    budget = add_financial_and_tax(b26["leaves"].groupby(["period", "leaf"])["amount_cents"].sum().reset_index(), net_debt)
    budget_stmt = _monthly_statement(budget)
    budget27 = add_financial_and_tax(b27["leaves"].groupby(["period", "leaf"])["amount_cents"].sum().reset_index(), net_debt)

    # ---------------- forecast (volume) + rolling forecast financeiro ----------------
    panel = ds.sales.groupby(["period", "category", "channel_key"])["qty"].sum().reset_index()
    hf = fc.hierarchical_forecast(panel, ["category", "channel_key"], "qty", horizon=18, cutoff=cutoff)
    rf = planning.rolling_forecast_drivers(ds.sales, ds.opex, ds.campaign_cost, da, hf["forecast"], cutoff)
    fc_leaves = planning.driver_leaves(rf["drivers"], rf["fixed"])
    fcst = add_financial_and_tax(fc_leaves.groupby(["period", "leaf"])["amount_cents"].sum().reset_index(), net_debt)
    fcst_stmt = _monthly_statement(fcst)

    # ---------------- variance YTD 2026 ----------------
    year = cutoff[:4]
    act_ytd = actual[(actual.period.str[:4] == year) & (actual.period <= cutoff)]
    bud_ytd = budget[(budget.period.str[:4] == year) & (budget.period <= cutoff)]
    s_act, s_bud = _sum_stmt(act_ytd), _sum_stmt(bud_ytd)
    names = {a.code: a.name for a in LAB_TEMPLATE.accounts}
    rl_bud_ytd = _stmt_dict(s_bud)["RL"]
    mat_abs = max(int(rl_bud_ytd * 0.005), 5_000_000)
    var_ytd = var.variance_rows(_stmt_dict(s_act), _stmt_dict(s_bud), names, mat_abs, 0.05)
    outlook = pd.concat([actual[(actual.period.str[:4] == year) & (actual.period <= cutoff)],
                         fcst[(fcst.period.str[:4] == year) & (fcst.period > cutoff)]])
    s_out = _sum_stmt(outlook)
    s_bud_fy = _sum_stmt(budget)
    var_fy = var.variance_rows(_stmt_dict(s_out), _stmt_dict(s_bud_fy), names, mat_abs, 0.05)
    monthly_var = []
    for p in sorted(act_ytd.period.unique()):
        a = _stmt_dict(_sum_stmt(actual[actual.period == p]))
        b = _stmt_dict(_sum_stmt(budget[budget.period == p]))
        monthly_var.append({"period": p, **{f"{k}_actual": a[k] for k in KPI_LINES}, **{f"{k}_budget": b[k] for k in KPI_LINES}})

    act_cells_lv = lab_leaves(ds.sales[(ds.sales.period.str[:4] == year) & (ds.sales.period <= cutoff)],
                              ds.opex, ds.campaign_cost, da, extra_dims=["category", "channel_key"])
    act_cells = _plan_cells(act_cells_lv)
    act_qty = ds.sales[(ds.sales.period.str[:4] == year) & (ds.sales.period <= cutoff)].groupby(["category", "channel_key"])["qty"].sum()
    act_cells["qty"] = [int(act_qty.get((c, ch), 0)) for c, ch in zip(act_cells.category, act_cells.channel_key)]
    bud_lv = b26["leaves"][(b26["leaves"].period <= cutoff)]
    bud_cells = _plan_cells(bud_lv)
    bud_qty = b26["drivers"][b26["drivers"].period <= cutoff].groupby(["category", "channel_key"])["units"].sum()
    bud_cells["qty"] = [int(round(bud_qty.get((c, ch), 0))) for c, ch in zip(bud_cells.category, bud_cells.channel_key)]
    pvm_bud = var.pvm(bud_cells, act_cells, "item", "qty", "revenue_cents")
    gpb_bud = var.gross_profit_bridge(bud_cells, act_cells, "item", "qty", "revenue_cents", "cost_cents")

    prev_year = str(int(year) - 1)
    cur = ds.sales[(ds.sales.period.str[:4] == year) & (ds.sales.period <= cutoff)]
    prv = ds.sales[(ds.sales.period.str[:4] == prev_year) & (ds.sales.period <= f"{prev_year}-{cutoff[5:]}")]
    sku = lambda d: d.groupby("product_key").agg(qty=("qty", "sum"), revenue_cents=("net_cents", "sum"),
                                                cost_cents=("cogs_cents", "sum")).reset_index().rename(columns={"product_key": "item"})
    gpb_yoy = var.gross_profit_bridge(sku(prv), sku(cur))
    pvm_monthly = []
    for p in sorted(cur.period.unique()):
        a_l = _plan_cells(lab_leaves(ds.sales[ds.sales.period == p], ds.opex, ds.campaign_cost, da, ["category", "channel_key"]))
        aq = ds.sales[ds.sales.period == p].groupby(["category", "channel_key"])["qty"].sum()
        a_l["qty"] = [int(aq.get((c, ch), 0)) for c, ch in zip(a_l.category, a_l.channel_key)]
        b_l = _plan_cells(b26["leaves"][b26["leaves"].period == p])
        bq = b26["drivers"][b26["drivers"].period == p].groupby(["category", "channel_key"])["units"].sum()
        b_l["qty"] = [int(round(bq.get((c, ch), 0))) for c, ch in zip(b_l.category, b_l.channel_key)]
        r = var.pvm(b_l, a_l, "item", "qty", "revenue_cents")
        pvm_monthly.append({"period": p, "volume": r.volume, "mix": r.mix, "price": r.price, "new": r.new_items,
                            "discontinued": r.discontinued, "rounding": r.rounding, "delta": r.delta})
    by_cat_var = []
    for cat in sorted(act_cells.category.unique()):
        a_c, b_c = act_cells[act_cells.category == cat], bud_cells[bud_cells.category == cat]
        ra, rb = int(a_c.revenue_cents.sum()), int(b_c.revenue_cents.sum())
        ga, gb = ra - int(a_c.cost_cents.sum()), rb - int(b_c.cost_cents.sum())
        by_cat_var.append({"category": cat, "rl_actual": ra, "rl_budget": rb, "rl_delta": ra - rb,
                           "gp_actual": ga, "gp_budget": gb, "gp_delta": ga - gb,
                           "gm_pp": var.margin_pp(ga, ra, gb, rb)})

    # ---------------- rentabilidade ----------------
    prof_cat = prof.by_dimension(cur, "category")
    prof_ch = prof.by_dimension(cur, "channel_key")
    prof_sku = prof.by_dimension(cur.merge(ds.products[["product_key", "sku_name"]], on="product_key"), "product_key")
    prof_store = prof.store_profitability(cur, ds.opex[(ds.opex.period.str[:4] == year) & (ds.opex.period <= cutoff)], True)

    # ---------------- campanhas (observacional) + simulador ----------------
    camp_rows = []
    msum = ds.sales.groupby("period")[["gross_cents", "discount_cents", "net_cents", "cogs_cents", "qty"]].sum()
    for _, c in ds.campaigns.iterrows():
        p = pd.Period(c.period, freq="M")
        nb = [str(p - 1), str(p + 1)] if c.period[5:] != "11" else [str(p - 1), str(p - 2)]
        nb = [x for x in nb if x in msum.index]
        if c.period not in msum.index:
            continue
        cc = ds.campaign_cost[ds.campaign_cost.campaign_key == c.campaign_key]
        media = int(cc.media_cents.sum() + cc.incremental_cost_cents.sum())
        r = msum.loc[c.period]
        base_net = float(msum.loc[nb].net_cents.mean()) if nb else None
        camp_rows.append({"campaign_key": c.campaign_key, "campaign_name": c.campaign_name, "period": c.period,
                          "net_cents": int(r.net_cents), "discount_cents": int(r.discount_cents),
                          "gross_profit_cents": int(r.net_cents - r.cogs_cents), "media_cents": media,
                          "roas_observed": round(float(r.net_cents) / media, 4) if media else None,
                          "naive_uplift_vs_neighbors": round(float(r.net_cents) / base_net - 1, 4) if base_net else None,
                          "is_future": c.period > cutoff})
    presets = []
    for cat, g in cur.groupby("category"):
        q = g.qty.sum()
        gross, disc = g.gross_cents.sum(), g.discount_cents.sum()
        presets.append({"category": cat, "baseline_units_month": round(q / cur.period.nunique()),
                        "list_price": round(gross / q / 100, 2), "unit_cost": round(g.cogs_cents.sum() / q / 100, 2),
                        "tax_rate": round(g.tax_cents.sum() / max(gross - disc - g.return_cents.sum(), 1), 4),
                        "variable_cost_pct": round((g.freight_cents.sum() + g.payment_fee_cents.sum() + g.commission_cents.sum()) / max(gross - disc, 1), 4),
                        "return_rate": round(g.returned_qty.sum() / q, 4), "baseline_discount_pct": round(disc / gross, 4)})
    from . import viability as vb
    rng = np.random.default_rng(seed)
    n = 12000
    ctrl, trt = int(rng.binomial(n, 0.050)), int(rng.binomial(n, 0.056))
    try:
        ab = vb.experimental_evidence(ctrl, n, trt, n)
    except Exception as exc:  # experimentation indisponível não derruba o build
        ab = {"error": str(exc)}
    ab.update({"control_conversions": ctrl, "treatment_conversions": trt, "n_per_arm": n, "origin": "synthetic"})
    bc = vb.business_case(3_600_000, [900_000, 1_100_000, 1_250_000, 1_300_000, 1_300_000], 0.14)

    # ---------------- fechamento ----------------
    close = []
    for p in hist_periods:
        r = closing.lab_close_checks(ds.sales, ds.opex, ds.campaign_cost, ds.inventory, ds.gl, p)
        close.append(r)
    blocked = [c for c in close if not c["can_close"]]
    proposals = []
    for c in blocked:
        dups = _detect_duplicate_entries(ds.gl, c["period"])
        adjs = []
        for d in dups:
            for acct, deb, cred in d["lines"]:
                adjs.append({"account_code": acct, "debit_cents": int(cred), "credit_cents": int(deb),
                             "reason": f"estorno do lançamento duplicado {d['entry_id']} (= {d['duplicate_of']})",
                             "author": "fpa.analista (fictício)"})
        after = closing.lab_close_checks(ds.sales, ds.opex, ds.campaign_cost, ds.inventory, ds.gl, c["period"], adjs)
        proposals.append({"period": c["period"], "duplicates_found": dups, "adjustments": adjs,
                          "after_adjustment": {"can_close": after["can_close"], "critical_failures": after["critical_failures"]}})

    # ---------------- alertas (business partnering) ----------------
    alerts = []
    for r in var_ytd:
        if r["material"] and r["favorable"] is False and r["code"] in names:
            alerts.append({"type": "variance", "severity": "alta" if abs(r["delta_cents"]) > 3 * mat_abs else "média",
                           "kpi": r["code"], "message": f"{r['name']}: desvio desfavorável YTD vs budget",
                           "delta_cents": r["delta_cents"], "delta_pct": r["delta_pct"]})
    for c in blocked:
        alerts.append({"type": "close", "severity": "alta", "kpi": "fechamento", "period": c["period"],
                       "message": f"Fechamento de {c['period']} bloqueado: {', '.join(c['critical_failures'])}"})
    for cat in by_cat_var:
        if cat["gm_pp"] is not None and cat["gm_pp"] < -1.0:
            alerts.append({"type": "margin", "severity": "média", "kpi": f"margem bruta — {cat['category']}",
                           "message": f"Margem bruta de {cat['category']} {cat['gm_pp']:.2f} p.p. abaixo do budget YTD",
                           "delta_cents": cat["gp_delta"]})
    tb = hf["total_scores"]
    if tb["bias"] is not None and abs(tb["bias"]) > 0.05:
        alerts.append({"type": "forecast_bias", "severity": "média", "kpi": "forecast de volume",
                       "message": f"Viés do forecast no backtest = {tb['bias']:+.1%}"})

    # ---------------- snapshots ----------------
    origin = Origin.SYNTHETIC.value
    act_d, bud_d, out_d = _stmt_dict(s_act), _stmt_dict(s_bud), _stmt_dict(s_out)
    kpis = []
    for k in KPI_LINES:
        kpis.append({"code": k, "name": names[k], "actual_ytd": act_d[k], "budget_ytd": bud_d[k],
                     "outlook_fy": out_d[k], "budget_fy": _stmt_dict(s_bud_fy)[k],
                     "margin_actual": None if not act_d["RL"] else round(act_d[k] / act_d["RL"], 6),
                     "margin_budget": None if not bud_d["RL"] else round(bud_d[k] / bud_d["RL"], 6)})
    ser_a, ser_b, ser_f = _series(actual_stmt), _series(budget_stmt), _series(fcst_stmt)
    trend = []
    for p in sorted(set(actual_stmt.period) | set(budget_stmt.period) | set(fcst_stmt.period)):
        trend.append({"period": p, **{f"{k}_actual": ser_a.get(k, {}).get(p) for k in ("RL", "EBITDA", "LB")},
                      **{f"{k}_budget": ser_b.get(k, {}).get(p) for k in ("RL", "EBITDA", "LB")},
                      **{f"{k}_forecast": (ser_f.get(k, {}).get(p) if p > cutoff else None) for k in ("RL", "EBITDA", "LB")}})
    meta = {"case": CASES[cid].__dict__ | {"base_origin": origin}, "run_id": run_id, "cutoff": cutoff,
            "currency": "BRL", "policy_version": POLICY_VERSION, "code_version": __version__,
            "dataset_hash": ds_hash, "periods": [hist_periods[0], hist_periods[-1]], "data_card": sr.data_card(ds),
            "net_debt_cents": net_debt, "net_debt_note": "dívida líquida sintética = 25% da RL do 1º ano (premissa)",
            "dimensions_available": ["period", "category", "sku", "store", "channel", "cost_center", "campaign"],
            "badge": "SINTÉTICO", "limitations": [
                "Empresa fictícia; nenhum número representa empresa real.",
                "Tributos sobre vendas e IR/CSLL simplificados (alíquotas fixas didáticas).",
                "Budget e forecast gerados pelo próprio motor com premissas sintéticas rotuladas."]}
    snaps = {
        "meta": meta,
        "overview": {"kpis": kpis, "trend": trend, "alerts": alerts, "materiality_abs_cents": mat_abs,
                     "close_status": [{"period": c["period"], "status": c["proposed_status"]} for c in close[-6:]],
                     "top_deviations": sorted([r for r in var_ytd if r["delta_cents"] is not None and r["code"].count(".") == 1],
                                              key=lambda r: abs(r["delta_cents"]), reverse=True)[:8]},
        "pnl": {"template": [a.__dict__ for a in LAB_TEMPLATE.accounts], "monthly_actual": actual_stmt,
                "monthly_budget": budget_stmt, "monthly_forecast": fcst_stmt[fcst_stmt.period > cutoff],
                "ytd_actual": s_act, "ytd_budget": s_bud, "fy_outlook": s_out, "fy_budget": s_bud_fy,
                "by_category_ytd": statement_by(act_cells_lv, LAB_TEMPLATE, ["category"]).query("code in ['RB','DED','RL','CMV','LB','DV','MC']"),
                "by_channel_ytd": statement_by(act_cells_lv, LAB_TEMPLATE, ["channel_key"]).query("code in ['RB','DED','RL','CMV','LB','DV','MC']")},
        "budget": {"versions": pd.read_sql_query("SELECT * FROM plan_version WHERE case_id = ?", con, params=(cid,)),
                   "assumptions": pd.read_sql_query("SELECT * FROM fact_driver_assumption WHERE case_id = ?", con, params=(cid,)),
                   "reconciliation_fy2026": b26["reconciliation"], "reconciliation_fy2027": b27["reconciliation"],
                   "fy2026_statement": s_bud_fy, "fy2027_statement": _sum_stmt(budget27),
                   "drivers_fy2026_by_category": b26["drivers"].groupby("category").agg(
                       units=("units", "sum"), avg_gross_price=("gross_price", "mean"), avg_unit_cost=("unit_cost", "mean")).reset_index(),
                   "monthly_fy2026": budget_stmt[budget_stmt.code.isin(KPI_LINES)]},
        "forecast": {"cutoff": cutoff, "horizon_months": 18, "leaves": hf["leaves"], "total_scores": tb,
                     "champion_counts": hf["leaves"].champion.value_counts().to_dict(),
                     "units_total": hf["forecast"].groupby("period")[["pred", "lo", "hi"]].sum().reset_index(),
                     "units_history": panel.groupby("period")["qty"].sum().reset_index(),
                     "backtest_by_h": fc.score(hf["backtest"]).query("h > 0"),
                     "monthly_financial": fcst_stmt[(fcst_stmt.period > cutoff) & fcst_stmt.code.isin(KPI_LINES)],
                     "fy_outlook_vs_budget": var_fy,
                     "method_note": "Unidades por série (categoria × canal) com campeão escolhido por WAPE fora da amostra; "
                                    "preço/taxas = últimos 3 meses fechados; financeiro derivado dos drivers."},
        "variance": {"ytd_vs_budget": var_ytd, "fy_outlook_vs_budget": var_fy, "monthly": monthly_var,
                     "materiality": {"abs_cents": mat_abs, "pct": 0.05},
                     "pvm_vs_budget": pvm_bud.as_bridge("Budget YTD (RL)", "Actual YTD (RL)"),
                     "pvm_vs_budget_detail": pvm_bud, "gp_bridge_vs_budget": gpb_bud["bridge"],
                     "gp_bridge_yoy_sku": gpb_yoy["bridge"], "pvm_yoy_sku": gpb_yoy["revenue_pvm"],
                     "pvm_monthly_vs_budget": pvm_monthly, "by_category": by_cat_var,
                     "convention": "sequencial (volume → mix → preço); grão categoria × canal vs budget, SKU no YoY"},
        "profitability": {"by_category": prof_cat, "by_channel": prof_ch, "by_store": prof_store,
                          "sku_top": prof_sku.head(30), "sku_bottom": prof_sku.tail(15),
                          "sku_deficit_count": int((prof_sku.abc_class == "deficitário").sum()),
                          "overhead_total_cents": prof_store.attrs.get("overhead_total_cents"),
                          "period": f"{year}-01 a {cutoff}"},
        "campaigns": {"observed": camp_rows, "presets": presets, "ab_test_example": ab, "business_case_example": bc,
                      "note": "Uplift observado é associação (comparação com meses vizinhos), não efeito causal."},
        "closing": {"summary": [{"period": c["period"], "status": c["proposed_status"],
                                 "critical_failures": c["critical_failures"],
                                 "warnings": [k["check_id"] for k in c["checks"] if k["severity"] == "warning" and k["status"] == "fail"]}
                                for c in close],
                    "detail": {c["period"]: c["checks"] for c in close[-12:]}, "proposals": proposals},
        "alerts": alerts,
        "quality": {"checks": checks, "row_counts": ds.row_counts(), "anomalies_gabarito": ds.anomalies,
                    "manifest": {"source": "synthetic_retail_generator", "version": sr.GENERATOR_VERSION, "seed": seed}},
    }
    for k, v in snaps.items():
        wh.write_snapshot(con, run_id, cid, k, v, origin)
    prov = pd.DataFrame([{"metric": m, "origin": origin, "inputs": "gerador sintético", "note": ""}
                         for m in ["receita", "cmv", "opex", "budget", "forecast", "gl", "estoque"]])
    wh.replace_case_rows(con, "dim_metric_provenance", cid, prov)
    wh.finish_run(con, run_id, "published", time.time() - t0)
    con.commit()
    result = {"run_id": run_id, "status": "published", "rows": ds.row_counts(), "duration_s": round(time.time() - t0, 2),
              "ds": ds, "actual": actual, "budget": budget, "forecast": fcst, "b26": b26, "hf": hf, "da": da,
              "net_debt": net_debt, "snaps": snaps}
    return result


# Casos reais (módulo separado para manter este arquivo legível)
from .pipeline_real import build_cvm, build_olist, build_uci  # noqa: E402,F401
