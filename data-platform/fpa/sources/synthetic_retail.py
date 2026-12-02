"""
Caso C — varejo omnichannel de laboratório (BRL), 100% SINTÉTICO.

Empresa fictícia "Varejo Lab". Não copia identidade, números ou estrutura de nenhuma
empresa real. Determinístico por `seed` + `GENERATOR_VERSION`; o gabarito das
anomalias injetadas é exportado junto (docs/fpa/DATA_CARD.md).

Grão de vendas: mês × SKU × loja × canal. Lojas físicas vendem no canal
`loja_fisica`; o CD de e-commerce vende em `ecommerce_1p` e `marketplace`.

Toda conta monetária é calculada por linha e arredondada para centavos inteiros
ANTES de qualquer agregação, então as identidades valem exatamente:
    net = gross − discount − returns − tax
    cogs = (qty − returned_qty) × unit_cost   (custo vigente no mês)
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Dict, List

import numpy as np
import pandas as pd

GENERATOR_VERSION = "synthetic-retail-1.0.0"

PROFILES = {
    # nome: (n_skus, n_lojas_fisicas)
    "small": (24, 3),
    "medium": (200, 6),
    "large": (600, 40),
}

# categoria: preço base (R$), razão custo / preço líquido de tributos e desconto base,
# alíquota simplificada de tributos sobre vendas, taxa de devolução, força da
# sazonalidade de fim de ano
CATEGORIES = {
    "Smartphones": (1800.0, 0.74, 0.22, 0.05, 1.0),
    "Informática": (2600.0, 0.76, 0.20, 0.04, 0.8),
    "TV e Vídeo": (2900.0, 0.72, 0.24, 0.04, 1.1),
    "Eletroportáteis": (320.0, 0.60, 0.25, 0.06, 0.9),
    "Móveis": (1100.0, 0.55, 0.20, 0.07, 0.4),
    "Utilidades Domésticas": (90.0, 0.52, 0.25, 0.03, 0.5),
    "Beleza": (70.0, 0.46, 0.27, 0.02, 0.6),
    "Brinquedos": (150.0, 0.54, 0.24, 0.03, 1.4),
}
UFS = ["SP", "MG", "RJ", "PR", "BA", "RS", "PE", "GO", "SC", "CE"]
REGION = {"SP": "Sudeste", "MG": "Sudeste", "RJ": "Sudeste", "PR": "Sul", "RS": "Sul", "SC": "Sul",
          "BA": "Nordeste", "PE": "Nordeste", "CE": "Nordeste", "GO": "Centro-Oeste"}

# sazonalidade mensal de volume (1 = mês médio)
SEASON = np.array([0.82, 0.78, 0.92, 0.90, 1.05, 0.95, 0.97, 0.98, 0.96, 1.00, 1.45, 1.38])
# campanhas fixas (mês → (nome, desconto adicional, uplift de volume, mídia R$/loja-mês))
CAMPAIGNS = {
    5: ("Dia das Mães", 0.05, 0.10, 18000.0),
    11: ("Black Friday", 0.15, 0.55, 60000.0),
    12: ("Natal", 0.06, 0.20, 30000.0),
}
CHANNEL_RATES = {
    # canal: (taxa de pagamento, frete s/ receita, comissão vendedor, comissão marketplace)
    "loja_fisica": (0.018, 0.000, 0.015, 0.000),
    "ecommerce_1p": (0.025, 0.045, 0.000, 0.000),
    "marketplace": (0.000, 0.030, 0.000, 0.140),
}


@dataclass
class LabConfig:
    seed: int = 42
    profile: str = "medium"
    start: str = "2023-11"
    hist_months: int = 36            # até 2026-10 (data de corte do actual)
    price_inflation: float = 0.045   # reajuste anual de preço de lista (janeiro)
    cost_inflation: float = 0.050    # reajuste anual de custo (janeiro)
    opex_inflation: float = 0.055
    anomalies: bool = True

    @property
    def periods(self) -> List[str]:
        return [str(p) for p in pd.period_range(self.start, periods=self.hist_months, freq="M")]


@dataclass
class LabDataset:
    config: LabConfig
    products: pd.DataFrame
    stores: pd.DataFrame
    channels: pd.DataFrame
    cost_centers: pd.DataFrame
    campaigns: pd.DataFrame
    product_cost: pd.DataFrame
    sales: pd.DataFrame
    opex: pd.DataFrame
    campaign_cost: pd.DataFrame
    capex: pd.DataFrame
    inventory: pd.DataFrame
    gl: pd.DataFrame
    anomalies: List[dict] = field(default_factory=list)

    def row_counts(self) -> Dict[str, int]:
        return {k: len(v) for k, v in asdict_frames(self).items()}


def asdict_frames(ds: "LabDataset") -> Dict[str, pd.DataFrame]:
    return {k: v for k, v in ds.__dict__.items() if isinstance(v, pd.DataFrame)}


def _cents(x: np.ndarray) -> np.ndarray:
    # arredondamento HALF_UP para valores não negativos (todos os componentes aqui são >= 0)
    return np.floor(np.asarray(x, dtype=float) * 100 + 0.5).astype(np.int64)


def generate(cfg: LabConfig = LabConfig()) -> LabDataset:
    if cfg.profile not in PROFILES:
        raise ValueError(f"perfil desconhecido: {cfg.profile}")
    rng = np.random.default_rng(cfg.seed)
    n_skus, n_stores = PROFILES[cfg.profile]
    periods = cfg.periods
    P = len(periods)
    per_idx = {p: i for i, p in enumerate(periods)}
    months = np.array([int(p[5:7]) for p in periods])
    years = np.array([int(p[:4]) for p in periods])
    year0 = years[0]
    anomalies: List[dict] = []

    # ---------------- dimensões ----------------
    cats = list(CATEGORIES)
    cat_of = np.array([cats[i % len(cats)] for i in range(n_skus)])
    base_price = np.array([CATEGORIES[c][0] for c in cat_of]) * rng.lognormal(0, 0.35, n_skus)
    cost_ratio = np.clip(np.array([CATEGORIES[c][1] for c in cat_of]) + rng.normal(0, 0.04, n_skus), 0.35, 0.92)
    # custo definido sobre o preço líquido (após desconto base de 3% e tributos simplificados)
    cat_tax = np.array([CATEGORIES[c][2] for c in cat_of])
    cost_ratio = cost_ratio * 0.97 * (1 - cat_tax)
    scale = n_skus / 200.0  # OPEX fixo proporcional ao porte do sortimento
    popularity = rng.lognormal(0, 0.8, n_skus)
    # ~10% dos SKUs são lançados durante o histórico; ~6% são descontinuados
    launch = np.where(rng.random(n_skus) < 0.10, rng.integers(6, P - 6, n_skus), 0)
    discont = np.where((rng.random(n_skus) < 0.06) & (launch == 0), rng.integers(12, P - 2, n_skus), P)
    products = pd.DataFrame({
        "product_key": [f"SKU{i:05d}" for i in range(n_skus)],
        "sku_name": [f"{c} modelo {i:04d}" for i, c in enumerate(cat_of)],
        "category": cat_of,
        "brand": [f"Marca {chr(65 + (i % 12))}" for i in range(n_skus)],
        "launch_period": [periods[l] for l in launch],
        "discontinued_period": [periods[d] if d < P else None for d in discont],
    })

    store_ufs = [UFS[i % len(UFS)] for i in range(n_stores)]
    stores = pd.DataFrame({
        "store_key": [f"LJ{i:03d}" for i in range(n_stores)] + ["CD-ECOM"],
        "store_name": [f"Loja {store_ufs[i]}-{i:03d}" for i in range(n_stores)] + ["CD E-commerce"],
        "uf": store_ufs + ["SP"],
        "region": [REGION[u] for u in store_ufs] + ["Sudeste"],
        "store_type": ["loja_fisica"] * n_stores + ["centro_distribuicao"],
        "size_factor": list(np.round(rng.uniform(0.6, 1.5, n_stores), 3)) + [3.2],
        "open_period": [periods[0]] * n_stores + [periods[0]],
    })
    channels = pd.DataFrame({"channel_key": list(CHANNEL_RATES),
                             "channel_name": ["Loja física", "E-commerce 1P", "Marketplace (3P externo)"]})
    cost_centers = pd.DataFrame({
        "cc_key": ["CC-LOJAS", "CC-LOG", "CC-MKT", "CC-TI", "CC-ADM"],
        "cc_name": ["Operação de lojas", "Logística/CD", "Marketing", "Tecnologia", "Administrativo"],
    })
    campaigns = pd.DataFrame([
        {"campaign_key": f"CMP-{y}-{m:02d}", "campaign_name": f"{CAMPAIGNS[m][0]} {y}",
         "period": f"{y}-{m:02d}", "extra_discount": CAMPAIGNS[m][1], "planned_uplift": CAMPAIGNS[m][2]}
        for y, m in sorted({(int(p[:4]), int(p[5:7])) for p in periods}) if m in CAMPAIGNS
    ])

    # ---------------- custo unitário vigente (SCD por janeiro) ----------------
    cost_rows = []
    unit_cost = np.zeros((n_skus, P))
    for t in range(P):
        k = years[t] - year0
        c = base_price * cost_ratio * (1 + cfg.cost_inflation) ** k
        unit_cost[:, t] = c
    if cfg.anomalies:
        # choque de custo (ex.: câmbio) em Smartphones a partir de 2026-03 — não previsto no budget
        if "2026-03" in per_idx:
            t0 = per_idx["2026-03"]
            mask = cat_of == "Smartphones"
            unit_cost[mask, t0:] *= 1.12
            anomalies.append({"id": "AN-01", "type": "cost_shock", "period_from": "2026-03",
                              "scope": "categoria Smartphones", "magnitude": "+12% custo unitário",
                              "expected_signal": "queda de margem bruta vs budget em Smartphones"})
    for i in range(n_skus):
        prev = None
        for t in range(P):
            c = round(float(unit_cost[i, t]), 2)
            if c != prev:
                cost_rows.append({"product_key": products.product_key[i], "valid_from": periods[t],
                                  "unit_cost_cents": int(round(c * 100)), "method": "custo_medio_simulado"})
                prev = c
    product_cost = pd.DataFrame(cost_rows)
    product_cost["valid_to"] = product_cost.groupby("product_key")["valid_from"].shift(-1)

    # ---------------- grade de vendas ----------------
    sel = [(s, "loja_fisica") for s in range(n_stores)] + [(n_stores, "ecommerce_1p"), (n_stores, "marketplace")]
    G = len(sel)
    sku_i = np.repeat(np.arange(n_skus), G * P)
    sc_i = np.tile(np.repeat(np.arange(G), P), n_skus)
    t_i = np.tile(np.arange(P), n_skus * G)
    store_i = np.array([sel[g][0] for g in sc_i])
    chan = np.array([sel[g][1] for g in sc_i])
    m_i = months[t_i]
    y_k = years[t_i] - year0

    size = stores.size_factor.to_numpy()[store_i]
    chan_mult = np.where(chan == "loja_fisica", 1.0, np.where(chan == "ecommerce_1p", 0.55, 0.35))
    season_strength = np.array([CATEGORIES[c][4] for c in cat_of])[sku_i]
    season = 1 + (SEASON[m_i - 1] - 1) * season_strength
    trend = (1.06) ** (t_i / 12.0)  # crescimento orgânico sintético de 6% a.a.
    camp = np.array([CAMPAIGNS.get(int(m), (None, 0.0, 0.0, 0.0))[2] for m in range(1, 13)])[m_i - 1]
    lam = 2.2 * popularity[sku_i] * size * chan_mult * season * trend * (1 + camp)
    active = (t_i >= launch[sku_i]) & (t_i < discont[sku_i])
    qty = rng.poisson(lam) * active

    stockout = np.zeros_like(qty, dtype=bool)
    if cfg.anomalies and "2026-06" in per_idx and n_stores > 1:
        stockout = (t_i == per_idx["2026-06"]) & (store_i == 1) & (cat_of[sku_i] == "TV e Vídeo")
        qty = np.where(stockout, 0, qty)
        anomalies.append({"id": "AN-02", "type": "stockout", "period_from": "2026-06",
                          "scope": f"loja {stores.store_key[1]}, categoria TV e Vídeo",
                          "magnitude": "vendas zeradas no mês", "expected_signal": "queda de volume concentrada"})

    list_price = base_price[sku_i] * (1 + cfg.price_inflation) ** y_k
    base_disc = 0.03 + np.where(chan == "marketplace", 0.02, 0.0)
    extra = np.array([CAMPAIGNS.get(int(m), (None, 0.0, 0.0, 0.0))[1] for m in range(1, 13)])[m_i - 1]
    disc_rate = base_disc + extra
    if cfg.anomalies and "2026-09" in per_idx:
        # promoção de Eletroportáteis mal precificada (desconto 25%) em set/2026
        mp = (t_i == per_idx["2026-09"]) & (cat_of[sku_i] == "Eletroportáteis")
        disc_rate = np.where(mp, 0.25, disc_rate)
        anomalies.append({"id": "AN-03", "type": "price_discount", "period_from": "2026-09",
                          "scope": "categoria Eletroportáteis", "magnitude": "desconto 25% (normal 3%)",
                          "expected_signal": "efeito preço negativo no PVM de set/2026"})

    ret_rate = np.array([CATEGORIES[c][3] for c in cat_of])[sku_i]
    returned = rng.binomial(qty, ret_rate)
    tax_rate = np.array([CATEGORIES[c][2] for c in cat_of])[sku_i]

    gross = _cents(qty * list_price)
    discount = _cents(qty * list_price * disc_rate)
    unit_net_before_tax = list_price * (1 - disc_rate)
    returns = _cents(returned * unit_net_before_tax)
    tax = _cents(np.maximum(gross - discount - returns, 0) / 100.0 * tax_rate)
    net = gross - discount - returns - tax
    cost_now = unit_cost[sku_i, t_i]
    cogs = _cents((qty - returned) * cost_now)
    rates = np.array([CHANNEL_RATES[c] for c in chan])
    pay_fee = _cents(gross / 100.0 * rates[:, 0])
    freight = _cents((gross - discount) / 100.0 * rates[:, 1])
    commission = _cents((gross - discount) / 100.0 * (rates[:, 2] + rates[:, 3]))

    sales = pd.DataFrame({
        "period": np.array(periods)[t_i],
        "product_key": products.product_key.to_numpy()[sku_i],
        "category": cat_of[sku_i],
        "store_key": stores.store_key.to_numpy()[store_i],
        "channel_key": chan,
        "qty": qty.astype(np.int64),
        "returned_qty": returned.astype(np.int64),
        "gross_cents": gross, "discount_cents": discount, "return_cents": returns,
        "tax_cents": tax, "net_cents": net, "cogs_cents": cogs,
        "freight_cents": freight, "payment_fee_cents": pay_fee, "commission_cents": commission,
        "stockout_flag": stockout.astype(np.int8),
    })
    sales = sales[(sales.qty > 0) | (sales.stockout_flag == 1)].reset_index(drop=True)
    sales["campaign_key"] = sales["period"].map(dict(zip(campaigns.period, campaigns.campaign_key)))

    # ---------------- OPEX fixo, campanhas, CAPEX/D&A ----------------
    opex_rows = []
    infl = (1 + cfg.opex_inflation) ** (years - year0)
    central = scale * (n_stores + 3) / 9.0
    for t, p in enumerate(periods):
        for s in range(n_stores):
            sf = float(stores.size_factor[s]) * scale
            opex_rows.append((p, "CC-LOJAS", "5.1.01", "Aluguel e ocupação", stores.store_key[s], "fixo", 25000 * sf * infl[t]))
            opex_rows.append((p, "CC-LOJAS", "5.1.02", "Pessoal de lojas", stores.store_key[s], "fixo", 35000 * sf * infl[t]))
        opex_rows.append((p, "CC-LOG", "5.2.01", "Operação do CD", "CD-ECOM", "fixo", 90000 * central * infl[t] * (1 + 0.15 * (months[t] in (11, 12)))))
        opex_rows.append((p, "CC-TI", "5.3.01", "Tecnologia e sistemas", None, "fixo", 60000 * central * infl[t]))
        opex_rows.append((p, "CC-ADM", "5.4.01", "Pessoal administrativo", None, "fixo", 100000 * central * infl[t]))
        opex_rows.append((p, "CC-ADM", "5.4.02", "Serviços gerais e administrativos", None, "fixo", 40000 * central * infl[t]))
        opex_rows.append((p, "CC-MKT", "5.5.01", "Marketing institucional", None, "fixo", 40000 * central * infl[t]))
    opex = pd.DataFrame(opex_rows, columns=["period", "cc_key", "account_code", "account_name", "store_key", "nature", "amount"])
    opex["amount_cents"] = _cents(opex.pop("amount").to_numpy())
    if cfg.anomalies and "2026-09" in per_idx:
        over = int(round(250000 * central)) * 100
        opex.loc[(opex.period == "2026-09") & (opex.account_code == "5.5.01"), "amount_cents"] += over
        anomalies.append({"id": "AN-04", "type": "opex_overspend", "period_from": "2026-09",
                          "scope": "CC-MKT, conta 5.5.01", "magnitude": f"+R$ {over / 100:,.2f}",
                          "expected_signal": "desvio desfavorável material de OPEX em set/2026"})

    cc_rows = []
    for _, c in campaigns.iterrows():
        m = int(c.period[5:7])
        media = CAMPAIGNS[m][3] * (n_stores + 3) * scale * (1 + cfg.opex_inflation) ** (int(c.period[:4]) - year0)
        cc_rows.append({"campaign_key": c.campaign_key, "period": c.period, "channel_key": "todos",
                        "media_cents": int(round(media * 100)), "incremental_cost_cents": int(round(media * 0.15 * 100))})
    campaign_cost = pd.DataFrame(cc_rows)

    capex_rows = []
    for s in range(n_stores):
        capex_rows.append({"asset_id": f"CAPEX-LJ{s:03d}", "period": periods[0], "description": "Reforma e equipamentos de loja",
                           "amount_cents": int(round(900000 * float(stores.size_factor[s]) * scale * 100)), "useful_life_months": 120})
    capex_rows.append({"asset_id": "CAPEX-TI-01", "period": periods[0], "description": "Plataforma de e-commerce",
                       "amount_cents": int(round(2400000 * central * 100)), "useful_life_months": 60})
    if "2025-06" in per_idx:
        capex_rows.append({"asset_id": "CAPEX-CD-02", "period": "2025-06", "description": "Automação do CD",
                           "amount_cents": int(round(3600000 * central * 100)), "useful_life_months": 96})
    capex = pd.DataFrame(capex_rows)

    # ---------------- estoque (roll-forward por SKU, todas as lojas) ----------------
    units_out = sales.assign(net_units=sales.qty - sales.returned_qty).groupby(["product_key", "period"])["net_units"].sum()
    inv_rows = []
    for i, pk in enumerate(products.product_key):
        on_hand = 0
        for t, p in enumerate(periods):
            out_u = int(units_out.get((pk, p), 0))
            nxt = int(units_out.get((pk, periods[t + 1]), out_u)) if t + 1 < P else out_u
            target = int(round(1.5 * nxt))
            purchases = max(0, target + out_u - on_hand) if t < discont[i] - 1 else 0
            shrink = int(rng.binomial(max(on_hand, 0), 0.002)) if on_hand > 0 else 0
            closing = on_hand + purchases - out_u - shrink
            if closing < 0:  # nunca negativo: compra emergencial
                purchases += -closing
                closing = 0
            c = int(round(unit_cost[i, t] * 100))
            inv_rows.append((p, pk, on_hand, purchases, out_u, shrink, closing, closing * c, c))
            on_hand = closing
    inventory = pd.DataFrame(inv_rows, columns=["period", "product_key", "opening_qty", "purchases_qty", "sold_net_qty",
                                                "shrinkage_qty", "closing_qty", "closing_cost_cents", "unit_cost_cents"])

    gl = build_gl(sales, opex, campaign_cost, capex, periods)
    if cfg.anomalies and "2026-08" in per_idx:
        # lançamento de receita duplicado no GL de ago/2026 (o subledger de vendas está correto)
        # duplica o lançamento INTEIRO (continua balanceado: o erro só aparece na conciliação com o subledger)
        dup = gl[(gl.period == "2026-08") & (gl.entry_type == "receita")].copy()
        dup["entry_id"] = dup["entry_id"] + "-DUP"
        gl = pd.concat([gl, dup], ignore_index=True)
        anomalies.append({"id": "AN-05", "type": "gl_duplicate", "period_from": "2026-08",
                          "scope": "GL, lançamento de receita (entry GL-2026-08-REC)",
                          "magnitude": f"receita bruta R$ {dup.credit_cents.sum() / 100:,.2f} a mais no GL",
                          "expected_signal": "reconciliação vendas × GL falha (crítica) em ago/2026"})

    return LabDataset(cfg, products, stores, channels, cost_centers, campaigns, product_cost, sales, opex,
                      campaign_cost, capex, inventory, gl, anomalies)


def depreciation_schedule(capex: pd.DataFrame, periods: List[str]) -> pd.DataFrame:
    """D&A linear mensal por ativo a partir do mês de entrada; resíduo de centavos no último mês."""
    rows = []
    idx = {p: i for i, p in enumerate(periods)}
    for _, a in capex.iterrows():
        n = int(a.useful_life_months)
        monthly = int(a.amount_cents) // n
        start = idx.get(a.period, 0)
        for t in range(start, len(periods)):
            k = t - start
            if k >= n:
                break
            amt = monthly if k < n - 1 else int(a.amount_cents) - monthly * (n - 1)
            rows.append({"period": periods[t], "asset_id": a.asset_id, "da_cents": amt})
    return pd.DataFrame(rows, columns=["period", "asset_id", "da_cents"])


def build_gl(sales: pd.DataFrame, opex: pd.DataFrame, campaign_cost: pd.DataFrame,
             capex: pd.DataFrame, periods: List[str]) -> pd.DataFrame:
    """Razão gerencial sintético em partidas dobradas, mensal, a partir dos subledgers.

    Cada lançamento tem débito = crédito. Contas de resultado usam o plano de contas
    da DRE (dim_account); contrapartidas patrimoniais são simplificadas.
    """
    s = sales.groupby("period")[["gross_cents", "discount_cents", "return_cents", "tax_cents", "net_cents",
                                 "cogs_cents", "freight_cents", "payment_fee_cents", "commission_cents"]].sum()
    o = opex.groupby(["period", "account_code"])["amount_cents"].sum()
    cm = campaign_cost.groupby("period")[["media_cents", "incremental_cost_cents"]].sum()
    da = depreciation_schedule(capex, periods).groupby("period")["da_cents"].sum()
    rows = []

    def entry(p, eid, etype, lines):
        assert sum(d for _, d, _ in lines) == sum(c for _, _, c in lines), eid
        for n, (acct, d, c) in enumerate(lines, 1):
            rows.append({"entry_id": eid, "line_no": n, "period": p, "account_code": acct,
                         "debit_cents": int(d), "credit_cents": int(c), "entry_type": etype})

    for p in periods:
        if p in s.index:
            r = s.loc[p]
            entry(p, f"GL-{p}-REC", "receita", [
                ("1.1.02", int(r.net_cents), 0),            # clientes/recebíveis (líquido)
                ("3.1.02", int(r.discount_cents), 0),       # descontos concedidos
                ("3.1.03", int(r.return_cents), 0),         # devoluções
                ("3.1.04", int(r.tax_cents), 0),            # tributos sobre vendas
                ("3.1.01", 0, int(r.gross_cents)),          # receita bruta
            ])
            # o recebível é registrado pelo líquido + tributos a recolher saem do passivo
            entry(p, f"GL-{p}-TRIB", "tributos", [("1.1.02", int(r.tax_cents), 0), ("2.1.03", 0, int(r.tax_cents))])
            entry(p, f"GL-{p}-CMV", "cmv", [("3.2.01", int(r.cogs_cents), 0), ("1.1.04", 0, int(r.cogs_cents))])
            var = [("3.3.01", int(r.freight_cents), 0), ("3.3.02", int(r.payment_fee_cents), 0),
                   ("3.3.03", int(r.commission_cents), 0)]
            tot = sum(v[1] for v in var)
            entry(p, f"GL-{p}-VAR", "despesa_variavel", var + [("2.1.01", 0, tot)])
        fixed = [(acct, int(v), 0) for (pp, acct), v in o.items() if pp == p]
        if p in cm.index:
            fixed.append(("5.5.02", int(cm.loc[p].media_cents + cm.loc[p].incremental_cost_cents), 0))
        if fixed:
            entry(p, f"GL-{p}-OPEX", "opex", fixed + [("2.1.02", 0, sum(f[1] for f in fixed))])
        if p in da.index:
            entry(p, f"GL-{p}-DA", "depreciacao", [("6.1.01", int(da.loc[p]), 0), ("1.2.09", 0, int(da.loc[p]))])
    return pd.DataFrame(rows)


def data_card(ds: LabDataset) -> dict:
    return {
        "case_id": "lab_omni_brl",
        "origin": "synthetic",
        "generator_version": GENERATOR_VERSION,
        "config": asdict(ds.config),
        "periods": [ds.config.periods[0], ds.config.periods[-1]],
        "currency": "BRL",
        "row_counts": ds.row_counts(),
        "grain_sales": "mês × SKU × loja × canal",
        "anomalies_injected": ds.anomalies,
        "disclaimer": "Empresa fictícia. Nenhum valor representa empresa real; não usar como evidência de resultado empresarial.",
    }
