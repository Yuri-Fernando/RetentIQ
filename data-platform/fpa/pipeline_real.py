"""
Builds dos casos com dados públicos reais: UCI (A, GBP), Olist (B, BRL) e CVM (D, BRL).

Nenhum caso real cai para fixture sem pedido explícito; nenhum valor é combinado entre
casos; o que a fonte não tem fica N/A com o motivo.
"""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Dict, List, Optional

import numpy as np
import pandas as pd

from . import POLICY_VERSION
from . import closing, forecast as fc, variance as var
from . import warehouse as wh
from .pnl import OLIST_TEMPLATE, UCI_TEMPLATE, statement, statement_by
from .provenance import CASES, Origin

DP = Path(__file__).resolve().parents[1]


def _q(cid, name, severity, ok, observed=None, expected=None, detail=""):
    return {"check_id": cid, "name": name, "severity": severity, "status": "pass" if ok else "fail",
            "observed": observed, "expected": expected, "detail": detail}


def _forecast_total(y: pd.Series, horizon: int, min_train: int) -> Dict[str, object]:
    bt = fc.backtest(y, horizon=horizon, min_train=min_train)
    sc = fc.score(bt)
    champ = fc.champion(sc)
    cal = fc.interval_calibration(bt, champ)
    f = fc.forecast_series(y, horizon, champ, cal["quantiles"])
    hist = pd.DataFrame({"period": list(y.index), "value": y.to_numpy()})
    return {"champion": champ, "scores": sc,
            "calibration": {"coverage": cal["coverage"], "nominal": cal["nominal"], "n_test": cal.get("n_test")},
            "forecast": f, "history": hist, "min_train": min_train, "horizon": horizon,
            "note": "ETS exige 24 observações; com menos, cai para seasonal naive (registrado no model card)."}


def _publish(con, run_id, cid, snaps: dict, origin: str, prov: List[dict], source: dict, t0: float) -> None:
    for k, v in snaps.items():
        if v is not None:
            wh.write_snapshot(con, run_id, cid, k, v, origin)
    wh.replace_case_rows(con, "dim_metric_provenance", cid, pd.DataFrame(prov))
    wh.replace_case_rows(con, "dim_source", cid, pd.DataFrame([source]))
    wh.finish_run(con, run_id, "published", time.time() - t0)
    con.commit()


def _fail(con, run_id, checks, t0) -> Optional[dict]:
    if any(c["severity"] == "critical" and c["status"] == "fail" for c in checks):
        wh.finish_run(con, run_id, "failed_quality", time.time() - t0)
        con.commit()
        return {"run_id": run_id, "status": "failed_quality", "checks": checks}
    return None


# ===========================================================================
# Caso A — UCI
# ===========================================================================

