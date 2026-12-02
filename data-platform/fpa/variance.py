"""
Variance analysis e PVM (preço, volume, mix).

PVM — convenção sequencial (docs/fpa/FINANCIAL_POLICY.md §4), sobre itens comparáveis
(presentes nas duas bases, com quantidade > 0 e preço definido):
    Q0 = Σq0, Q1 = Σq1, mix0_i = q0_i/Q0, mix1_i = q1_i/Q1
    Volume = (Q1 − Q0) × Σ mix0_i·p0_i
    Mix    = Q1 × Σ (mix1_i − mix0_i)·p0_i
    Preço  = Q1 × Σ mix1_i·(p1_i − p0_i)
    R1 − R0 (comparáveis) = Volume + Mix + Preço   (identidade exata)
Itens novos (q0 = 0) e descontinuados (q1 = 0) entram em linhas próprias, e o
total fecha: ΔR = Volume + Mix + Preço + Novos + Descontinuados.

Cálculo exato em `Fraction`; cada efeito é arredondado para centavos e a diferença
para o Δ observado em centavos vira a linha explícita "Arredondamento" (nunca escondida).

Bridge de lucro bruto: o custo C = Σ q_i·c_i se decompõe com a mesma fórmula
(volume/mix/custo unitário). ΔLB = ΔR − ΔC fecha exatamente:
    LB volume = Vol_R − Vol_C,  LB mix = Mix_R − Mix_C,  preço = Preço_R,
    custo unitário = −CustoUnit_C,  novos/descontinuados = R − C dos itens.
"""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from typing import Dict, List, Optional, Sequence

import pandas as pd

from .money import fraction_to_cents, pct_change, ratio_float, to_cents


# ---------------------------------------------------------------------------
# Desvios
# ---------------------------------------------------------------------------

def variance_rows(actual: Dict[str, Optional[int]], base: Dict[str, Optional[int]],
                  names: Dict[str, str], materiality_abs_cents: int = 0,
                  materiality_pct: float = 0.0) -> List[dict]:
    """Desvios linha a linha na convenção com sinal (Δ > 0 = favorável).

    Material quando |Δ| ≥ limite absoluto **e** |Δ%| ≥ limite relativo
    (os dois limites configuráveis; zero desliga o critério).
    """
    rows = []
    for code, name in names.items():
        a, b = actual.get(code), base.get(code)
        if a is None or b is None:
            rows.append({"code": code, "name": name, "actual_cents": a, "base_cents": b, "delta_cents": None,
                         "delta_pct": None, "favorable": None, "material": False})
            continue
        d = a - b
        pct = pct_change(a, b)
        material = abs(d) >= materiality_abs_cents and (pct is None or abs(float(pct)) >= materiality_pct)
        rows.append({"code": code, "name": name, "actual_cents": a, "base_cents": b, "delta_cents": d,
                     "delta_pct": ratio_float(pct), "favorable": (d > 0) if d != 0 else None,
                     "material": bool(material and d != 0)})
    return rows


def margin_pp(num_a, den_a, num_b, den_b) -> Optional[float]:
    """Variação de margem em pontos percentuais (ponderada pelas somas)."""
    if not den_a or not den_b or None in (num_a, num_b):
        return None
    return round((num_a / den_a - num_b / den_b) * 100, 4)


# ---------------------------------------------------------------------------
# PVM
# ---------------------------------------------------------------------------

@dataclass
class PVMResult:
    volume: int
    mix: int
    price: int
    new_items: int
    discontinued: int
    rounding: int
    r0: int
    r1: int
    n_comparable: int
    n_new: int
    n_discontinued: int
    excluded: List[str]
    no_qty: int = 0

    @property
    def delta(self) -> int:
        return self.r1 - self.r0

    def as_bridge(self, label0="Base", label1="Atual") -> List[dict]:
        steps = [("Volume", self.volume), ("Mix", self.mix), ("Preço", self.price),
                 ("Itens novos", self.new_items), ("Itens descontinuados", self.discontinued),
                 ("Valor sem quantidade", self.no_qty), ("Arredondamento", self.rounding)]
        out = [{"step": label0, "value_cents": self.r0, "kind": "total"}]
        out += [{"step": s, "value_cents": v, "kind": "delta"} for s, v in steps]
        out.append({"step": label1, "value_cents": self.r1, "kind": "total"})
        return out


def _frac(x) -> Fraction:
    if isinstance(x, Fraction):
        return x
    if isinstance(x, int):
        return Fraction(x)
    return Fraction(str(x))


