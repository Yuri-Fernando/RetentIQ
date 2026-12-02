"""Dinheiro, proveniência, DRE, viabilidade — regras financeiras com gabaritos manuais."""
import random
from decimal import Decimal

import pandas as pd
import pytest

from fpa.money import fmt_brl, pct_change, safe_ratio, sum_cents, to_cents
from fpa.pnl import LAB_TEMPLATE, OLIST_TEMPLATE, UCI_TEMPLATE, statement
from fpa.profitability import allocate
from fpa.provenance import Origin, assert_same_case, combine
from fpa.viability import CampaignInput, business_case, irr, npv, payback, simulate_campaign


# ---------------- dinheiro ----------------

def test_to_cents_half_up_and_no_float_noise():
    assert to_cents("10.005") == 1001
    assert to_cents(0.1 + 0.2) == 30
    assert to_cents(-1.005) == -101  # HALF_UP simétrico (afasta do zero)
    assert to_cents(None) is None


def test_zero_denominator_is_none_not_zero():
    assert safe_ratio(10, 0) is None
    assert safe_ratio(None, 5) is None
    assert pct_change(110, 0) is None
    assert pct_change(110, -100) == Decimal("2.1")  # Δ/|base|


def test_sum_cents_missing_is_not_zero():
    assert sum_cents([None, None]) is None
    assert sum_cents([None, 5, 7]) == 12


def test_fmt_brl():
    assert fmt_brl(123456789) == "R$ 1.234.567,89"
    assert fmt_brl(None) == "N/A"


@pytest.mark.parametrize("seed", range(20))
def test_property_allocation_preserves_total(seed):
    rng = random.Random(seed)
    w = pd.Series([rng.randint(0, 1000) for _ in range(rng.randint(1, 30))])
    total = rng.randint(0, 10**9)
    a = allocate(total, w)
    assert int(a.sum()) == (total if w.sum() > 0 else 0)
    assert (a >= 0).all()


# ---------------- proveniência ----------------

def test_origin_combination_rules():
    assert combine([Origin.REAL_OBSERVED, Origin.REAL_OBSERVED]) == Origin.DERIVED_REAL
    assert combine([Origin.SYNTHETIC]) == Origin.SYNTHETIC
    assert combine([Origin.REAL_OBSERVED, Origin.SYNTHETIC]) == Origin.DERIVED_MIXED
    assert combine([Origin.REAL_OBSERVED, Origin.UNAVAILABLE]) == Origin.UNAVAILABLE
    assert combine([]) == Origin.UNAVAILABLE


def test_case_segregation_guard():
    assert assert_same_case("olist_brl", "olist_brl") == "olist_brl"
    with pytest.raises(ValueError):
        assert_same_case("olist_brl", "lab_omni_brl")
    with pytest.raises(ValueError):
        assert_same_case("caso_inexistente")


# ---------------- DRE ----------------

def _lab_leaves():
    # exemplo didático do Anexo A §1 (realizado): RL 1.100.000; CMV 720.000; despesas 280.000
    return {"RB.01": 130000000, "DED.01": -10000000, "DED.02": -5000000, "DED.03": -5000000,
            "CMV.01": -72000000, "DV.01": -8000000, "DF.05": -20000000, "DA.01": -1000000}


def test_lab_statement_subtotals_and_weighted_pct():
    rows = {r["code"]: r for r in statement(_lab_leaves(), LAB_TEMPLATE)}
    assert rows["RL"]["value_cents"] == 110000000
    assert rows["LB"]["value_cents"] == 38000000
    assert rows["LB"]["pct_of_base"] == pytest.approx(0.345455, abs=1e-6)  # 34,55% (exemplo do Anexo A)
    assert rows["MC"]["value_cents"] == 30000000
    assert rows["EBITDA"]["value_cents"] == 10000000
    assert rows["EBIT"]["value_cents"] == 9000000
    # RF e IR ausentes no input → grupos None → LAIR/LL None (não viram zero)
    assert rows["RF"]["value_cents"] is None and rows["LL"]["value_cents"] is None


def test_statement_pct_with_zero_revenue_is_none():
    rows = {r["code"]: r for r in statement({"RB.01": 0, "CMV.01": -100}, LAB_TEMPLATE)}
    assert rows["CMV"]["pct_of_base"] is None


def test_uci_template_marks_unavailable_lines():
    rows = {r["code"]: r for r in statement({"RB.01": 1000, "DED.02": -100}, UCI_TEMPLATE)}
    assert rows["RLE"]["value_cents"] == 900
    assert rows["CMV"]["value_cents"] is None and "custo" in rows["CMV"]["na_reason"]
    assert rows["EBITDA"]["value_cents"] is None


def test_olist_template_never_produces_net_revenue_or_cmv():
    rows = {r["code"]: r for r in statement({"GMV.01": 1000, "FRT.01": 150, "RL": 999}, OLIST_TEMPLATE)}
    assert rows["GMVF"]["value_cents"] == 1150
    assert rows["RL"]["value_cents"] is None and rows["CMV"]["value_cents"] is None


# ---------------- viabilidade ----------------

def test_npv_irr_payback_known_values():
    cfs = [-1000, 300, 400, 500]
    assert npv(0.10, cfs) == pytest.approx(-21.036814, abs=1e-6)
    r = irr(cfs)
    assert npv(r, cfs) == pytest.approx(0, abs=1e-6)
    assert r == pytest.approx(0.0889633947, abs=1e-8)
    assert payback(cfs) == pytest.approx(2 + 300 / 500)
    assert irr([100, 200]) is None  # sem troca de sinal


def test_business_case_wraps_cashflows():
    bc = business_case(1000, [600, 600], 0.0)
    assert bc["npv"] == pytest.approx(200)
    assert bc["payback"] == pytest.approx(1 + 400 / 600)


def test_campaign_roi_roas_and_break_even():
    c = CampaignInput(baseline_units=1000, uplift_pct=0.3, list_price=100, discount_pct=0.10, unit_cost=50,
                      media_cost=5000, baseline_discount_pct=0.0)
    r = simulate_campaign(c)
    # contribuição unitária: baseline 100−50 = 50; campanha 90−50 = 40
    assert r["unit_contribution_baseline"] == pytest.approx(50)
    assert r["unit_contribution_campaign"] == pytest.approx(40)
    assert r["incremental_contribution_before_investment"] == pytest.approx(1300 * 40 - 1000 * 50)
    assert r["roi_incremental"] == pytest.approx((2000 - 5000) / 5000)
    assert r["roas"] == pytest.approx(1300 * 90 / 5000)  # receita/mídia, não lucro
    assert r["break_even_incremental_units"] == pytest.approx((5000 + 1000 * 10) / 40)


def test_campaign_without_investment_has_no_roi_and_negative_margin_has_no_break_even():
    r = simulate_campaign(CampaignInput(baseline_units=10, uplift_pct=0.1, list_price=10, discount_pct=0.6, unit_cost=8))
    assert r["roi_incremental"] is None and r["roas"] is None
    assert r["break_even_viable"] is False and r["break_even_incremental_units"] is None
    assert r["flags"]