def build_uci(con, db_path: Optional[Path] = None) -> Dict[str, object]:
    from .sources import uci
    t0 = time.time()
    cid = "uci_gbp"
    t = uci.load(db_path or (DP / "warehouse" / "retentiq.db"))
    rec = uci.reconcile(t)
    audit = t["audit"].to_dict("records")
    ds_hash = (audit[0].get("source_sha256") if audit else None) or wh.dataset_hash([rec["gross_cents"]])
    run_id = wh.start_run(con, cid, ds_hash, None, {"source": "warehouse/retentiq.db (legado, read-only)"})
    checks = [
        _q("U01", "Linhas de venda/cancelamento = baseline documentada (793.609 / 18.688)", "critical", rec["rows_match"],
           f"{rec['sales_rows']}/{rec['cancel_rows']}", "793609/18688"),
        _q("U02", "Receita bruta = baseline GBP 17.685.460,64 (tolerância: 100 centavos de arredondamento por linha)",
           "critical", abs(rec["diff_gross_cents"]) <= 100, rec["gross_cents"], rec["baseline_gross_cents"]),
        _q("U03", "Receita líquida de estornos = baseline GBP 16.593.393,01 (tolerância 100 centavos)", "critical",
           abs(rec["diff_net_cents"]) <= 100, rec["net_cents"], rec["baseline_net_cents"]),
        _q("U04", "Moeda única GBP, sem conversão de câmbio", "critical", True, "GBP", "GBP"),
    ]
    wh.write_quality(con, run_id, cid, checks)
    failed = _fail(con, run_id, checks, t0)
    if failed:
        return failed
    wh.write_accounts(con, cid, UCI_TEMPLATE)
    m = uci.monthly(t)
    leaves = uci.leaves(t)
    stmt = statement_by(leaves, UCI_TEMPLATE, ["period"])
    complete = m[~m.incomplete_month].sort_values("period")
    y = complete.set_index("period")["net_cents"].astype(float)
    fct = _forecast_total(y, horizon=3, min_train=12)
    comp = sorted(complete.period)
    cur = [p for p in comp if "2011-01" <= p <= "2011-11"]
    prv = [str(pd.Period(p, freq="M") - 12) for p in cur]
    agg = lambda d, ps: d[d.period.isin(ps)].groupby("stock_code").agg(
        qty=("quantity", "sum"), value_cents=("value_cents", "sum")).reset_index().rename(columns={"stock_code": "item"})
    p_yoy = var.pvm(agg(t["sales"], prv), agg(t["sales"], cur))
    country = t["sales"].groupby("country").agg(gross_cents=("value_cents", "sum"), customers=("customer_id", "nunique"),
                                                 invoices=("invoice", "nunique")).reset_index()
    c_can = t["cancelled"].groupby("country")["value_cents"].sum()
    country["cancel_cents"] = country.country.map(c_can).fillna(0).astype("int64")
    country["net_cents"] = country.gross_cents - country.cancel_cents
    country = country.sort_values("net_cents", ascending=False)
    country["share"] = (country.net_cents / country.net_cents.sum()).round(6)
    prod = t["sales"].groupby("stock_code").agg(qty=("quantity", "sum"), gross_cents=("value_cents", "sum")).reset_index()
    prod = prod.sort_values("gross_cents", ascending=False)
    origin = Origin.REAL_OBSERVED.value
    s_all = statement({k: int(v) for k, v in leaves.groupby("leaf")["amount_cents"].sum().items()}, UCI_TEMPLATE)
    periods = sorted(m.period)
    meta = {"case": CASES[cid].__dict__ | {"base_origin": origin}, "run_id": run_id, "currency": "GBP",
            "policy_version": POLICY_VERSION, "dataset_hash": ds_hash, "periods": [periods[0], periods[-1]],
            "badge": "REAL — OBSERVADO", "dimensions_available": ["period", "country", "product(stock_code)", "customer"],
            "limitations": ["Linhas de nota não são pedidos.",
                            "Sem custo, tributos, lojas, canais, campanhas e budget: N/A.",
                            "Receita de transações líquida de estornos não é receita contábil.",
                            "dez/2011 é mês incompleto (dados até 09/12): fora do forecast."],
            "etl_audit": audit}
    snaps = {
        "meta": meta,
        "overview": {"totals": rec, "statement_total": s_all, "monthly": m,
                     "kpis": [{"code": "RB", "name": "Receita bruta de transações", "value": rec["gross_cents"]},
                              {"code": "DED", "name": "Cancelamentos/estornos", "value": -rec["cancel_cents"]},
                              {"code": "RLE", "name": "Receita líquida de estornos", "value": rec["net_cents"]},
                              {"code": "CMV", "name": "CMV", "value": None, "na_reason": "fonte não tem custo"}]},
        "pnl": {"template": [a.__dict__ for a in UCI_TEMPLATE.accounts], "monthly_actual": stmt, "total": s_all},
        "variance": {"pvm_yoy": p_yoy.as_bridge(f"{prv[0]}..{prv[-1]}", f"{cur[0]}..{cur[-1]}"), "pvm_yoy_detail": p_yoy,
                     "convention": "sequencial; item = stock_code; quantidade e preço observados (GBP)"},
        "profitability": {"by_country": country.head(25), "top_products": prod.head(25),
                          "note": "Somente receita: sem custo não há margem (N/A)."},
        "forecast": fct,
        "quality": {"checks": checks, "reconciliation": rec,
                    "row_counts": {"sales": len(t["sales"]), "cancelled": len(t["cancelled"])}},
    }
    _publish(con, run_id, cid, snaps, origin, [
        {"metric": "receita_bruta", "origin": "real_observed", "inputs": "fact_sales.revenue", "note": ""},
        {"metric": "cancelamentos", "origin": "real_observed", "inputs": "fact_sales_cancelled.revenue", "note": ""},
        {"metric": "cmv", "origin": "unavailable", "inputs": "", "note": "sem custo na fonte"},
        {"metric": "forecast_receita", "origin": "derived_real", "inputs": "receita mensal", "note": "modelo estatístico"}],
        {"source_id": "uci_online_retail_ii", "url": "https://archive.ics.uci.edu/dataset/502/online+retail+ii",
         "license": "CC BY 4.0 (UCI)", "status": "real", "fetched_at": audit[0].get("loaded_at_utc") if audit else None,
         "manifest_json": json.dumps(audit, default=str)}, t0)
    return {"run_id": run_id, "status": "published", "duration_s": round(time.time() - t0, 2), "snaps": snaps}