def pvm(base: pd.DataFrame, actual: pd.DataFrame, key: str = "item",
        qty: str = "qty", value: str = "value_cents") -> PVMResult:
    """PVM exato. `base`/`actual`: uma linha por item com quantidade e valor (centavos).

    Preço unitário = valor / quantidade (em centavos, exato via Fraction). Itens com
    quantidade ≤ 0 ou valor ausente são excluídos e listados (nunca viram zero).
    """
    def prep(df):
        d = df.groupby(key)[[qty, value]].sum(min_count=1)
        return {k: (int(r[qty]), int(r[value])) for k, r in d.iterrows() if pd.notna(r[value])}

    b, a = prep(base), prep(actual)
    excluded = sorted(k for k, (q, _) in {**b, **a}.items() if q < 0)
    b = {k: v for k, v in b.items() if v[0] >= 0}
    a = {k: v for k, v in a.items() if v[0] >= 0}
    r0 = sum(v for _, v in b.values())
    r1 = sum(v for _, v in a.values())
    comp = sorted(k for k in set(b) & set(a) if b[k][0] > 0 and a[k][0] > 0)
    new = sorted(k for k in a if (k not in b or b[k][0] == 0) and a[k][0] > 0)
    disc = sorted(k for k in b if (k not in a or a[k][0] == 0) and b[k][0] > 0)
    new_val = sum(a[k][1] for k in new)
    disc_val = -sum(b[k][1] for k in disc)
    # valor sem unidade (ex.: ajuste/crédito com quantidade 0): linha própria, não some
    no_qty = sum(v for q, v in a.values() if q == 0) - sum(v for q, v in b.values() if q == 0)

    Q0 = sum(b[k][0] for k in comp)
    Q1 = sum(a[k][0] for k in comp)
    vol = mix = price = Fraction(0)
    if Q0 > 0 and Q1 > 0:
        p0 = {k: Fraction(b[k][1], b[k][0]) for k in comp}
        p1 = {k: Fraction(a[k][1], a[k][0]) for k in comp}
        m0 = {k: Fraction(b[k][0], Q0) for k in comp}
        m1 = {k: Fraction(a[k][0], Q1) for k in comp}
        vol = (Q1 - Q0) * sum(m0[k] * p0[k] for k in comp)
        mix = Q1 * sum((m1[k] - m0[k]) * p0[k] for k in comp)
        price = Q1 * sum(m1[k] * (p1[k] - p0[k]) for k in comp)
        assert vol + mix + price == sum(a[k][1] for k in comp) - sum(b[k][1] for k in comp)
    # efeitos já estão em centavos (Fraction); arredonda para centavo inteiro HALF_UP
    rv, rm, rp = (int(to_cents(x / 100)) for x in (vol, mix, price))
    rounding = (r1 - r0) - (rv + rm + rp + new_val + disc_val + no_qty)
    return PVMResult(rv, rm, rp, new_val, disc_val, rounding, r0, r1, len(comp), len(new), len(disc), excluded, no_qty)


def gross_profit_bridge(base: pd.DataFrame, actual: pd.DataFrame, key: str = "item", qty: str = "qty",
                        revenue: str = "revenue_cents", cost: str = "cost_cents") -> Dict[str, object]:
    """Bridge de lucro bruto = PVM da receita − decomposição do custo (volume/mix/custo unitário)."""
    rpvm = pvm(base, actual, key, qty, revenue)
    cpvm = pvm(base, actual, key, qty, cost)
    gp0 = rpvm.r0 - cpvm.r0
    gp1 = rpvm.r1 - cpvm.r1
    steps = [
        ("Volume", rpvm.volume - cpvm.volume),
        ("Mix", rpvm.mix - cpvm.mix),
        ("Preço", rpvm.price),
        ("Custo unitário", -cpvm.price),
        ("Itens novos", rpvm.new_items - cpvm.new_items),
        ("Itens descontinuados", rpvm.discontinued - cpvm.discontinued),
        ("Valor sem quantidade", rpvm.no_qty - cpvm.no_qty),
    ]
    rounding = (gp1 - gp0) - sum(v for _, v in steps)
    steps.append(("Arredondamento", rounding))
    bridge = [{"step": "Lucro bruto base", "value_cents": gp0, "kind": "total"}]
    bridge += [{"step": s, "value_cents": v, "kind": "delta"} for s, v in steps]
    bridge.append({"step": "Lucro bruto atual", "value_cents": gp1, "kind": "total"})
    return {"bridge": bridge, "revenue_pvm": rpvm, "cost_pvm": cpvm, "gp0": gp0, "gp1": gp1}


def bridge_sums_exactly(bridge: Sequence[dict]) -> bool:
    totals = [b["value_cents"] for b in bridge if b["kind"] == "total"]
    deltas = [b["value_cents"] for b in bridge if b["kind"] == "delta"]
    return len(totals) == 2 and totals[0] + sum(deltas) == totals[1]


def frac_to_cents(x: Fraction) -> int:
    return fraction_to_cents(x)
