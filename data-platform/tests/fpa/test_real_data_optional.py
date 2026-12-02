"""Testes contra os dados reais baixados localmente (pulados no CI quando os arquivos não existem).

Não há fixture aqui: se o dado real não estiver presente, o teste é SKIP explícito —
nunca substituído silenciosamente por sintético.
"""
from pathlib import Path

import pytest

DP = Path(__file__).resolve().parents[2]
UCI_DB = DP / "warehouse" / "retentiq.db"
OLIST_ZIP = DP / "datasets" / "raw" / "fpa" / "olist" / "brazilian-ecommerce.zip"
CVM_DIR = DP / "datasets" / "raw" / "fpa" / "cvm"


@pytest.mark.skipif(not UCI_DB.exists(), reason="warehouse UCI legado ausente (rode o ETL)")
def test_uci_reconciles_with_documented_baseline():
    from fpa.sources import uci
    rec = uci.reconcile(uci.load(UCI_DB))
    assert rec["rows_match"]
    assert abs(rec["diff_gross_cents"]) <= 100 and abs(rec["diff_net_cents"]) <= 100


@pytest.mark.skipif(not OLIST_ZIP.exists(), reason="Olist real não baixado (fpa fetch --source olist)")
def test_olist_real_grains_and_payment_reconciliation():
    from fpa.closing import olist_reconciliation
    from fpa.sources import olist
    b = olist.build(olist.load(OLIST_ZIP))
    assert b["etl_counts"]["orders_in"] == b["etl_counts"]["orders_out"] == 99441
    assert b["etl_counts"]["items_in"] == 112650
    rec = olist_reconciliation(b["items"], b["payments"], b["orders"])
    crit = [c for c in rec["checks"] if c["severity"] == "critical"]
    assert all(c["status"] == "pass" for c in crit)
    a = olist.allocate_payments(b["items"], b["payments_by_order"])
    assert int(a.allocated_payment_cents.sum()) == int(
        b["payments_by_order"][b["payments_by_order"].order_id.isin(b["items"].order_id)].payment_cents.sum())


@pytest.mark.skipif(not (CVM_DIR / "manifest.json").exists(), reason="CVM não baixada (fpa fetch --source cvm)")
def test_cvm_quarters_sum_to_annual_for_magalu():
    import pandas as pd
    from fpa.sources import cvm
    ents = cvm.resolve_entities(CVM_DIR / "cad_cia_aberta.csv")
    mglu = [e for e in ents if e.ticker == "MGLU"][0]
    assert mglu.cnpj == "47.960.950/0001-21"
    df = pd.concat([cvm.parse_zip(z, z.name[:3].upper(), [mglu.cd_cvm]) for z in sorted(CVM_DIR.glob("*_cia_aberta_202[2-5].zip"))])
    q = cvm.quarterly_flows(df)
    a = cvm.annual_dre(df)
    for fy in (2023, 2024):
        qs = q[(q.account_code == "3.01") & (q.fy == fy)]
        assert len(qs) == 4
        assert int(qs.value_cents.sum()) == int(a[(a.fy == fy) & (a.account_code == "3.01")].value_cents.iloc[0])