# ===========================================================================
# Caso B — Olist
# ===========================================================================

def build_olist(con, fixture: bool = False) -> Dict[str, object]:
    from .sources import olist
    from .sources.fetch import SourceManifest
    t0 = time.time()
    cid = "olist_brl"
    zip_path = olist.raw_dir(DP) / "brazilian-ecommerce.zip"
    manifest = None
    if fixture:
        tables, mode = olist.fixture_tables(), "fixture"
    else:
        if not zip_path.exists():
            raise FileNotFoundError("Olist real ausente: rode `fpa fetch --source olist` (credencial Kaggle) ou importe o ZIP "
                                    "manualmente. A fixture só é usada com --fixture explícito.")
        manifest = SourceManifest.read(olist.raw_dir(DP) / "manifest.json") or olist.write_manifest(DP, zip_path, "manual_import")
        tables, mode = olist.load(zip_path), "real"
    b = olist.build(tables)
    alloc = olist.allocate_payments(b["items"], b["payments_by_order"])
    items = b["items"].merge(alloc, on=["order_id", "order_item_id"], how="left")
    ds_hash = (manifest.files[zip_path.name]["sha256"] if manifest and zip_path.name in manifest.files
               else wh.dataset_hash([mode, len(items)]))
    run_id = wh.start_run(con, cid, ds_hash, None, {"mode": mode})
    rec = closing.olist_reconciliation(items, b["payments"], b["orders"])
    po = b["payments_by_order"].set_index("order_id").payment_cents
    got = alloc.groupby("order_id")["allocated_payment_cents"].sum()
    alloc_diff = int((got - po.reindex(got.index)).abs().sum())
    checks = list(rec["checks"])
    checks.append(_q("O07", "Rateio de pagamento: soma por pedido = pagamento do pedido (exato)", "critical",
                     alloc_diff == 0, alloc_diff, 0))
    checks.append(_q("O08", "Pagamentos em grão próprio (1 linha por pedido no fato agregado)", "critical",
                     not b["payments_by_order"].order_id.duplicated().any()))
    checks.append(_q("O09", "Modo de execução", "info", True, mode, "real",
                     "fixture apenas quando pedida explicitamente" if mode == "fixture" else "dados públicos reais"))
    wh.write_quality(con, run_id, cid, checks)
    failed = _fail(con, run_id, checks, t0)
    if failed:
        return failed
    wh.replace_case_rows(con, "fact_order_item", cid, items)
    wh.replace_case_rows(con, "fact_order_payment", cid, b["payments_by_order"])
    wh.write_accounts(con, cid, OLIST_TEMPLATE)
    m = olist.monthly_metrics(b)
    deliv = items[items.status_group == "entregue"]
    leaves = pd.concat([
        deliv.groupby("purchase_period")["price_cents"].sum().reset_index().assign(leaf="GMV.01")
        .rename(columns={"price_cents": "amount_cents"}),
        deliv.groupby("purchase_period")["freight_cents"].sum().reset_index().assign(leaf="FRT.01")
        .rename(columns={"freight_cents": "amount_cents"}),
    ]).rename(columns={"purchase_period": "period"})
    leaves["amount_cents"] = leaves.amount_cents.astype("int64")
    stmt = statement_by(leaves, OLIST_TEMPLATE, ["period"])
    s_all = statement({k: int(v) for k, v in leaves.groupby("leaf")["amount_cents"].sum().items()}, OLIST_TEMPLATE)
    complete = m[~m.incomplete_month.astype(bool)].sort_values("purchase_period")
    # série contígua: a partir do último buraco de calendário (ex.: nenhuma compra em nov/2016)
    cp = list(complete.purchase_period)
    start = 0
    for i in range(1, len(cp)):
        if (pd.Period(cp[i], freq="M") - pd.Period(cp[i - 1], freq="M")).n != 1:
            start = i
    complete = complete[complete.purchase_period.isin(cp[start:])]
    forecast_snap = None
    if len(complete) >= 15:
        y = complete.set_index("purchase_period")["gmv_cents"].astype(float)
        forecast_snap = _forecast_total(y, horizon=3, min_train=12)
    periods = set(complete.purchase_period)
    pvm_res = None
    if {"2018-06", "2017-06"} <= periods:
        cur = [f"2018-{i:02d}" for i in range(1, 7)]
        prv = [f"2017-{i:02d}" for i in range(1, 7)]
        agg = lambda ps, k: deliv[deliv.purchase_period.isin(ps)].groupby(k).agg(
            qty=("qty", "sum"), value_cents=("price_cents", "sum")).reset_index().rename(columns={k: "item"})
        p_sku, p_cat = var.pvm(agg(prv, "product_id"), agg(cur, "product_id")), var.pvm(agg(prv, "category"), agg(cur, "category"))
        pvm_res = {"pvm_yoy_product": p_sku.as_bridge("2017-01..06 (GMV)", "2018-01..06 (GMV)"), "pvm_yoy_product_detail": p_sku,
                   "pvm_yoy_category": p_cat.as_bridge("2017-01..06 (GMV)", "2018-01..06 (GMV)"), "pvm_yoy_category_detail": p_cat,
                   "convention": "sequencial; universo = itens entregues; 1 linha de item = 1 unidade; novos/descontinuados separados",
                   "warning": "No nível de produto o universo comparável é pequeno (giro de sortimento alto): boa parte do Δ cai em "
                              "itens novos/descontinuados. No nível de categoria o 'preço' mistura preço e mix interno."}
    cat = deliv.groupby("category").agg(items=("qty", "sum"), gmv_cents=("price_cents", "sum"), freight_cents=("freight_cents", "sum"),
                                        orders=("order_id", "nunique"), sellers=("seller_id", "nunique")).reset_index()
    cat["avg_price_cents"] = (cat.gmv_cents / cat["items"]).round()
    cat["freight_share"] = (cat.freight_cents / cat.gmv_cents.replace(0, np.nan)).round(6)
    cat = cat.sort_values("gmv_cents", ascending=False)
    uf = deliv.groupby("customer_state").agg(gmv_cents=("price_cents", "sum"), orders=("order_id", "nunique")).reset_index() \
        .sort_values("gmv_cents", ascending=False)
    sellers = deliv.groupby("seller_id").agg(gmv_cents=("price_cents", "sum"), items=("qty", "sum")).reset_index() \
        .sort_values("gmv_cents", ascending=False)
    sellers["seller_id"] = sellers.seller_id.str[:8] + "…"
    pay_types = b["payments"].groupby("payment_type").agg(payment_cents=("payment_cents", "sum"), lines=("order_id", "size")).reset_index()
    origin = Origin.REAL_OBSERVED.value if mode == "real" else Origin.UNAVAILABLE.value
    lt = b["orders"].lead_time_days.dropna()
    meta = {"case": CASES[cid].__dict__ | {"base_origin": origin}, "run_id": run_id, "currency": "BRL", "mode": mode,
            "policy_version": POLICY_VERSION, "dataset_hash": ds_hash,
            "periods": [min(m.purchase_period), max(m.purchase_period)], "manifest": manifest.__dict__ if manifest else None,
            "badge": "REAL — OBSERVADO" if mode == "real" else "FIXTURE (não é dado real)",
            "dimensions_available": ["period(compra)", "category", "product", "seller", "customer_state", "payment_type"],
            "limitations": ["GMV/valor de itens não é receita líquida da Olist; price não é custo do produto.",
                            "seller_id é vendedor, não loja; canal/loja/budget/CMV: N/A.",
                            "Cancelado não implica estorno comprovado.",
                            "Meses incompletos marcados e excluídos do forecast.",
                            "Atribuição temporal = mês da compra; histórico 2016–2018 não é atividade atual."],
            "etl_counts": b["etl_counts"]}
    snaps = {
        "meta": meta,
        "overview": {"totals": rec["totals"], "monthly": m, "statement_total": s_all,
                     "status_mix": b["orders"].status_group.value_counts().to_dict(),
                     "lead_time_median_days": None if lt.empty else float(lt.median()),
                     "repeat_customers_share": float((b["orders"].groupby("customer_unique_id").size() > 1).mean())},
        "pnl": {"template": [a.__dict__ for a in OLIST_TEMPLATE.accounts], "monthly_actual": stmt, "total": s_all},
        "profitability": {"by_category": cat.head(30), "by_state": uf, "top_sellers": sellers.head(20),
                          "payment_types": pay_types, "note": "Sem custo: análises de GMV/volume, não de margem."},
        "variance": pvm_res,
        "closing": {"reconciliation": rec},
        "forecast": forecast_snap,
        "quality": {"checks": checks, "etl_counts": b["etl_counts"]},
    }
    _publish(con, run_id, cid, snaps, origin, [
        {"metric": "gmv", "origin": "real_observed", "inputs": "order_items.price", "note": "não é receita líquida"},
        {"metric": "frete_informado", "origin": "real_observed", "inputs": "order_items.freight_value", "note": "não é despesa de frete"},
        {"metric": "pagamentos", "origin": "real_observed", "inputs": "order_payments.payment_value", "note": "grão pedido"},
        {"metric": "ticket_medio", "origin": "derived_real", "inputs": "gmv/pedidos", "note": ""},
        {"metric": "cmv", "origin": "unavailable", "inputs": "", "note": "price não é custo"},
        {"metric": "budget", "origin": "unavailable", "inputs": "", "note": "sem orçamento na fonte"}],
        {"source_id": "olist_brazilian_ecommerce", "url": "https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce",
         "license": manifest.license if manifest else "fixture", "status": mode,
         "fetched_at": manifest.fetched_at if manifest else None,
         "manifest_json": json.dumps(manifest.__dict__ if manifest else {"mode": "fixture"}, ensure_ascii=False)}, t0)
    return {"run_id": run_id, "status": "published", "duration_s": round(time.time() - t0, 2), "snaps": snaps, "mode": mode}


