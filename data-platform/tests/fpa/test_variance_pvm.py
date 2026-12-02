"""Golden tests do PVM e do bridge de margem — gabaritos calculados à mão (spec §4 e Anexo A §5.4)."""
import random

import pandas as pd
import pytest

from fpa.variance import bridge_sums_exactly, gross_profit_bridge, pvm, variance_rows


def _df(rows):
    # rows: (item, qty, preço unitário em R$) → valor em centavos
    return pd.DataFrame([{"item": i, "qty": q, "value_cents": int(round(q * p * 100))} for i, q, p in rows])


def test_golden_case_prompt_principal():
    # base A 60×10 + B 40×20 = 1400; atual A 50×11 + B 70×19 = 1880
    r = pvm(_df([("A", 60, 10), ("B", 40, 20)]), _df([("A", 50, 11), ("B", 70, 19)]))
    assert (r.r0, r.r1) == (140000, 188000)
    assert r.volume == 28000 and r.mix == 22000 and r.price == -2000
    assert r.rounding == 0 and r.delta == 48000


def test_golden_case_anexo_a():
    # base 1400; atual A 40×11 + B 80×19 = 1960 → volume 280, mix 320, preço −40, total 560
    r = pvm(_df([("A", 60, 10), ("B", 40, 20)]), _df([("A", 40, 11), ("B", 80, 19)]))
    assert (r.volume, r.mix, r.price, r.delta) == (28000, 32000, -4000, 56000)
    assert bridge_sums_exactly(r.as_bridge())


def test_pure_effects():
    base = _df([("A", 10, 10), ("B", 10, 20)])
    vol = pvm(base, _df([("A", 20, 10), ("B", 20, 20)]))
    assert (vol.volume, vol.mix, vol.price) == (30000, 0, 0)
    mix = pvm(base, _df([("A", 5, 10), ("B", 15, 20)]))
    assert (mix.volume, mix.price) == (0, 0) and mix.mix == 5000
    price = pvm(base, _df([("A", 10, 11), ("B", 10, 22)]))
    assert (price.volume, price.mix, price.price) == (0, 0, 3000)


def test_new_and_discontinued_items_are_separate():
    base = _df([("A", 10, 10), ("OLD", 5, 8)])
    act = _df([("A", 10, 10), ("NEW", 3, 50)])
    r = pvm(base, act)
    assert r.new_items == 15000 and r.discontinued == -4000
    assert (r.volume, r.mix, r.price) == (0, 0, 0)
    assert r.n_new == 1 and r.n_discontinued == 1
    assert bridge_sums_exactly(r.as_bridge())


def test_negative_quantity_is_excluded_not_zeroed():
    r = pvm(_df([("A", 10, 10), ("R", -2, 10)]), _df([("A", 10, 10)]))
    assert r.excluded == ["R"]


def test_rounding_line_is_explicit_and_bridge_closes():
    # preços com dízima: os efeitos não fecham em centavos sem a linha de arredondamento
    base = pd.DataFrame([{"item": "A", "qty": 3, "value_cents": 1000}, {"item": "B", "qty": 7, "value_cents": 2333}])
    act = pd.DataFrame([{"item": "A", "qty": 11, "value_cents": 3701}, {"item": "B", "qty": 13, "value_cents": 4447}])
    r = pvm(base, act)
    assert r.volume + r.mix + r.price + r.rounding == r.delta
    assert abs(r.rounding) <= 2
    assert bridge_sums_exactly(r.as_bridge())


@pytest.mark.parametrize("seed", range(25))
def test_property_pvm_always_reconciles(seed):
    rng = random.Random(seed)
    items = [f"I{i}" for i in range(rng.randint(1, 15))]
    base = pd.DataFrame([{"item": i, "qty": rng.randint(0, 50), "value_cents": rng.randint(0, 10**7)} for i in items])
    act = pd.DataFrame([{"item": i, "qty": rng.randint(0, 50), "value_cents": rng.randint(0, 10**7)}
                        for i in items + [f"N{k}" for k in range(rng.randint(0, 3))]])
    r = pvm(base, act)
    total = r.volume + r.mix + r.price + r.new_items + r.discontinued + r.no_qty + r.rounding
    assert total == r.delta
    assert abs(r.rounding) <= 3


def test_gross_profit_bridge_with_unit_cost_effect():
    base = pd.DataFrame([{"item": "A", "qty": 60, "revenue_cents": 60000, "cost_cents": 36000},
                         {"item": "B", "qty": 40, "revenue_cents": 80000, "cost_cents": 56000}])
    # custo unitário de A sobe de 6 para 7; quantidades/preços mudam
    act = pd.DataFrame([{"item": "A", "qty": 50, "revenue_cents": 55000, "cost_cents": 35000},
                        {"item": "B", "qty": 70, "revenue_cents": 133000, "cost_cents": 98000}])
    res = gross_profit_bridge(base, act)
    assert res["gp0"] == 140000 - 92000 and res["gp1"] == 188000 - 133000
    assert bridge_sums_exactly(res["bridge"])
    steps = {b["step"]: b["value_cents"] for b in res["bridge"]}
    assert steps["Preço"] == -2000
    # custo unitário de A +1 × 50 un = −5000 de lucro bruto
    assert steps["Custo unitário"] == -5000


def test_variance_favorability_uniform_with_signed_values():
    rows = variance_rows({"RL": 1100, "CMV": -720}, {"RL": 1000, "CMV": -600}, {"RL": "RL", "CMV": "CMV"})
    by = {r["code"]: r for r in rows}
    assert by["RL"]["favorable"] is True and by["RL"]["delta_pct"] == 0.1
    assert by["CMV"]["favorable"] is False and by["CMV"]["delta_cents"] == -120


def test_variance_zero_base_is_na_and_missing_is_not_zero():
    rows = variance_rows({"X": 10, "Y": None}, {"X": 0, "Y": 5}, {"X": "X", "Y": "Y"})
    by = {r["code"]: r for r in rows}
    assert by["X"]["delta_pct"] is None and by["X"]["delta_cents"] == 10
    assert by["Y"]["delta_cents"] is None
