"""
Caso A — UCI Online Retail II (real, GBP, Reino Unido, 2009-12 a 2011-12).

Lê o warehouse legado `warehouse/retentiq.db` em modo somente leitura (a política
de limpeza do ETL legado NÃO é alterada). Linhas são linhas de nota, não pedidos.
Receita de transações líquida de estornos ≠ receita contábil (sem tributos/descontos).
Custos, tributos, lojas, canais, campanhas e budget não existem: N/A.
"""
from __future__ import annotations

import sqlite3
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from typing import Dict

import pandas as pd

# Baseline documentada no README v2.2.0 (para conciliação).
BASELINE = {"sales_rows": 793609, "cancel_rows": 18688,
            "gross_gbp": Decimal("17685460.64"), "net_gbp": Decimal("16593393.01")}


def _cents(v) -> int:
    return int((Decimal(repr(float(v))) * 100).quantize(Decimal("1"), ROUND_HALF_UP))


def load(db_path: Path) -> Dict[str, pd.DataFrame]:
    if not db_path.exists():
        raise FileNotFoundError(f"warehouse UCI ausente: {db_path} (rode o ETL legado primeiro)")
    con = sqlite3.connect(f"file:{db_path.as_posix()}?mode=ro", uri=True)
    try:
        sales = pd.read_sql_query(
            "SELECT s.invoice, s.stock_code, s.customer_id, c.country, s.invoice_date, s.quantity, s.revenue "
            "FROM fact_sales s JOIN dim_country c USING (country_id)", con)
        canc = pd.read_sql_query(
            "SELECT f.invoice, f.stock_code, f.customer_id, COALESCE(c.country, 'Unknown') AS country, f.invoice_date, "
            "f.quantity, f.revenue FROM fact_sales_cancelled f LEFT JOIN dim_country c USING (country_id)", con)
        has_audit = con.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='etl_load_audit'").fetchone()
        # warehouses gerados antes da v2.2.0 não têm a trilha de carga: segue sem ela (registrado no snapshot)
        audit = (pd.read_sql_query("SELECT * FROM etl_load_audit ORDER BY load_id DESC LIMIT 1", con) if has_audit
                 else pd.DataFrame())
    finally:
        con.close()
    for df in (sales, canc):
        df["period"] = df.invoice_date.str[:7]
        df["value_cents"] = [_cents(v) for v in df.revenue]
    canc["value_cents"] = canc.value_cents.abs()
    canc["quantity"] = canc.quantity.abs()
    return {"sales": sales, "cancelled": canc, "audit": audit}


def reconcile(t: Dict[str, pd.DataFrame]) -> Dict[str, object]:
    gross = int(t["sales"].value_cents.sum())
    canc = int(t["cancelled"].value_cents.sum())
    exp_g = int(BASELINE["gross_gbp"] * 100)
    exp_n = int(BASELINE["net_gbp"] * 100)
    return {
        "sales_rows": len(t["sales"]), "cancel_rows": len(t["cancelled"]),
        "gross_cents": gross, "cancel_cents": canc, "net_cents": gross - canc,
        "baseline_gross_cents": exp_g, "baseline_net_cents": exp_n,
        "diff_gross_cents": gross - exp_g, "diff_net_cents": (gross - canc) - exp_n,
        "rows_match": len(t["sales"]) == BASELINE["sales_rows"] and len(t["cancelled"]) == BASELINE["cancel_rows"],
        "note": "Diferença de centavos (se houver) vem de arredondar cada linha REAL do legado para centavos.",
    }


def monthly(t: Dict[str, pd.DataFrame]) -> pd.DataFrame:
    s = t["sales"].groupby("period").agg(lines=("invoice", "size"), invoices=("invoice", "nunique"),
                                         customers=("customer_id", "nunique"), qty=("quantity", "sum"),
                                         gross_cents=("value_cents", "sum")).reset_index()
    c = t["cancelled"].groupby("period").agg(cancel_lines=("invoice", "size"), cancel_cents=("value_cents", "sum")).reset_index()
    m = s.merge(c, on="period", how="left").fillna({"cancel_lines": 0, "cancel_cents": 0})
    m["cancel_cents"] = m.cancel_cents.astype("int64")
    m["net_cents"] = m.gross_cents - m.cancel_cents
    first, last = t["sales"].invoice_date.min(), t["sales"].invoice_date.max()
    m["incomplete_month"] = (m.period == first[:7]) & (first[8:10] != "01") | (m.period == last[:7])
    return m


def leaves(t: Dict[str, pd.DataFrame]) -> pd.DataFrame:
    s = t["sales"].groupby("period")["value_cents"].sum()
    c = t["cancelled"].groupby("period")["value_cents"].sum()
    rows = [{"period": p, "leaf": "RB.01", "amount_cents": int(v)} for p, v in s.items()]
    rows += [{"period": p, "leaf": "DED.02", "amount_cents": -int(v)} for p, v in c.items()]
    return pd.DataFrame(rows)
