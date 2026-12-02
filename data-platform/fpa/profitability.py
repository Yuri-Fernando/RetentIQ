"""
Rentabilidade comercial por dimensão (SKU, categoria, loja, canal) — caso laboratório.

Contribuição = receita líquida − CMV − despesas variáveis (atribuíveis por linha).
Custos fixos de loja (ocupação, pessoal) são atribuíveis diretamente à loja; overhead
central NÃO é rateado na visão padrão. A visão "após rateio" é separada, com driver
explícito (participação na receita líquida) e reconciliação: a soma alocada = total.
Percentuais sobre somas; denominador zero → None. ABC por contribuição acumulada.
"""
from __future__ import annotations

from typing import List, Optional

import numpy as np
import pandas as pd

MEASURES = ["qty", "returned_qty", "gross_cents", "discount_cents", "return_cents", "tax_cents", "net_cents",
            "cogs_cents", "freight_cents", "payment_fee_cents", "commission_cents"]


def by_dimension(sales: pd.DataFrame, dim: str) -> pd.DataFrame:
    g = sales.groupby(dim)[MEASURES].sum().reset_index()
    g["gross_profit_cents"] = g.net_cents - g.cogs_cents
    g["variable_cents"] = g.freight_cents + g.payment_fee_cents + g.commission_cents
    g["contribution_cents"] = g.gross_profit_cents - g.variable_cents
    net = g.net_cents.replace(0, np.nan)
    g["gross_margin_pct"] = (g.gross_profit_cents / net).round(6)
    g["contribution_pct"] = (g.contribution_cents / net).round(6)
    g["return_rate_qty"] = (g.returned_qty / g.qty.replace(0, np.nan)).round(6)
    g["discount_pct_gross"] = (g.discount_cents / g.gross_cents.replace(0, np.nan)).round(6)
    g = g.sort_values("contribution_cents", ascending=False).reset_index(drop=True)
    pos = g.contribution_cents.clip(lower=0)
    share = pos.cumsum() / pos.sum() if pos.sum() else pd.Series(np.nan, index=g.index)
    g["abc_class"] = np.where(share <= 0.80, "A", np.where(share <= 0.95, "B", "C"))
    g.loc[g.contribution_cents <= 0, "abc_class"] = "deficitário"
    return g.replace({np.nan: None})


def allocate(total_cents: int, weights: pd.Series) -> pd.Series:
    """Rateio por maior resto: soma alocada == total exatamente."""
    w = weights.clip(lower=0).astype(float)
    if w.sum() == 0 or total_cents == 0:
        return pd.Series(0, index=weights.index, dtype="int64")
    raw = w / w.sum() * total_cents
    base = np.floor(raw).astype("int64")
    rest = int(total_cents - base.sum())
    order = (raw - base).sort_values(ascending=False).index[:rest]
    base.loc[order] += 1
    return base


def store_profitability(sales: pd.DataFrame, opex: pd.DataFrame, allocate_overhead: bool) -> pd.DataFrame:
    st = by_dimension(sales, "store_key").set_index("store_key")
    direct = opex[opex.store_key.notna()].groupby("store_key")["amount_cents"].sum()
    st["store_direct_fixed_cents"] = direct.reindex(st.index).fillna(0).astype("int64")
    st["store_result_before_alloc_cents"] = st.contribution_cents - st.store_direct_fixed_cents
    if allocate_overhead:
        overhead = int(opex[opex.store_key.isna()].amount_cents.sum())
        st["overhead_alloc_cents"] = allocate(overhead, st.net_cents)
        st["store_result_after_alloc_cents"] = st.store_result_before_alloc_cents - st.overhead_alloc_cents
        st.attrs["overhead_total_cents"] = overhead
    return st.reset_index()


def pareto(df: pd.DataFrame, value: str, top: Optional[int] = None) -> List[dict]:
    d = df.sort_values(value, ascending=False)
    tot = d[value].clip(lower=0).sum()
    d = d.assign(cum_share=(d[value].clip(lower=0).cumsum() / tot).round(6) if tot else None)
    return d.head(top).to_dict("records") if top else d.to_dict("records")
