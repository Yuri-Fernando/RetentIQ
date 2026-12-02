"""
Viabilidade de campanhas e business cases (spec Anexo A §5.6).

- ROI incremental = (contribuição incremental antes do investimento − investimento) / investimento,
  só quando investimento > 0 (senão None).
- ROAS = receita atribuída / mídia — métrica de receita, NÃO de lucro.
- Break-even (unidades) = custo fixo incremental / contribuição unitária incremental;
  contribuição unitária ≤ 0 → inviável (None + flag), nunca um número negativo.
- VPL = Σ FCF_t / (1 + r)^t, t = 0..n (t0 = investimento inicial negativo).
- TIR por bisseção (só quando há troca de sinal); payback simples e descontado.
Nada aqui alega causalidade: o simulador projeta premissas; efeito causal só com
experimento randomizado (ver `experimental_evidence`).
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from decimal import Decimal, getcontext
from typing import Dict, List, Optional, Sequence

getcontext().prec = 40


def npv(rate: float, cashflows: Sequence[float]) -> float:
    r = Decimal(str(rate))
    return float(sum(Decimal(str(cf)) / (1 + r) ** t for t, cf in enumerate(cashflows)))


def irr(cashflows: Sequence[float], lo: float = -0.99, hi: float = 10.0, tol: float = 1e-10) -> Optional[float]:
    if not (any(c < 0 for c in cashflows) and any(c > 0 for c in cashflows)):
        return None
    f_lo, f_hi = npv(lo, cashflows), npv(hi, cashflows)
    if f_lo * f_hi > 0:
        return None
    for _ in range(300):
        mid = (lo + hi) / 2
        f_mid = npv(mid, cashflows)
        if abs(f_mid) < tol:
            return mid
        if f_lo * f_mid < 0:
            hi, f_hi = mid, f_mid
        else:
            lo, f_lo = mid, f_mid
    return (lo + hi) / 2


def payback(cashflows: Sequence[float], rate: Optional[float] = None) -> Optional[float]:
    """Períodos até recuperar o investimento (interpolado); descontado se `rate` informado."""
    cum = 0.0
    for t, cf in enumerate(cashflows):
        v = cf / (1 + rate) ** t if rate is not None else cf
        prev = cum
        cum += v
        if t > 0 and prev < 0 <= cum:
            return t - 1 + (-prev / v if v else 0)
    return None


@dataclass
class CampaignInput:
    baseline_units: float          # unidades esperadas sem campanha (contrafactual assumido)
    uplift_pct: float              # volume incremental assumido (premissa, não medido)
    list_price: float              # R$/un
    discount_pct: float            # desconto da campanha
    unit_cost: float               # R$/un
    tax_rate: float = 0.0          # tributos sobre venda líquida de desconto
    variable_cost_pct: float = 0.0 # frete/taxas/comissões sobre receita
    return_rate: float = 0.0
    cannibalization_pct: float = 0.0  # fração do incremento que só desloca vendas de outros itens
    media_cost: float = 0.0
    fixed_incremental_cost: float = 0.0
    baseline_discount_pct: float = 0.0
    stock_limit_units: Optional[float] = None


def _unit_contrib(price, disc, tax, varc, ret, cost):
    net = price * (1 - disc) * (1 - ret) * (1 - tax)
    return net - price * (1 - disc) * varc - cost * (1 - ret)


def simulate_campaign(c: CampaignInput) -> Dict[str, object]:
    base_u = c.baseline_units
    camp_u = base_u * (1 + c.uplift_pct)
    if c.stock_limit_units is not None:
        camp_u = min(camp_u, c.stock_limit_units)
    inc_u = (camp_u - base_u) * (1 - c.cannibalization_pct)
    uc_base = _unit_contrib(c.list_price, c.baseline_discount_pct, c.tax_rate, c.variable_cost_pct, c.return_rate, c.unit_cost)
    uc_camp = _unit_contrib(c.list_price, c.discount_pct, c.tax_rate, c.variable_cost_pct, c.return_rate, c.unit_cost)
    contrib_base = base_u * uc_base
    contrib_camp = (base_u + inc_u) * uc_camp     # o desconto vale também para as vendas que já ocorreriam
    inc_contrib = contrib_camp - contrib_base
    invest = c.media_cost + c.fixed_incremental_cost
    revenue_camp = (base_u + inc_u) * c.list_price * (1 - c.discount_pct)
    revenue_base = base_u * c.list_price * (1 - c.baseline_discount_pct)
    roi = (inc_contrib - invest) / invest if invest > 0 else None
    roas = revenue_camp / c.media_cost if c.media_cost > 0 else None
    # break-even: unidades incrementais necessárias para pagar investimento + perda de margem no baseline
    margin_loss_on_base = base_u * (uc_base - uc_camp)
    be_units = None
    viable_be = uc_camp > 0
    if viable_be:
        be_units = (invest + margin_loss_on_base) / uc_camp
    return {
        "inputs": asdict(c),
        "incremental_units": inc_u,
        "unit_contribution_baseline": uc_base,
        "unit_contribution_campaign": uc_camp,
        "incremental_contribution_before_investment": inc_contrib,
        "investment": invest,
        "incremental_profit": inc_contrib - invest,
        "roi_incremental": roi,
        "roas": roas,
        "revenue_campaign": revenue_camp,
        "incremental_revenue": revenue_camp - revenue_base,
        "break_even_incremental_units": be_units,
        "break_even_viable": viable_be,
        "flags": ([] if viable_be else ["contribuição unitária ≤ 0 com o desconto: break-even inexistente"]) +
                 (["estoque limita o volume"] if c.stock_limit_units is not None and base_u * (1 + c.uplift_pct) > c.stock_limit_units else []),
        "causal_note": "Projeção sob premissas (uplift assumido). Não é efeito causal medido.",
    }


def sensitivity(c: CampaignInput, uplifts: Sequence[float], discounts: Sequence[float]) -> List[dict]:
    out = []
    for u in uplifts:
        for d in discounts:
            r = simulate_campaign(CampaignInput(**{**asdict(c), "uplift_pct": u, "discount_pct": d}))
            out.append({"uplift_pct": u, "discount_pct": d, "incremental_profit": r["incremental_profit"],
                        "roi_incremental": r["roi_incremental"]})
    return out


def business_case(investment: float, annual_cashflows: Sequence[float], rate: float) -> Dict[str, object]:
    cfs = [-abs(investment), *annual_cashflows]
    return {"cashflows": cfs, "rate": rate, "npv": npv(rate, cfs), "irr": irr(cfs),
            "payback": payback(cfs), "payback_discounted": payback(cfs, rate)}


def experimental_evidence(control_conv: int, control_n: int, treat_conv: int, treat_n: int) -> Dict[str, object]:
    """Integra `experimentation/` (A/B com randomização) quando há desenho identificável."""
    import sys
    from pathlib import Path

    root = Path(__file__).resolve().parents[2]
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    from dataclasses import asdict as _asdict

    from experimentation.ab_test import two_proportion_z_test

    out = _asdict(two_proportion_z_test(control_conv, control_n, treat_conv, treat_n))
    out["note"] = "Resultado de A/B SINTÉTICO (rotulado). Evidência causal só vale com randomização real."
    return out
