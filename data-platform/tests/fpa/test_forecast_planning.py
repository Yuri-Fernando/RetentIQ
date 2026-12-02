"""Forecast sem vazamento, métricas e motor de drivers/budget."""
import numpy as np
import pandas as pd
import pytest

from fpa import forecast as fc
from fpa import planning
from fpa.pnl import LAB_TEMPLATE, statement


def _series(vals, start="2022-01"):
    return pd.Series(vals, index=[str(p) for p in pd.period_range(start, periods=len(vals), freq="M")], dtype=float)


def test_wape_bias_mae_formulas_and_zero_denominator():
    assert fc.wape([10, 20], [12, 18]) == pytest.approx(4 / 30)
    assert fc.bias([10, 20], [12, 18]) == pytest.approx(0.0)
    assert fc.bias([10, 10], [15, 15]) == pytest.approx(0.5)
    assert fc.mae([10, 20], [12, 18]) == pytest.approx(2.0)
    assert fc.wape([0, 0], [1, 1]) is None and fc.bias([0], [1]) is None


def test_backtest_has_no_leakage():
    rng = np.random.default_rng(1)
    vals = 100 + 10 * np.sin(np.arange(40) * 2 * np.pi / 12) + rng.normal(0, 2, 40)
    y1 = _series(vals)
    vals2 = vals.copy()
    vals2[30:] *= 50  # muda radicalmente o futuro
    y2 = _series(vals2)
    b1, b2 = fc.backtest(y1, 3, 24), fc.backtest(y2, 3, 24)
    # previsões feitas em origens até o índice 29 não podem mudar
    o = y1.index[29]
    p1 = b1[b1.origin <= o].sort_values(["model", "origin", "h"]).pred.to_numpy()
    p2 = b2[b2.origin <= o].sort_values(["model", "origin", "h"]).pred.to_numpy()
    assert np.allclose(p1, p2)


def test_seasonal_series_prefers_seasonal_model_and_flat_prefers_naive():
    season = np.tile([50, 60, 80, 120, 90, 70, 60, 55, 65, 85, 150, 170], 4).astype(float)
    sc = fc.score(fc.backtest(_series(season), 3, 24))
    assert fc.champion(sc) in ("seasonal_naive", "ets")
    flat = np.full(40, 100.0)
    sc2 = fc.score(fc.backtest(_series(flat), 3, 24))
    assert fc.champion(sc2) == "naive"  # parcimônia: empate → modelo mais simples


def test_interval_calibration_reports_out_of_sample_coverage():
    rng = np.random.default_rng(7)
    vals = 200 + rng.normal(0, 10, 48)
    bt = fc.backtest(_series(vals), 3, 24)
    cal = fc.interval_calibration(bt, "naive")
    assert cal["nominal"] == 0.8 and 0 <= cal["coverage"] <= 1 and cal["n_test"] > 0


def test_seasonality_weights_sum_to_one():
    w = planning.seasonality_weights(pd.Series([1, 2, 3, 0, 5], index=[1, 2, 3, 4, 12]))
    assert w.sum() == pytest.approx(1.0, abs=1e-15)
    assert len(w) == 12 and w[4] == 0


def _drivers():
    return pd.DataFrame([{"period": "2026-01", "category": "A", "channel_key": "loja_fisica", "units": 100,
                          "gross_price": 1000.0, "discount_rate": 0.1, "return_rate": 0.05, "tax_rate": 0.2,
                          "unit_cost": 500.0, "freight_rate": 0.0, "payfee_rate": 0.02, "commission_rate": 0.01}])


def test_driver_tree_manual_case():
    fixed = pd.DataFrame([{"period": "2026-01", "leaf": "DF.05", "amount_cents": 1000}])
    lv = planning.driver_leaves(_drivers(), fixed)
    v = lv.groupby("leaf").amount_cents.sum().to_dict()
    # bruta 100×1000 = 100000; desconto 10000; devolução 5% de 90000 = 4500; tributo 20% de 85500 = 17100
    assert v["RB.01"] == 100000 and v["DED.01"] == -10000 and v["DED.02"] == -4500 and v["DED.03"] == -17100
    assert v["CMV.01"] == -50000 and v["DV.02"] == -2000 and v["DV.03"] == -900 and v["DF.05"] == -1000
    rows = {r["code"]: r["value_cents"] for r in statement({k: int(x) for k, x in v.items()}, LAB_TEMPLATE)}
    assert rows["RL"] == 68400 and rows["LB"] == 18400


def test_overrides_do_not_mutate_base_and_move_in_expected_direction():
    d = _drivers()
    f = pd.DataFrame([{"period": "2026-01", "leaf": "DF.05", "amount_cents": 1000}])
    d2, f2 = planning.apply_overrides(d, f, {"price_change": 0.1, "opex_change": 0.2})
    assert d.gross_price.iloc[0] == 1000.0 and f.amount_cents.iloc[0] == 1000
    assert d2.gross_price.iloc[0] == pytest.approx(1100.0) and f2.amount_cents.iloc[0] == 1200


def test_budget_top_down_reconciliation_scale_units():
    from fpa.sources import synthetic_retail as sr
    ds = sr.generate(sr.LabConfig(profile="small"))
    da = sr.depreciation_schedule(ds.capex, [str(p) for p in pd.period_range("2023-11", "2026-12", freq="M")])
    a = planning.BudgetAssumptions(fiscal_year=2026, data_cutoff="2025-09", reconcile="scale_units", top_down_rl_growth=0.10)
    b = planning.build_budget(ds.sales, ds.opex, ds.campaign_cost, da, a)
    rec = b["reconciliation"]
    assert sum(rec["weights"].values()) == pytest.approx(1.0, abs=1e-6)
    # após escalar unidades, a RL bottom-up fica no alvo top-down (resíduo de arredondamento < 0,1%)
    assert abs(rec["rl_after_reconcile_cents"] - rec["rl_top_down_cents"]) / rec["rl_top_down_cents"] < 0.001
    assert set(b["drivers"].period) == {f"2026-{m:02d}" for m in range(1, 13)}
