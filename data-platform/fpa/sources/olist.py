"""
Caso B — Olist Brazilian E-Commerce (dados públicos reais, BRL, 2016–2018).

Fonte: https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce (licença
CC BY-NC-SA 4.0, conferida nos metadados do Kaggle no download). Os CSVs NÃO são
redistribuídos no Git (datasets/raw/fpa/olist/ é ignorado).

Regras (spec §2.2):
- grão do item = order_id + order_item_id; cada linha de item é 1 unidade (inferência
  documentada: o dataset numera unidades em order_item_id, não traz quantidade);
- pagamentos têm grão próprio: agregados por order_id ANTES de qualquer cruzamento;
  nunca repetidos por item. Rateio item a item só com a política explícita
  `allocate_payments` (pro rata de price+freight, maior resto, soma exata);
- price/freight_value são valores informados no marketplace — não são custo do produto
  nem despesa de frete de empresa alguma; GMV ≠ receita líquida da Olist;
- status agrupado (entregue, cancelado, em trânsito, indisponível, outros); cancelado não
  implica estorno comprovado; data de entrega nunca é feature no momento da compra;
- atribuição temporal padrão = mês da compra (order_purchase_timestamp).
"""
from __future__ import annotations

import os
import subprocess
import zipfile
from pathlib import Path
from typing import Dict, Optional

import numpy as np
import pandas as pd

from .fetch import SourceManifest, sha256_file, utc_now

DATASET = "olistbr/brazilian-ecommerce"
LICENSE = "CC BY-NC-SA 4.0 (Kaggle olistbr/brazilian-ecommerce)"
REQUIRED = {
    "olist_orders_dataset.csv": ["order_id", "customer_id", "order_status", "order_purchase_timestamp",
                                 "order_approved_at", "order_delivered_carrier_date",
                                 "order_delivered_customer_date", "order_estimated_delivery_date"],
    "olist_order_items_dataset.csv": ["order_id", "order_item_id", "product_id", "seller_id",
                                      "shipping_limit_date", "price", "freight_value"],
    "olist_order_payments_dataset.csv": ["order_id", "payment_sequential", "payment_type",
                                         "payment_installments", "payment_value"],
    "olist_customers_dataset.csv": ["customer_id", "customer_unique_id", "customer_zip_code_prefix",
                                    "customer_city", "customer_state"],
    "olist_products_dataset.csv": ["product_id", "product_category_name"],
    "olist_sellers_dataset.csv": ["seller_id", "seller_zip_code_prefix", "seller_city", "seller_state"],
    "product_category_name_translation.csv": ["product_category_name", "product_category_name_english"],
}
STATUS_GROUP = {
    "delivered": "entregue", "canceled": "cancelado", "unavailable": "indisponivel",
    "shipped": "em_transito", "invoiced": "em_transito", "processing": "em_transito",
    "approved": "em_transito", "created": "em_transito",
}


def raw_dir(root: Path) -> Path:
    return root / "datasets" / "raw" / "fpa" / "olist"


def _kaggle_env() -> Dict[str, str]:
    """Ambiente para a CLI oficial do Kaggle a partir da credencial já configurada pelo usuário."""
    env = dict(os.environ)
    home = Path(os.environ.get("USERPROFILE") or Path.home())
    tok = home / ".kaggle" / "access_token"
    if "KAGGLE_API_TOKEN" not in env and tok.exists():
        env["KAGGLE_API_TOKEN"] = tok.read_text(encoding="utf-8").strip()
    # a CLI 1.7 exige um usuário no config mesmo quando a autenticação é por token
    env.setdefault("KAGGLE_USERNAME", "token-auth")
    env.setdefault("KAGGLE_KEY", "unused")
    return env


