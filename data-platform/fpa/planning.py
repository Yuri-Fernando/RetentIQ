"""
Planejamento driver-based: budget anual, rolling forecast e what-if usam o MESMO
motor (`driver_leaves`) — uma única fonte de cálculo financeiro.

Grão de planejamento (declarado): mês × categoria × canal para vendas/CMV/variáveis;
mês × folha da DRE para OPEX fixo e D&A. Não há mistura de níveis.

Árvore de drivers por célula (mês, categoria, canal):
    receita bruta   = unidades × preço bruto médio
    descontos       = receita bruta × taxa de desconto
    devoluções      = (bruta − descontos) × taxa de devolução
    tributos        = (bruta − descontos − devoluções) × alíquota
    CMV             = unidades × custo por unidade vendida (já líquido de devoluções)
    frete           = (bruta − descontos) × taxa de frete
    meios pagamento = bruta × taxa
    comissões       = (bruta − descontos) × taxa
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from typing import Dict, List, Optional

import numpy as np
import pandas as pd

from .pnl import LAB_TEMPLATE, OPEX_TO_LEAF, add_financial_and_tax, statement

CELL = ["period", "category", "channel_key"]
DRIVER_COLS = ["units", "gross_price", "discount_rate", "return_rate", "tax_rate", "unit_cost",
               "freight_rate", "payfee_rate", "commission_rate"]


def _c(x) -> np.ndarray:
    """centavos HALF_UP (simétrico) a partir de valores em centavos (float)."""
    x = np.asarray(x, dtype=float)
    return (np.sign(x) * np.floor(np.abs(x) + 0.5)).astype(np.int64)


def driver_leaves(drivers: pd.DataFrame, fixed: pd.DataFrame) -> pd.DataFrame:
    """Folhas da DRE (period, category, channel_key, leaf, amount_cents) a partir dos drivers.

    `drivers`: CELL + DRIVER_COLS (preço/custo em centavos por unidade).
    `fixed`:   period, leaf, amount_cents (positivo = despesa) para DF.* e DA.01.
    """
    d = drivers
    gross = _c(d.units * d.gross_price)
    disc = _c(gross * d.discount_rate)
    ret = _c((gross - disc) * d.return_rate)
    tax = _c((gross - disc - ret) * d.tax_rate)
    cogs = _c(d.units * d.unit_cost)
    freight = _c((gross - disc) * d.freight_rate)
    payfee = _c(gross * d.payfee_rate)
    comm = _c((gross - disc) * d.commission_rate)
    parts = []
    for leaf, vals in [("RB.01", gross), ("DED.01", -disc), ("DED.02", -ret), ("DED.03", -tax),
                       ("CMV.01", -cogs), ("DV.01", -freight), ("DV.02", -payfee), ("DV.03", -comm)]:
        parts.append(d[CELL].assign(leaf=leaf, amount_cents=vals))
    f = fixed.assign(category=None, channel_key=None, amount_cents=-fixed.amount_cents.astype("int64"))
    parts.append(f[CELL + ["leaf", "amount_cents"]])
    return pd.concat(parts, ignore_index=True)


def drivers_from_actuals(sales: pd.DataFrame) -> pd.DataFrame:
    """Drivers observados (mês × categoria × canal) a partir do subledger de vendas."""
    g = sales.groupby(CELL)[["qty", "gross_cents", "discount_cents", "return_cents", "tax_cents", "cogs_cents",
                             "freight_cents", "payment_fee_cents", "commission_cents"]].sum().reset_index()
    q = g.qty.replace(0, np.nan)
    gd = (g.gross_cents - g.discount_cents).replace(0, np.nan)
    out = g[CELL].copy()
    out["units"] = g.qty.astype(float)
    out["gross_price"] = g.gross_cents / q
    out["discount_rate"] = g.discount_cents / g.gross_cents.replace(0, np.nan)
    out["return_rate"] = g.return_cents / gd
    out["tax_rate"] = g.tax_cents / (gd - g.return_cents).replace(0, np.nan)
    out["unit_cost"] = g.cogs_cents / q
    out["freight_rate"] = g.freight_cents / gd
    out["payfee_rate"] = g.payment_fee_cents / g.gross_cents.replace(0, np.nan)
    out["commission_rate"] = g.commission_cents / gd
    return out


@dataclass
class BudgetAssumptions:
    """Premissas do budget (todas sintéticas e rotuladas; ver fact_driver_assumption)."""
    fiscal_year: int = 2026
    data_cutoff: str = "2025-09"          # último mês fechado usado na preparação
    volume_growth: float = 0.05
    volume_growth_by_category: Dict[str, float] = field(default_factory=dict)
    price_increase: float = 0.04
    cost_inflation: float = 0.05
    opex_inflation: float = 0.055
    discount_rate_delta: float = 0.0      # p.p. somados à taxa de desconto histórica
    top_down_rl_growth: Optional[float] = 0.09
    reconcile: str = "report"             # report | scale_units
    author: str = "fpa.analista (fictício)"
    source: str = "premissa de laboratório (sintética)"

    def to_json(self) -> str:
        return json.dumps(asdict(self), ensure_ascii=False, sort_keys=True)


def seasonality_weights(values_by_month: pd.Series) -> pd.Series:
    """Pesos mensais (índice 1..12) que somam exatamente 1 (último mês absorve o resíduo float)."""
    s = values_by_month.groupby(values_by_month.index).sum().reindex(range(1, 13), fill_value=0).astype(float)
    tot = s.sum()
    w = s / tot if tot else pd.Series(1 / 12, index=range(1, 13))
    w.iloc[-1] = 1.0 - w.iloc[:-1].sum()
    return w


def build_budget(sales: pd.DataFrame, opex: pd.DataFrame, campaign_cost: pd.DataFrame,
                 da_schedule: pd.DataFrame, a: BudgetAssumptions) -> Dict[str, object]:
    """Budget bottom-up driver-based + alvo top-down e reconciliação."""
    hist = sales[sales.period <= a.data_cutoff]
    last12 = sorted(hist.period.unique())[-12:]
    obs = drivers_from_actuals(hist[hist.period.isin(last12)])
    obs["month"] = obs.period.str[5:7].astype(int)
    # taxas e preços médios ponderados dos últimos 12 meses por categoria × canal
    agg = hist[hist.period.isin(last12)].groupby(["category", "channel_key"])[
        ["qty", "gross_cents", "discount_cents", "return_cents", "tax_cents", "cogs_cents",
         "freight_cents", "payment_fee_cents", "commission_cents"]].sum()
    gd = agg.gross_cents - agg.discount_cents
    rates = pd.DataFrame({
        "gross_price": agg.gross_cents / agg.qty * (1 + a.price_increase),
        "discount_rate": agg.discount_cents / agg.gross_cents + a.discount_rate_delta,
        "return_rate": agg.return_cents / gd,
        "tax_rate": agg.tax_cents / (gd - agg.return_cents),
        "unit_cost": agg.cogs_cents / agg.qty * (1 + a.cost_inflation),
        "freight_rate": agg.freight_cents / gd,
        "payfee_rate": agg.payment_fee_cents / agg.gross_cents,
        "commission_rate": agg.commission_cents / gd,
    }).reset_index()
    # volume: mesmo mês do último ano disponível × (1 + crescimento)
    units_by_month = obs.groupby(["category", "channel_key", "month"])["units"].sum().reset_index()
    rows = []
    for m in range(1, 13):
        u = units_by_month[units_by_month.month == m]
        for _, r in u.iterrows():
            g = a.volume_growth_by_category.get(r.category, a.volume_growth)
            rows.append({"period": f"{a.fiscal_year}-{m:02d}", "category": r.category,
                         "channel_key": r.channel_key, "units": round(r.units * (1 + g))})
    drv = pd.DataFrame(rows).merge(rates, on=["category", "channel_key"], how="left")
    drv = drv.fillna({c: 0.0 for c in DRIVER_COLS})

    # fixos: últimos 12 meses por folha e mês-calendário × inflação
    o = opex[opex.period.isin(last12)].assign(leaf=lambda x: x.account_code.map(OPEX_TO_LEAF))
    o = o.groupby(["period", "leaf"])["amount_cents"].sum().reset_index()
    c = campaign_cost[campaign_cost.period.isin(last12)]
    c = pd.DataFrame({"period": c.period, "leaf": "DF.08", "amount_cents": c.media_cents + c.incremental_cost_cents})
    fx = pd.concat([o, c], ignore_index=True)
    fx["month"] = fx.period.str[5:7].astype(int)
    fixed = fx.groupby(["month", "leaf"])["amount_cents"].sum().reset_index()
    fixed["period"] = fixed.month.map(lambda m: f"{a.fiscal_year}-{m:02d}")
    fixed["amount_cents"] = _c(fixed.amount_cents * (1 + a.opex_inflation))
    da = da_schedule[da_schedule.period.str[:4] == str(a.fiscal_year)].groupby("period")["da_cents"].sum().reset_index()
    fixed = pd.concat([fixed[["period", "leaf", "amount_cents"]],
                       pd.DataFrame({"period": da.period, "leaf": "DA.01", "amount_cents": da.da_cents})], ignore_index=True)

    leaves = driver_leaves(drv, fixed)
    rl_bu = _rl(leaves)
    # top-down: RL dos últimos 12 meses × (1 + g), distribuída por sazonalidade histórica
    hist_leaves = driver_leaves(drivers_from_actuals(hist[hist.period.isin(last12)]).fillna(0.0),
                                pd.DataFrame(columns=["period", "leaf", "amount_cents"]))
    rl_hist_by_period = hist_leaves[hist_leaves.leaf.isin(["RB.01", "DED.01", "DED.02", "DED.03"])].groupby("period")["amount_cents"].sum()
    rl_last12 = int(rl_hist_by_period.sum())
    weights = seasonality_weights(pd.Series(rl_hist_by_period.values, index=[int(p[5:7]) for p in rl_hist_by_period.index]))
    recon = {"rl_bottom_up_cents": rl_bu, "rl_last12_cents": rl_last12, "top_down_growth": a.top_down_rl_growth,
             "weights": {int(k): round(float(v), 8) for k, v in weights.items()}, "method": a.reconcile}
    if a.top_down_rl_growth is not None:
        target = int(round(rl_last12 * (1 + a.top_down_rl_growth)))
        recon["rl_top_down_cents"] = target
        recon["gap_cents"] = rl_bu - target
        recon["monthly_targets_cents"] = {f"{a.fiscal_year}-{m:02d}": int(round(target * weights[m])) for m in range(1, 13)}
        if a.reconcile == "scale_units" and rl_bu:
            k = target / rl_bu
            drv["units"] = drv.units * k
            leaves = driver_leaves(drv, fixed)
            recon["scale_factor_units"] = round(k, 8)
            recon["rl_after_reconcile_cents"] = _rl(leaves)
    return {"drivers": drv, "fixed": fixed, "leaves": leaves, "reconciliation": recon, "assumptions": a}


def _rl(leaves: pd.DataFrame) -> int:
    return int(leaves[leaves.leaf.isin(["RB.01", "DED.01", "DED.02", "DED.03"])].amount_cents.sum())


def apply_overrides(drivers: pd.DataFrame, fixed: pd.DataFrame, ov: dict):
    """What-if: aplica overrides validados sobre uma versão (não altera a original)."""
    d, f = drivers.copy(), fixed.copy()
    for cat, g in (ov.get("volume_growth_by_category") or {}).items():
        d.loc[d.category == cat, "units"] = d.loc[d.category == cat, "units"] * (1 + float(g))
    if ov.get("volume_change") is not None:
        d["units"] = d.units * (1 + float(ov["volume_change"]))
    if ov.get("price_change") is not None:
        d["gross_price"] = d.gross_price * (1 + float(ov["price_change"]))
    if ov.get("cost_change") is not None:
        d["unit_cost"] = d.unit_cost * (1 + float(ov["cost_change"]))
    if ov.get("discount_rate_delta") is not None:
        d["discount_rate"] = (d.discount_rate + float(ov["discount_rate_delta"])).clip(0, 0.95)
    if ov.get("opex_change") is not None:
        mask = f.leaf.str.startswith("DF.")
        f.loc[mask, "amount_cents"] = _c(f.loc[mask, "amount_cents"] * (1 + float(ov["opex_change"])))
    return d, f


def annual_statement(leaves: pd.DataFrame, net_debt_cents: int = 0) -> List[dict]:
    per = leaves.groupby(["period", "leaf"])["amount_cents"].sum().reset_index()
    per = add_financial_and_tax(per, net_debt_cents)
    vals = per.groupby("leaf")["amount_cents"].sum().astype("int64").to_dict()
    return statement({k: int(v) for k, v in vals.items()}, LAB_TEMPLATE)


def rolling_forecast_drivers(sales: pd.DataFrame, opex: pd.DataFrame, campaign_cost: pd.DataFrame,
                             da_schedule: pd.DataFrame, unit_fc: pd.DataFrame, cutoff: str,
                             price_increase: float = 0.045, cost_inflation: float = 0.05,
                             opex_inflation: float = 0.055) -> Dict[str, pd.DataFrame]:
    """Drivers do rolling forecast: unidades do modelo campeão; preço/taxas = últimos 3 meses
    fechados (reajuste em janeiro); fixos = mesmo mês do último ano × inflação."""
    hist = sales[sales.period <= cutoff]
    last3 = sorted(hist.period.unique())[-3:]
    agg = drivers_from_actuals(hist[hist.period.isin(last3)].assign(period="X"))
    agg = agg.drop(columns=["period", "units"])
    d = unit_fc.rename(columns={"pred": "units"})[["period", "category", "channel_key", "units"]].copy()
    d["units"] = d.units.round()
    d = d.merge(agg, on=["category", "channel_key"], how="left").fillna({c: 0.0 for c in DRIVER_COLS})
    cut_year = int(cutoff[:4])
    yrs = d.period.str[:4].astype(int) - cut_year
    d["gross_price"] = d.gross_price * (1 + price_increase) ** yrs
    d["unit_cost"] = d.unit_cost * (1 + cost_inflation) ** yrs
    o = opex.assign(leaf=opex.account_code.map(OPEX_TO_LEAF)).groupby(["period", "leaf"])["amount_cents"].sum()
    c = campaign_cost.assign(t=campaign_cost.media_cents + campaign_cost.incremental_cost_cents).groupby("period")["t"].sum()
    rows = []
    for p in sorted(d.period.unique()):
        per = pd.Period(p, freq="M")
        src = per - 12
        while str(src) > cutoff:
            src -= 12
        k = (per.year - src.year)
        for leaf in sorted(set(OPEX_TO_LEAF.values()) - {"DF.08"}):
            v = o.get((str(src), leaf))
            if v is not None:
                rows.append({"period": p, "leaf": leaf, "amount_cents": int(round(v * (1 + opex_inflation) ** k))})
        if str(src) in c.index:
            rows.append({"period": p, "leaf": "DF.08", "amount_cents": int(round(c[str(src)] * (1 + opex_inflation) ** k))})
    fixed = pd.DataFrame(rows)
    da = da_schedule[da_schedule.period.isin(d.period.unique())].groupby("period")["da_cents"].sum().reset_index()
    fixed = pd.concat([fixed, pd.DataFrame({"period": da.period, "leaf": "DA.01", "amount_cents": da.da_cents})], ignore_index=True)
    return {"drivers": d, "fixed": fixed}
