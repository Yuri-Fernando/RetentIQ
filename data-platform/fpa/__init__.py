"""
Retail FP&A & Commercial Intelligence — bounded context do RetentIQ (v2.3.0).

Motor financeiro único (ver docs/adr/ADR-005-fpa-bounded-context.md). Regras:
- dinheiro em centavos inteiros; cálculos exatos com Decimal/Fraction;
- todo resultado carrega case_id, moeda e origem (real/derivado/sintético/misto);
- casos nunca são somados entre si; não há conversão de moeda implícita.
"""
from __future__ import annotations

__version__ = "2.3.0"
# Versão da política financeira (reconhecimento, sinais, PVM, rateio). Muda quando
# uma regra de cálculo muda — vai em todo snapshot para rastreabilidade.
POLICY_VERSION = "fpa-policy-1.0"