def fetch(root: Path, kaggle_exe: str = "kaggle") -> SourceManifest:
    """Download pela CLI oficial (termos aceitos pelo usuário na conta Kaggle dele)."""
    out = raw_dir(root)
    out.mkdir(parents=True, exist_ok=True)
    env = _kaggle_env()
    if "KAGGLE_API_TOKEN" not in env and not (Path.home() / ".kaggle" / "kaggle.json").exists():
        m = SourceManifest("olist_brl", "olist_brazilian_ecommerce", f"https://www.kaggle.com/datasets/{DATASET}",
                           LICENSE, "unavailable", utc_now(), notes="sem credencial Kaggle: usar import_manual()")
        m.write(out / "manifest.json")
        return m
    subprocess.run([kaggle_exe, "datasets", "download", DATASET, "-p", str(out)], check=True, env=env,
                   capture_output=True, timeout=900)
    subprocess.run([kaggle_exe, "datasets", "metadata", DATASET, "-p", str(out)], check=False, env=env,
                   capture_output=True, timeout=120)
    return write_manifest(root, out / "brazilian-ecommerce.zip", "downloaded")


def write_manifest(root: Path, zip_path: Path, status: str) -> SourceManifest:
    files = {zip_path.name: {"sha256": sha256_file(zip_path), "bytes": zip_path.stat().st_size}}
    license_found = LICENSE
    meta = zip_path.parent / "dataset-metadata.json"
    if meta.exists():
        import json
        lic = json.loads(meta.read_text(encoding="utf-8")).get("licenses") or []
        if lic:
            license_found = f"{lic[0].get('name')} (metadados Kaggle)"
    m = SourceManifest("olist_brl", "olist_brazilian_ecommerce", f"https://www.kaggle.com/datasets/{DATASET}",
                       license_found, status, utc_now(), period="2016-09 a 2018-10 (compras)", currency="BRL",
                       version="versão corrente do Kaggle na data", files=files,
                       notes="CSVs originais; não redistribuídos no Git.")
    m.write(raw_dir(root) / "manifest.json")
    return m


def import_manual(root: Path, src: Path) -> SourceManifest:
    """Fallback: ZIP baixado manualmente pelo usuário (sem credencial na máquina)."""
    dst = raw_dir(root) / "brazilian-ecommerce.zip"
    dst.parent.mkdir(parents=True, exist_ok=True)
    if src.resolve() != dst.resolve():
        import shutil
        shutil.copyfile(src, dst)
    return write_manifest(root, dst, "manual_import")


def load(source: Path) -> Dict[str, pd.DataFrame]:
    """Lê os CSVs de um ZIP ou pasta e valida o schema efetivo (colunas obrigatórias)."""
    tables = {}
    if source.suffix == ".zip":
        with zipfile.ZipFile(source) as zf:
            for name in REQUIRED:
                with zf.open(name) as fh:
                    tables[name] = pd.read_csv(fh, encoding="utf-8-sig", dtype=str)
    else:
        for name in REQUIRED:
            tables[name] = pd.read_csv(source / name, encoding="utf-8-sig", dtype=str)
    for name, cols in REQUIRED.items():
        missing = set(cols) - set(tables[name].columns)
        if missing:
            raise ValueError(f"schema Olist divergente em {name}: faltam {sorted(missing)}")
    return tables


def _cents(s: pd.Series) -> pd.Series:
    from decimal import ROUND_HALF_UP, Decimal
    return s.map(lambda v: None if pd.isna(v) else int((Decimal(v) * 100).quantize(Decimal("1"), ROUND_HALF_UP))).astype("Int64")


