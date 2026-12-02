"""
Motor da DRE gerencial (Commercial P&L).

Convenção de sinais (docs/fpa/FINANCIAL_POLICY.md §2): valores **com sinal** —
receitas positivas, deduções/custos/despesas negativas. Com isso:
- subtotal = soma algébrica dos componentes;
- favorabilidade é uniforme: Δ = actual − base > 0 é favorável em qualquer linha.

Cada caso tem um template próprio. UCI e Olist NÃO recebem a hierarquia completa:
linhas sem insumo observado ficam `None` (N/A) com o motivo, em vez de valores
fictícios. Percentuais sempre sobre somas (ponderados), denominador zero → None.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Optional, Sequence

import pandas as pd

from .money import safe_ratio


@dataclass(frozen=True)
class Account:
    code: str
    name: str
    kind: str                      # leaf | group | subtotal
    parent: Optional[str] = None
    components: tuple = ()         # para subtotal: códigos de grupos/subtotais somados
    unavailable_reason: str = ""   # preenchido quando a linha é N/A no template


@dataclass
class Template:
    template_id: str
    currency: str
    accounts: List[Account]
    pct_base: Optional[str]        # linha usada como denominador dos percentuais
    notes: str = ""
    index: Dict[str, Account] = field(default_factory=dict)

    def __post_init__(self):
        self.index = {a.code: a for a in self.accounts}

    def leaves(self) -> List[str]:
        return [a.code for a in self.accounts if a.kind == "leaf"]


def _A(code, name, kind, parent=None, components=(), na=""):
    return Account(code, name, kind, parent, tuple(components), na)


LAB_TEMPLATE = Template("dre_varejo_v1", "BRL", [
    _A("RB", "Receita bruta", "group"),
    _A("RB.01", "Venda de mercadorias", "leaf", "RB"),
    _A("DED", "(−) Deduções da receita", "group"),
    _A("DED.01", "Descontos comerciais", "leaf", "DED"),
    _A("DED.02", "Devoluções", "leaf", "DED"),
    _A("DED.03", "Tributos sobre vendas (simplificado)", "leaf", "DED"),
    _A("RL", "Receita líquida", "subtotal", components=("RB", "DED")),
    _A("CMV", "(−) Custo das mercadorias vendidas", "group"),
    _A("CMV.01", "CMV (custo vigente, devoluções revertidas)", "leaf", "CMV"),
    _A("LB", "Lucro bruto", "subtotal", components=("RL", "CMV")),
    _A("DV", "(−) Despesas variáveis comerciais/logísticas", "group"),
    _A("DV.01", "Frete de entrega", "leaf", "DV"),
    _A("DV.02", "Taxas de meios de pagamento", "leaf", "DV"),
    _A("DV.03", "Comissões (vendedores e marketplace)", "leaf", "DV"),
    _A("MC", "Margem de contribuição", "subtotal", components=("LB", "DV")),
    _A("DF", "(−) Despesas fixas operacionais", "group"),
    _A("DF.01", "Aluguel e ocupação de lojas", "leaf", "DF"),
    _A("DF.02", "Pessoal de lojas", "leaf", "DF"),
    _A("DF.03", "Operação do CD", "leaf", "DF"),
    _A("DF.04", "Tecnologia e sistemas", "leaf", "DF"),
    _A("DF.05", "Pessoal administrativo", "leaf", "DF"),
    _A("DF.06", "Serviços gerais e administrativos", "leaf", "DF"),
    _A("DF.07", "Marketing institucional", "leaf", "DF"),
    _A("DF.08", "Mídia e custos de campanhas", "leaf", "DF"),
    _A("EBITDA", "EBITDA gerencial", "subtotal", components=("MC", "DF")),
    _A("DA", "(−) Depreciação e amortização", "group"),
    _A("DA.01", "Depreciação e amortização (CAPEX linear)", "leaf", "DA"),
    _A("EBIT", "EBIT", "subtotal", components=("EBITDA", "DA")),
    _A("RF", "Resultado financeiro", "group"),
    _A("RF.01", "Resultado financeiro (simplificado)", "leaf", "RF"),
    _A("LAIR", "Resultado antes do IR/CSLL", "subtotal", components=("EBIT", "RF")),
    _A("IR", "(−) IR/CSLL", "group"),
    _A("IR.01", "IR/CSLL (34% sobre LAIR positivo, simplificado)", "leaf", "IR"),
    _A("LL", "Resultado líquido", "subtotal", components=("LAIR", "IR")),
], pct_base="RL", notes="Caso sintético: todos os valores são do laboratório.")

# OPEX: conta do gerador → folha da DRE
OPEX_TO_LEAF = {"5.1.01": "DF.01", "5.1.02": "DF.02", "5.2.01": "DF.03", "5.3.01": "DF.04",
                "5.4.01": "DF.05", "5.4.02": "DF.06", "5.5.01": "DF.07", "5.5.02": "DF.08"}

UCI_TEMPLATE = Template("dre_uci_observado_v1", "GBP", [
    _A("RB", "Receita bruta de transações", "group"),
    _A("RB.01", "Vendas (quantidade × preço, notas não canceladas)", "leaf", "RB"),
    _A("DED", "(−) Cancelamentos/estornos", "group"),
    _A("DED.02", "Notas de cancelamento ('C…')", "leaf", "DED"),
    _A("RLE", "Receita de transações líquida de estornos", "subtotal", components=("RB", "DED")),
    _A("CMV", "(−) CMV", "group", na="Fonte não tem custo unitário"),
    _A("DF", "(−) Despesas operacionais", "group", na="Fonte não tem despesas"),
    _A("EBITDA", "EBITDA", "subtotal", components=("RLE", "CMV", "DF"), na="Insumos ausentes"),
], pct_base="RLE", notes="Receita de transações não é receita contábil após tributos/descontos.")

OLIST_TEMPLATE = Template("dre_olist_observado_v1", "BRL", [
    _A("GMV", "GMV — valor de itens (price)", "group"),
    _A("GMV.01", "Itens de pedidos entregues", "leaf", "GMV"),
    _A("FRT", "Frete informado (freight_value)", "group"),
    _A("FRT.01", "Frete de itens entregues", "leaf", "FRT"),
    _A("GMVF", "Valor de itens + frete informado", "subtotal", components=("GMV", "FRT")),
    _A("RL", "Receita líquida da Olist", "group", na="Dataset não traz comissão/receita reconhecida da Olist"),
    _A("CMV", "(−) CMV", "group", na="price não é custo do produto"),
], pct_base="GMV", notes="GMV de marketplace não é receita líquida contábil; seller_id ≠ loja.")

TEMPLATES = {"lab_omni_brl": LAB_TEMPLATE, "uci_gbp": UCI_TEMPLATE, "olist_brl": OLIST_TEMPLATE}


def statement(leaf_values: Dict[str, Optional[int]], template: Template) -> List[dict]:
    """Monta a DRE (lista ordenada de linhas) a partir dos valores das folhas (centavos)."""
    values: Dict[str, Optional[int]] = {}
    for a in template.accounts:
        if a.kind == "leaf":
            values[a.code] = None if a.unavailable_reason else leaf_values.get(a.code)
    for a in template.accounts:
        if a.kind == "group":
            if a.unavailable_reason:
                values[a.code] = None
                continue
            kids = [values[c.code] for c in template.accounts if c.parent == a.code]
            avail = [k for k in kids if k is not None]
            values[a.code] = sum(avail) if avail else None
    for a in template.accounts:
        if a.kind == "subtotal":
            comps = [values.get(c) for c in a.components]
            values[a.code] = None if (a.unavailable_reason or any(c is None for c in comps)) else sum(comps)
    base = values.get(template.pct_base) if template.pct_base else None
    rows = []
    for a in template.accounts:
        v = values[a.code]
        rows.append({
            "code": a.code, "name": a.name, "kind": a.kind, "parent": a.parent,
            "value_cents": v,
            "pct_of_base": None if v is None else _f(safe_ratio(v, base)),
            "na_reason": a.unavailable_reason or ("" if v is not None else "sem dado no período"),
        })
    return rows


def _f(x):
    return None if x is None else round(float(x), 6)


def statement_by(leaves: pd.DataFrame, template: Template, by: Sequence[str]) -> pd.DataFrame:
    """DRE por grupo (ex.: período). `leaves`: colunas by + [leaf, amount_cents]."""
    out = []
    for key, g in leaves.groupby(list(by)):
        key = key if isinstance(key, tuple) else (key,)
        vals = g.groupby("leaf")["amount_cents"].sum().astype("int64").to_dict()
        for r in statement({k: int(v) for k, v in vals.items()}, template):
            out.append({**dict(zip(by, key)), **r})
    return pd.DataFrame(out)


# ---------------------------------------------------------------------------
# Construção das folhas por caso
# ---------------------------------------------------------------------------

def lab_leaves(sales: pd.DataFrame, opex: pd.DataFrame, campaign_cost: pd.DataFrame,
               da: pd.DataFrame, extra_dims: Iterable[str] = ()) -> pd.DataFrame:
    """Folhas da DRE do laboratório em formato longo (period, [dims], leaf, amount_cents).

    `extra_dims` só se aplica a vendas (ex.: category, channel_key); OPEX/D&A entram
    no nível de período (não são rateados aqui — rateio é explícito em profitability).
    """
    dims = ["period", *extra_dims]
    s = sales.groupby(dims)[["gross_cents", "discount_cents", "return_cents", "tax_cents", "cogs_cents",
                             "freight_cents", "payment_fee_cents", "commission_cents"]].sum().reset_index()
    m = {"gross_cents": ("RB.01", 1), "discount_cents": ("DED.01", -1), "return_cents": ("DED.02", -1),
         "tax_cents": ("DED.03", -1), "cogs_cents": ("CMV.01", -1), "freight_cents": ("DV.01", -1),
         "payment_fee_cents": ("DV.02", -1), "commission_cents": ("DV.03", -1)}
    parts = []
    for col, (leaf, sign) in m.items():
        parts.append(s[dims].assign(leaf=leaf, amount_cents=s[col].astype("int64") * sign))
    if not list(extra_dims):
        o = opex.assign(leaf=opex.account_code.map(OPEX_TO_LEAF)).groupby(["period", "leaf"])["amount_cents"].sum().reset_index()
        parts.append(o.assign(amount_cents=-o.amount_cents.astype("int64")))
        c = campaign_cost.assign(total=campaign_cost.media_cents + campaign_cost.incremental_cost_cents)
        c = c.groupby("period")["total"].sum().reset_index()
        parts.append(pd.DataFrame({"period": c.period, "leaf": "DF.08", "amount_cents": -c.total.astype("int64")}))
        d = da.groupby("period")["da_cents"].sum().reset_index()
        parts.append(pd.DataFrame({"period": d.period, "leaf": "DA.01", "amount_cents": -d.da_cents.astype("int64")}))
    out = pd.concat(parts, ignore_index=True)
    return out


def add_financial_and_tax(leaves: pd.DataFrame, net_debt_cents: int = 0, monthly_rate: float = 0.0105,
                          tax_rate: float = 0.34) -> pd.DataFrame:
    """Resultado financeiro e IR/CSLL simplificados (laboratório, rotulados).

    RF = −dívida líquida × taxa mensal (sintética). IR/CSLL = 34% do LAIR mensal positivo
    (simplificação didática; sem compensação de prejuízo fiscal).
    """
    per = leaves.groupby("period")["amount_cents"].sum()
    rows = []
    for p, ebit in per.items():
        rf = -int(round(net_debt_cents * monthly_rate))
        lair = int(ebit) + rf
        ir = -int(round(max(lair, 0) * tax_rate))
        rows += [{"period": p, "leaf": "RF.01", "amount_cents": rf}, {"period": p, "leaf": "IR.01", "amount_cents": ir}]
    return pd.concat([leaves, pd.DataFrame(rows)], ignore_index=True)


def ytd(df: pd.DataFrame, year: str, upto: str) -> pd.DataFrame:
    """Filtra folhas de `year` até o período `upto` (inclusive)."""
    return df[(df.period.str[:4] == year) & (df.period <= upto)]
