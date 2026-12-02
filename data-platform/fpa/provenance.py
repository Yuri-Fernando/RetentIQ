"""
Proveniência por métrica e registro de casos.

Origens (docs/fpa/DATA_CARD.md):
- real_observed  — valor publicado/observado na fonte pública, sem transformação de mérito;
- derived_real   — derivado só de insumos reais (ex.: ticket médio Olist);
- synthetic      — gerado pelo laboratório (seed, versão do gerador);
- derived_mixed  — depende de pelo menos um insumo sintético e um real;
- unavailable    — a fonte não tem o dado; exibido como N/A, nunca 0.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Iterable


class Origin(str, Enum):
    REAL_OBSERVED = "real_observed"
    DERIVED_REAL = "derived_real"
    SYNTHETIC = "synthetic"
    DERIVED_MIXED = "derived_mixed"
    UNAVAILABLE = "unavailable"


def combine(origins: Iterable[Origin]) -> Origin:
    """Origem de uma métrica calculada a partir de várias entradas.

    Regras: qualquer insumo indisponível → indisponível; sintético + real → misto;
    só sintético → sintético; só real (observado/derivado) → derived_real.
    """
    items = [Origin(o) for o in origins]
    if not items:
        return Origin.UNAVAILABLE
    if Origin.UNAVAILABLE in items:
        return Origin.UNAVAILABLE
    has_syn = any(o in (Origin.SYNTHETIC, Origin.DERIVED_MIXED) for o in items)
    has_real = any(o in (Origin.REAL_OBSERVED, Origin.DERIVED_REAL, Origin.DERIVED_MIXED) for o in items)
    if Origin.DERIVED_MIXED in items or (has_syn and has_real):
        return Origin.DERIVED_MIXED
    if has_syn:
        return Origin.SYNTHETIC
    return Origin.DERIVED_REAL


@dataclass(frozen=True)
class CaseInfo:
    case_id: str
    label: str
    currency: str
    base_origin: Origin
    source_ids: tuple
    notes: str = ""
    unavailable_dims: tuple = field(default_factory=tuple)


# Registro único dos casos. Nenhum total é calculado entre casos diferentes.
CASES = {
    "uci_gbp": CaseInfo(
        "uci_gbp", "Caso A — UCI Online Retail II (Reino Unido, 2009–2011)", "GBP",
        Origin.REAL_OBSERVED, ("uci_online_retail_ii",),
        "Receita de transações líquida de estornos; não é receita contábil após tributos. "
        "Sem custo, tributos, lojas, campanhas ou budget: N/A.",
        ("cmv", "tax", "store", "channel", "campaign", "opex", "budget"),
    ),
    "olist_brl": CaseInfo(
        "olist_brl", "Caso B — Olist Brazilian E-Commerce (2016–2018)", "BRL",
        Origin.REAL_OBSERVED, ("olist_brazilian_ecommerce",),
        "GMV/valor de itens e frete informado pelo marketplace; não é receita líquida da Olist "
        "nem custo do produto. seller_id é vendedor, não loja física.",
        ("cmv", "tax", "store", "channel", "opex", "budget"),
    ),
    "lab_omni_brl": CaseInfo(
        "lab_omni_brl", "Caso C — Varejo omnichannel laboratório (sintético)", "BRL",
        Origin.SYNTHETIC, ("synthetic_retail_generator",),
        "Empresa fictícia. Todos os valores são sintéticos (seed e versão do gerador "
        "registrados). Não representa nenhuma empresa real.",
        (),
    ),
    "cvm_public_brl": CaseInfo(
        "cvm_public_brl", "Caso D — Demonstrações públicas CVM (DFP/ITR)", "BRL",
        Origin.REAL_OBSERVED, ("cvm_dfp", "cvm_itr"),
        "Demonstrações consolidadas publicadas na CVM. Projeções sobre elas são estimativas "
        "autorais, não orçamento corporativo.",
        ("sku", "store", "channel", "campaign"),
    ),
}


def assert_same_case(*case_ids: str) -> str:
    """Guarda de segregação: falha se alguém tentar combinar casos diferentes."""
    unique = set(case_ids)
    if len(unique) != 1:
        raise ValueError(f"operação entre casos diferentes é proibida: {sorted(unique)}")
    cid = unique.pop()
    if cid not in CASES:
        raise ValueError(f"case_id desconhecido: {cid}")
    return cid
