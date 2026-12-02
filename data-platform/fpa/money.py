"""
Dinheiro e razões financeiras.

Convenção (docs/fpa/FINANCIAL_POLICY.md):
- valores monetários persistidos como **centavos inteiros** (int);
- arredondamento ROUND_HALF_UP para centavos (convenção comercial brasileira);
- divisão por zero/denominador ausente → None (exibido como "N/A"), nunca 0;
- nulo nunca vira zero: funções propagam None.
"""
from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from fractions import Fraction
from typing import Iterable, Optional, Union

Number = Union[int, float, str, Decimal, Fraction]
CENT = Decimal("0.01")


def to_decimal(value: Optional[Number]) -> Optional[Decimal]:
    if value is None:
        return None
    if isinstance(value, Decimal):
        return value
    if isinstance(value, Fraction):
        return Decimal(value.numerator) / Decimal(value.denominator)
    if isinstance(value, float):
        # repr() evita o ruído binário de Decimal(float)
        return Decimal(repr(value))
    try:
        return Decimal(str(value))
    except InvalidOperation as exc:  # pragma: no cover - mensagem clara
        raise ValueError(f"valor monetário inválido: {value!r}") from exc


def to_cents(value: Optional[Number]) -> Optional[int]:
    """Converte unidades monetárias (ex.: 10.005) em centavos inteiros (1001)."""
    d = to_decimal(value)
    if d is None:
        return None
    return int((d / CENT).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def fraction_to_cents(value: Fraction) -> int:
    """Arredonda uma fração (em unidades monetárias) para centavos, HALF_UP."""
    return to_cents(value)  # type: ignore[return-value]


def from_cents(cents: Optional[int]) -> Optional[Decimal]:
    if cents is None:
        return None
    return (Decimal(int(cents)) * CENT).quantize(CENT)


def sum_cents(values: Iterable[Optional[int]]) -> Optional[int]:
    """Soma centavos; se todos forem None, devolve None (ausência ≠ zero)."""
    total = 0
    seen = False
    for v in values:
        if v is None:
            continue
        seen = True
        total += int(v)
    return total if seen else None


def safe_ratio(numerator: Optional[Number], denominator: Optional[Number]) -> Optional[Decimal]:
    """numerator/denominator; None se algum for None ou denominador zero."""
    n, d = to_decimal(numerator), to_decimal(denominator)
    if n is None or d is None or d == 0:
        return None
    return n / d


def pct_change(actual: Optional[Number], base: Optional[Number]) -> Optional[Decimal]:
    """Variação % = (actual - base) / |base|; None se base zero ou ausente."""
    a, b = to_decimal(actual), to_decimal(base)
    if a is None or b is None or b == 0:
        return None
    return (a - b) / abs(b)


def ratio_float(value: Optional[Decimal], ndigits: int = 6) -> Optional[float]:
    """Para serialização (JSON/API) de razões — dinheiro continua em centavos."""
    if value is None:
        return None
    return round(float(value), ndigits)


def fmt_brl(cents: Optional[int]) -> str:
    if cents is None:
        return "N/A"
    d = from_cents(cents)
    s = f"{d:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {s}"