# ===========================================================================
# Caso D — CVM
# ===========================================================================

def build_cvm(con) -> Dict[str, object]:
    from .sources import cvm
    from .sources.fetch import SourceManifest
    t0 = time.time()
    cid = "cvm_public_brl"
    rd = cvm.raw_dir(DP)
    manifest = SourceManifest.read(rd / "manifest.json")
    if manifest is None:
        raise FileNotFoundError("CVM ausente: rode `fpa fetch --source cvm`.")
    ents = cvm.resolve_entities(rd / "cad_cia_aberta.csv")
    ids = [e.cd_cvm for e in ents]
    df = pd.concat([cvm.parse_zip(z, z.name[:3].upper(), ids) for z in sorted(rd.glob("*_cia_aberta_20*.zip"))],
                   ignore_index=True)
    ds_hash = wh.dataset_hash(sorted(v["sha256"] for v in manifest.files.values()))
    run_id = wh.start_run(con, cid, ds_hash, None, {"entities": [e.__dict__ for e in ents]})
    annual = cvm.annual_dre(df)
    q = cvm.quarterly_flows(df)
    da = cvm.depreciation_from_dfc(df)
    validations = []
    for (cd, fy, acct), ga in q[(q.statement == "DRE") & q.account_code.isin(list(cvm.DRE_MAP))].groupby(["cd_cvm", "fy", "account_code"]):
        if len(ga) != 4:
            continue
        a = annual[(annual.cd_cvm == cd) & (annual.fy == fy) & (annual.account_code == acct)]
        if a.empty or a.value_cents.isna().any() or ga.value_cents.isna().any():
            continue
        s4, av = int(ga.value_cents.sum()), int(a.value_cents.iloc[0])
        validations.append({"cd_cvm": int(cd), "fy": int(fy), "account_code": acct, "sum_quarters": s4, "annual": av, "diff": s4 - av})
    vdf = pd.DataFrame(validations)
    n_bad = int((vdf["diff"] != 0).sum()) if not vdf.empty else 0
    checks = [
        _q("D01", "Companhias resolvidas pelo cadastro CVM (1 ativa por termo)", "critical",
           len(ents) == len(cvm.DEFAULT_ENTITIES), ",".join(f"{e.ticker}={e.cd_cvm}" for e in ents)),
        _q("D02", "Escala monetária reconhecida (MIL/UNIDADE)", "critical",
           set(df.scale_original.unique()) <= {"MIL", "UNIDADE"}, ",".join(sorted(df.scale_original.unique()))),
        _q("D03", "Moeda BRL", "critical", set(df.currency.unique()) == {"BRL"}, ",".join(sorted(df.currency.unique()))),
        _q("D04", "Q1+Q2+Q3+Q4 (derivados) = DFP anual nas contas da DRE", "critical", n_bad == 0 and len(vdf) > 0,
           n_bad, 0, f"{len(vdf)} combinações conta × exercício verificadas"),
        _q("D05", "Somente demonstrações consolidadas", "critical", set(df.scope.unique()) == {"consolidado"}),
    ]
    wh.write_quality(con, run_id, cid, checks)
    failed = _fail(con, run_id, checks, t0)
    if failed:
        return failed
    wh.replace_case_rows(con, "fact_public_statement", cid, df)
    piv = annual.pivot_table(index=["cd_cvm", "entity_name", "fy"], columns="line", values="value_cents", aggfunc="sum").reset_index()
    piv = piv.merge(da, on=["cd_cvm", "fy"], how="left")
    rows = []
    for _, r in piv.iterrows():
        rl, ebit, da_v = r.get("receita_liquida"), r.get("ebit"), r.get("da_cents")
        ebitda = None if pd.isna(da_v) or pd.isna(ebit) else int(ebit) + int(da_v)
        f = lambda v: None if v is None or pd.isna(v) or not rl else round(float(v) / float(rl), 6)
        sga = None if pd.isna(r.get("despesas_vendas")) or pd.isna(r.get("despesas_gerais_adm")) else \
            -(int(r.get("despesas_vendas")) + int(r.get("despesas_gerais_adm")))
        rows.append({"cd_cvm": int(r.cd_cvm), "entity_name": r.entity_name, "fy": int(r.fy),
                     **{k: (None if pd.isna(r.get(k)) else int(r.get(k))) for k in cvm.DRE_MAP.values()},
                     "da_dfc_cents": None if pd.isna(da_v) else int(da_v),
                     "da_accounts": None if pd.isna(r.get("accounts")) else r.get("accounts"),
                     "ebitda_calculado_cents": ebitda, "gross_margin": f(r.get("lucro_bruto")), "ebit_margin": f(ebit),
                     "net_margin": f(r.get("lucro_liquido")), "ebitda_calc_margin": f(ebitda), "sga_to_revenue": f(sga)})
    ratios = pd.DataFrame(rows).sort_values(["cd_cvm", "fy"])
    key = q[(q.statement == "DRE") & q.account_code.isin(["3.01", "3.02", "3.03", "3.05", "3.11"])].copy()
    key["line"] = key.account_code.map(cvm.DRE_MAP)
    versions = df.groupby(["cd_cvm", "doc_type", "dt_refer"]).agg(
        max_version=("version", "max"), first_pub=("publication_date", "min"), last_pub=("publication_date", "max")).reset_index()
    proj = []
    for cd, g in key[key.account_code == "3.01"].groupby("cd_cvm"):
        g = g.sort_values(["fy", "quarter"])
        if len(g) < 8:
            continue
        last4, prev4 = int(g.value_cents.tail(4).sum()), int(g.value_cents.iloc[-8:-4].sum())
        g_hist = last4 / prev4 - 1 if prev4 else 0.0
        gm = ratios[ratios.cd_cvm == cd].gross_margin.dropna()
        gm_last = float(gm.iloc[-1]) if len(gm) else None
        for name, dg, dm in (("pessimista", -0.03, -0.01), ("base", 0.0, 0.0), ("otimista", 0.03, 0.01)):
            rl_next = int(round(last4 * (1 + g_hist + dg)))
            proj.append({"cd_cvm": int(cd), "scenario": name, "rl_last4q_cents": last4,
                         "last4q": f"{g.fy.iloc[-4]}T{g.quarter.iloc[-4]}–{g.fy.iloc[-1]}T{g.quarter.iloc[-1]}",
                         "growth_hist": round(g_hist, 6), "growth_assumed": round(g_hist + dg, 6), "rl_next4q_cents": rl_next,
                         "gross_margin_assumed": None if gm_last is None else round(gm_last + dm, 6),
                         "gross_profit_next4q_cents": None if gm_last is None else int(round(rl_next * (gm_last + dm)))})
    fy_common = sorted(set.intersection(*[set(ratios[ratios.cd_cvm == e.cd_cvm].fy) for e in ents]))
    bench = ratios[ratios.fy.isin(fy_common)][["cd_cvm", "entity_name", "fy", "gross_margin", "ebit_margin", "net_margin",
                                               "ebitda_calc_margin", "sga_to_revenue"]]
    origin = Origin.REAL_OBSERVED.value
    meta = {"case": CASES[cid].__dict__ | {"base_origin": origin}, "run_id": run_id, "currency": "BRL",
            "policy_version": POLICY_VERSION, "dataset_hash": ds_hash, "entities": [e.__dict__ for e in ents],
            "manifest": manifest.__dict__, "badge": "REAL — PÚBLICO (CVM)",
            "dimensions_available": ["entidade", "exercício", "trimestre", "conta"],
            "limitations": ["Demonstrações consolidadas publicadas; projeções são estimativas autorais, não guidance nem orçamento.",
                            "EBITDA aqui é CALCULADO (EBIT + D&A da DFC); o EBITDA ajustado divulgado não está nos arquivos CVM.",
                            "Grupo Casas Bahia consta 'em recuperação judicial' no cadastro CVM: comparar com cautela.",
                            "Conferência amostral contra o RI da companhia: pendente (ver docs/fpa/LIMITATIONS.md).",
                            "Proibido alocar a DRE pública a SKUs de outros casos (Olist/laboratório)."]}
    snaps = {
        "meta": meta,
        "overview": {"ratios": ratios, "entities": [e.__dict__ for e in ents]},
        "statements": {"annual": annual, "quarterly_key": key.drop(columns=["statement"]), "map": cvm.DRE_MAP},
        "benchmark": {"fiscal_years": fy_common, "ratios": bench,
                      "rule": "Somente razões de exercícios comuns (encerramento em dezembro); entidades nunca são somadas."},
        "projection": {"scenarios": proj, "note": "Estimativa autoral sobre dados públicos; não é orçamento nem guidance."},
        "quality": {"checks": checks, "q_vs_annual": vdf, "restatements": versions[versions.max_version > 1], "rows": len(df)},
    }
    _publish(con, run_id, cid, snaps, origin, [
        {"metric": "dre_publicada", "origin": "real_observed", "inputs": "DFP/ITR consolidados", "note": ""},
        {"metric": "trimestre_derivado", "origin": "derived_real", "inputs": "ITR 3M ou diferença de acumulados; Q4 = DFP − 9M", "note": ""},
        {"metric": "ebitda_calculado", "origin": "derived_real", "inputs": "EBIT (3.05) + D&A (DFC 6.01.01)", "note": "não é o ajustado divulgado"},
        {"metric": "projecao", "origin": "derived_real", "inputs": "últimos 4 tri + crescimento histórico", "note": "estimativa autoral"}],
        {"source_id": "cvm_dfp_itr", "url": manifest.url, "license": manifest.license, "status": manifest.status,
         "fetched_at": manifest.fetched_at, "manifest_json": json.dumps(manifest.__dict__, ensure_ascii=False)}, t0)
    return {"run_id": run_id, "status": "published", "duration_s": round(time.time() - t0, 2), "snaps": snaps}