def build(t: Dict[str, pd.DataFrame]) -> Dict[str, object]:
    orders = t["olist_orders_dataset.csv"].copy()
    items = t["olist_order_items_dataset.csv"].copy()
    pays = t["olist_order_payments_dataset.csv"].copy()
    cust = t["olist_customers_dataset.csv"]
    prods = t["olist_products_dataset.csv"]
    tr = t["product_category_name_translation.csv"]
    loss = {"orders_in": len(orders), "items_in": len(items), "payments_in": len(pays)}

    orders["status_group"] = orders.order_status.map(STATUS_GROUP).fillna("outros")
    orders["purchase_period"] = orders.order_purchase_timestamp.str[:7]
    orders = orders.merge(cust[["customer_id", "customer_unique_id", "customer_state"]], on="customer_id", how="left")
    for c in ("order_purchase_timestamp", "order_delivered_customer_date", "order_estimated_delivery_date"):
        orders[c + "_dt"] = pd.to_datetime(orders[c], errors="coerce")
    orders["lead_time_days"] = (orders.order_delivered_customer_date_dt - orders.order_purchase_timestamp_dt).dt.total_seconds() / 86400
    orders.loc[orders.status_group != "entregue", "lead_time_days"] = np.nan

    items["order_item_id"] = items.order_item_id.astype(int)
    items["price_cents"] = _cents(items.price)
    items["freight_cents"] = _cents(items.freight_value)
    prods = prods.merge(tr, on="product_category_name", how="left")
    prods["category"] = prods.product_category_name_english.fillna(prods.product_category_name).fillna("sem_categoria")
    items = items.merge(prods[["product_id", "category"]], on="product_id", how="left")
    items["category"] = items.category.fillna("sem_categoria")
    items = items.merge(orders[["order_id", "purchase_period", "status_group", "customer_state"]], on="order_id", how="left")
    items["qty"] = 1  # 1 linha de item = 1 unidade (documentado)

    pays["payment_cents"] = _cents(pays.payment_value)
    pays["payment_installments"] = pd.to_numeric(pays.payment_installments, errors="coerce")
    pay_order = pays.groupby("order_id").agg(payment_cents=("payment_cents", "sum"),
                                             payment_lines=("payment_sequential", "count"),
                                             payment_types=("payment_type", lambda s: ",".join(sorted(set(s))))).reset_index()
    loss.update({"orders_out": len(orders), "items_out": len(items), "payment_orders_out": len(pay_order)})
    return {"orders": orders, "items": items, "payments": pays, "payments_by_order": pay_order, "etl_counts": loss}


def allocate_payments(items: pd.DataFrame, pay_order: pd.DataFrame) -> pd.DataFrame:
    """Política explícita: rateio do pagamento do pedido aos itens, pro rata de price+freight,
    método do maior resto — soma por pedido = pagamento do pedido exatamente."""
    it = items[["order_id", "order_item_id", "price_cents", "freight_cents"]].copy()
    it["w"] = (it.price_cents + it.freight_cents).astype("int64")
    it = it.merge(pay_order[["order_id", "payment_cents"]], on="order_id", how="inner")
    out = []
    for oid, g in it.groupby("order_id", sort=False):
        total = int(g.payment_cents.iloc[0])
        w = g.w.to_numpy(dtype=float)
        if w.sum() <= 0:
            w = np.ones(len(g))
        raw = w / w.sum() * total
        base = np.floor(raw).astype(np.int64)
        rest = total - int(base.sum())
        order = np.argsort(-(raw - base), kind="stable")[:rest]
        base[order] += 1
        out.append(pd.DataFrame({"order_id": oid, "order_item_id": g.order_item_id.to_numpy(), "allocated_payment_cents": base}))
    return pd.concat(out, ignore_index=True) if out else pd.DataFrame(columns=["order_id", "order_item_id", "allocated_payment_cents"])


