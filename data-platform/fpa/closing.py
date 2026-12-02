"""
Fechamento gerencial: checagens de reconciliação por período (spec Anexo A §5.7).

Laboratório: GL sintético balanceado × subledgers (vendas, CMV, OPEX, estoque).
Olist: só o que o dado suporta — pedidos × itens × pagamentos (sem ledger inventado).
UCI: totais do warehouse FP&A × baseline documentada do legado.

Severidades: critical (bloqueia publicação/fechamento), warning, info. Ajustes de
fechamento são aplicados por cima do GL (nunca editam o GL original), com autor e
motivo, e a checagem é refeita — trilha auditável no snapshot.
"""
from __future__ import annotations

from typing import Dict, List, Optional

import pandas as pd

from .pnl import OPEX_TO_LEAF

CLOSE_STATES = ["open", "validating", "reconciled", "closed"]


def _chk(cid, name, severity, observed, expected, tol=0, detail=""):
    ok = observed is not None and expected is not None and abs(observed - expected) <= tol
    return {"check_id": cid, "name": name, "severity": severity, "status": "pass" if ok else "fail",
            "observed": observed, "expected": expected, "difference": None if not ok and None in (observed, expected)
            else (observed - expected), "tolerance": tol, "detail": detail}


def lab_close_checks(sales: pd.DataFrame, opex: pd.DataFrame, campaign_cost: pd.DataFrame,
                     inventory: pd.DataFrame, gl: pd.DataFrame, period: str,
                     adjustments: Optional[List[dict]] = None, shrink_materiality_cents: int = 5_000_00) -> Dict[str, object]:
    s = sales[sales.period == period]
    g = gl[gl.period == period].copy()
    adj = pd.DataFrame(adjustments or [], columns=["account_code", "debit_cents", "credit_cents", "reason", "author"])
    if not adj.empty:
        adj = adj.assign(entry_id="ADJ", period=period, line_no=range(1, len(adj) + 1), entry_type="ajuste")
        g = pd.concat([g, adj[g.columns.intersection(adj.columns)]], ignore_index=True).fillna({"debit_cents": 0, "credit_cents": 0})
    checks = []
    bal = g.groupby("entry_id")[["debit_cents", "credit_cents"]].sum()
    unb = bal[bal.debit_cents != bal.credit_cents]
    checks.append(_chk("C01", "GL em partidas dobradas (débito = crédito por lançamento)", "critical",
                       int(len(unb)), 0, detail=",".join(unb.index[:5])))

    def gl_net(acct, side):
        x = g[g.account_code == acct]
        return int(x.debit_cents.sum() - x.credit_cents.sum()) if side == "D" else int(x.credit_cents.sum() - x.debit_cents.sum())

    checks.append(_chk("C02", "Receita bruta: subledger de vendas × GL (3.1.01)", "critical",
                       gl_net("3.1.01", "C"), int(s.gross_cents.sum())))
    checks.append(_chk("C03", "Deduções (desconto+devolução+tributo): subledger × GL", "critical",
                       gl_net("3.1.02", "D") + gl_net("3.1.03", "D") + gl_net("3.1.04", "D"),
                       int(s.discount_cents.sum() + s.return_cents.sum() + s.tax_cents.sum())))
    checks.append(_chk("C04", "CMV: subledger × GL (3.2.01)", "critical", gl_net("3.2.01", "D"), int(s.cogs_cents.sum())))
    o = opex[opex.period == period]
    cc = campaign_cost[campaign_cost.period == period]
    exp_opex = int(o.amount_cents.sum() + cc.media_cents.sum() + cc.incremental_cost_cents.sum())
    obs_opex = sum(gl_net(a, "D") for a in OPEX_TO_LEAF)
    checks.append(_chk("C05", "OPEX: subledger por centro de custo × GL (5.x)", "critical", obs_opex, exp_opex))
    ident = int((s.gross_cents - s.discount_cents - s.return_cents - s.tax_cents - s.net_cents).abs().sum())
    checks.append(_chk("C06", "Identidade por linha: líquida = bruta − deduções", "critical", ident, 0))
    inv = inventory[inventory.period == period]
    roll = int((inv.opening_qty + inv.purchases_qty - inv.sold_net_qty - inv.shrinkage_qty - inv.closing_qty).abs().sum())
    checks.append(_chk("C07", "Estoque: inicial + entradas − saídas − quebras = final", "critical", roll, 0))
    checks.append(_chk("C08", "Estoque sem saldo negativo", "critical", int((inv.closing_qty < 0).sum()), 0))
    sold_units = int((s.qty - s.returned_qty).sum())
    checks.append(_chk("C09", "Unidades vendidas líquidas: vendas × movimentação de estoque", "critical",
                       int(inv.sold_net_qty.sum()), sold_units))
    shrink_cost = int((inv.shrinkage_qty * inv.unit_cost_cents).sum())
    c10 = _chk("C10", "Quebra de estoque abaixo da materialidade", "warning", shrink_cost, 0, tol=shrink_materiality_cents,
               detail=f"materialidade R$ {shrink_materiality_cents / 100:,.2f}")
    checks.append(c10)
    critical_fail = [c for c in checks if c["severity"] == "critical" and c["status"] == "fail"]
    return {"period": period, "checks": checks, "adjustments": adj.drop(columns=["entry_id"], errors="ignore").to_dict("records"),
            "can_close": not critical_fail, "proposed_status": "reconciled" if not critical_fail else "blocked",
            "critical_failures": [c["check_id"] for c in critical_fail]}