def monthly_metrics(b: Dict[str, object]) -> pd.DataFrame:
    """Métricas por mês de compra (entregues), com flag de mês incompleto."""
    o, it, po = b["orders"], b["items"], b["payments_by_order"]
    deliv = it[it.status_group == "entregue"]
    m = deliv.groupby("purchase_period").agg(items=("qty", "sum"), gmv_cents=("price_cents", "sum"),
                                             freight_cents=("freight_cents", "sum"), orders=("order_id", "nunique"),
                                             sellers=("seller_id", "nunique")).reset_index()
    st = o.groupby(["purchase_period", "status_group"]).size().unstack(fill_value=0)
    m = m.merge(st.add_prefix("orders_").reset_index(), on="purchase_period", how="right").fillna(0)
    paid = po.merge(o[["order_id", "purchase_period", "status_group"]], on="order_id")
    paid = paid[paid.status_group == "entregue"].groupby("purchase_period")["payment_cents"].sum()
    m["paid_cents"] = m.purchase_period.map(paid).fillna(0).astype("int64")
    lead = o.groupby("purchase_period")["lead_time_days"].median()
    m["lead_time_median_days"] = m.purchase_period.map(lead)
    m["ticket_cents"] = np.where(m.orders > 0, (m.gmv_cents / m.orders.replace(0, np.nan)).round(), np.nan)
    m["items_per_order"] = (m["items"] / m.orders.replace(0, np.nan)).round(4)
    tot = o.groupby("purchase_period").size()
    m["cancel_share"] = m.purchase_period.map((st.get("cancelado", 0) / tot).round(6))
    # mês incompleto = menos de 80% dos dias do mês com alguma compra registrada (cobertura do
    # dado, não volume: jan/2017 tem pouco volume por ser rampa, mas está completo)
    days = o.assign(d=o.order_purchase_timestamp.str[:10]).groupby("purchase_period")["d"].nunique()
    dim = pd.Series({p: pd.Period(p, freq="M").days_in_month for p in days.index})
    m["incomplete_month"] = m.purchase_period.map(days < 0.8 * dim)
    m["days_with_orders"] = m.purchase_period.map(days)
    for c in ("items", "gmv_cents", "freight_cents", "orders", "sellers"):
        m[c] = m[c].astype("int64")
    return m.sort_values("purchase_period").reset_index(drop=True)


def fixture_tables() -> Dict[str, pd.DataFrame]:
    """Fixture mínima com o schema real (3 pedidos) para CI offline — rotulada como fixture."""
    return {
        "olist_orders_dataset.csv": pd.DataFrame({
            "order_id": ["o1", "o2", "o3"], "customer_id": ["c1", "c2", "c3"],
            "order_status": ["delivered", "canceled", "delivered"],
            "order_purchase_timestamp": ["2017-01-05 10:00:00", "2017-01-07 11:00:00", "2017-02-02 09:00:00"],
            "order_approved_at": ["2017-01-05 10:10:00", None, "2017-02-02 09:05:00"],
            "order_delivered_carrier_date": ["2017-01-06 10:00:00", None, "2017-02-03 10:00:00"],
            "order_delivered_customer_date": ["2017-01-10 10:00:00", None, "2017-02-08 09:00:00"],
            "order_estimated_delivery_date": ["2017-01-20 00:00:00", "2017-01-25 00:00:00", "2017-02-20 00:00:00"]}),
        "olist_order_items_dataset.csv": pd.DataFrame({
            "order_id": ["o1", "o1", "o2", "o3"], "order_item_id": ["1", "2", "1", "1"],
            "product_id": ["p1", "p2", "p1", "p1"], "seller_id": ["s1", "s1", "s2", "s1"],
            "shipping_limit_date": ["2017-01-08 00:00:00"] * 4,
            "price": ["10.00", "20.00", "15.50", "11.00"], "freight_value": ["1.00", "2.00", "3.00", "1.50"]}),
        "olist_order_payments_dataset.csv": pd.DataFrame({
            "order_id": ["o1", "o1", "o2", "o3"], "payment_sequential": ["1", "2", "1", "1"],
            "payment_type": ["credit_card", "voucher", "boleto", "credit_card"], "payment_installments": ["2", "1", "1", "1"],
            "payment_value": ["25.00", "8.01", "18.50", "12.50"]}),
        "olist_customers_dataset.csv": pd.DataFrame({
            "customer_id": ["c1", "c2", "c3"], "customer_unique_id": ["u1", "u2", "u1"],
            "customer_zip_code_prefix": ["01000"] * 3, "customer_city": ["sao paulo"] * 3, "customer_state": ["SP", "RJ", "SP"]}),
        "olist_products_dataset.csv": pd.DataFrame({"product_id": ["p1", "p2"], "product_category_name": ["perfumaria", None]}),
        "olist_sellers_dataset.csv": pd.DataFrame({"seller_id": ["s1", "s2"], "seller_zip_code_prefix": ["13000", "20000"],
                                                   "seller_city": ["campinas", "rio"], "seller_state": ["SP", "RJ"]}),
        "product_category_name_translation.csv": pd.DataFrame({"product_category_name": ["perfumaria"],
                                                               "product_category_name_english": ["perfumery"]}),
    }