def olist_reconciliation(items: pd.DataFrame, payments: pd.DataFrame, orders: pd.DataFrame) -> Dict[str, object]:
    """Pedidos × itens × pagamentos, cada fato no seu grão (payments agregado por pedido antes do cruzamento)."""
    checks = []
    dup_items = int(items.duplicated(["order_id", "order_item_id"]).sum())
    checks.append(_chk("O01", "Chave do item única (order_id + order_item_id)", "critical", dup_items, 0))
    orphans = int((~items.order_id.isin(orders.order_id)).sum())
    checks.append(_chk("O02", "Itens sem pedido (chave órfã)", "critical", orphans, 0))
    pay_orphans = int((~payments.order_id.isin(orders.order_id)).sum())
    checks.append(_chk("O03", "Pagamentos sem pedido (chave órfã)", "critical", pay_orphans, 0))
    per_order_items = items.groupby("order_id")[["price_cents", "freight_cents"]].sum()
    per_order_pay = payments.groupby("order_id")["payment_cents"].sum()
    j = per_order_items.join(per_order_pay, how="outer")
    both = j.dropna()
    diff = both.payment_cents - (both.price_cents + both.freight_cents)
    exact_share = float((diff.abs() <= 1).mean()) if len(both) else None
    checks.append({"check_id": "O04", "name": "Pagamento × (itens + frete) por pedido — diferença ≤ R$ 0,01",
                   "severity": "info", "status": "pass" if exact_share is not None else "fail",
                   "observed": round(exact_share, 6) if exact_share is not None else None, "expected": None,
                   "difference": int(diff.sum()) if len(both) else None, "tolerance": 1,
                   "detail": "diferenças esperadas (juros de parcelamento, vouchers); não forçar igualdade"})
    no_pay = int(j.payment_cents.isna().sum())
    no_items = int(j.price_cents.isna().sum())
    checks.append(_chk("O05", "Pedidos com itens e sem pagamento", "warning", no_pay, 0))
    checks.append({"check_id": "O06", "name": "Pedidos com pagamento e sem itens (ex.: indisponíveis/cancelados)",
                   "severity": "info", "status": "pass", "observed": no_items, "expected": None, "difference": None,
                   "tolerance": 0, "detail": "não implica estorno comprovado"})
    total = {
        "items_price_cents": int(items.price_cents.sum()), "items_freight_cents": int(items.freight_cents.sum()),
        "payments_cents": int(payments.payment_cents.sum()),
        "orders": int(orders.order_id.nunique()), "items": int(len(items)), "payment_lines": int(len(payments)),
    }
    critical_fail = [c for c in checks if c["severity"] == "critical" and c["status"] == "fail"]
    return {"checks": checks, "totals": total, "can_publish": not critical_fail}
