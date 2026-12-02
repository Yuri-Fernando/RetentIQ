"""Adaptadores (Olist, CVM, laboratório) e segurança de ingestão — tudo offline com fixtures."""
import io
import zipfile

import pandas as pd
import pytest

from fpa.sources import cvm, olist
from fpa.sources import synthetic_retail as sr
from fpa.sources.fetch import FetchError, check_url, safe_extract


# ---------------- segurança de ingestão ----------------

def test_zip_traversal_and_absolute_paths_rejected(tmp_path):
    for bad in ("../evil.txt", "/abs.txt", "C:/win.txt", "a/../../b.txt"):
        z = tmp_path / "bad.zip"
        with zipfile.ZipFile(z, "w") as zf:
            zf.writestr(bad, "x")
        with pytest.raises(FetchError):
            safe_extract(z, tmp_path / "out")
    assert not (tmp_path / "evil.txt").exists()


def test_safe_extract_ok(tmp_path):
    z = tmp_path / "ok.zip"
    with zipfile.ZipFile(z, "w") as zf:
        zf.writestr("sub/data.csv", "a,b\n1,2\n")
    files = safe_extract(z, tmp_path / "out")
    assert files[0].read_text() == "a,b\n1,2\n"


def test_url_allowlist():
    check_url("https://dados.cvm.gov.br/dados/x.zip")
    for bad in ("http://dados.cvm.gov.br/x", "https://evil.example.com/x", "file:///etc/passwd"):
        with pytest.raises(FetchError):
            check_url(bad)


# ---------------- Olist ----------------

def test_olist_payments_aggregated_and_never_repeated_per_item():
    b = olist.build(olist.fixture_tables())
    po = b["payments_by_order"].set_index("order_id")
    assert po.loc["o1", "payment_cents"] == 2500 + 801 and po.loc["o1", "payment_lines"] == 2
    assert not b["payments_by_order"].order_id.duplicated().any()
    # o1 tem 2 itens: o valor pago NÃO aparece duplicado ao juntar com itens
    assert b["items"].groupby("order_id").size()["o1"] == 2
    assert "payment_cents" not in b["items"].columns


def test_olist_payment_allocation_is_exact_largest_remainder():
    b = olist.build(olist.fixture_tables())
    a = olist.allocate_payments(b["items"], b["payments_by_order"])
    got = a.groupby("order_id").allocated_payment_cents.sum()
    exp = b["payments_by_order"].set_index("order_id").payment_cents
    assert (got == exp.reindex(got.index)).all()
    # o1: pesos (1000+100)=1100 e (2000+200)=2200 → 3301 × 1/3 = 1100,33 e 2200,67
    o1 = a[a.order_id == "o1"].sort_values("order_item_id").allocated_payment_cents.tolist()
    assert o1 == [1100, 2201]


def test_olist_status_groups_and_lead_time_only_for_delivered():
    b = olist.build(olist.fixture_tables())
    o = b["orders"].set_index("order_id")
    assert o.loc["o2", "status_group"] == "cancelado"
    assert pd.isna(o.loc["o2", "lead_time_days"]) and o.loc["o1", "lead_time_days"] == pytest.approx(5.0)
    assert b["items"].qty.eq(1).all()
    cat = b["items"].set_index(["order_id", "order_item_id"]).category
    assert cat[("o1", 1)] == "perfumery" and cat[("o1", 2)] == "sem_categoria"


def test_olist_schema_drift_is_detected(tmp_path):
    t = olist.fixture_tables()
    t["olist_order_items_dataset.csv"] = t["olist_order_items_dataset.csv"].drop(columns=["freight_value"])
    for name, df in t.items():
        df.to_csv(tmp_path / name, index=False)
    with pytest.raises(ValueError, match="freight_value"):
        olist.load(tmp_path)


def test_olist_real_mode_never_falls_back_to_fixture(tmp_path, monkeypatch):
    import sqlite3
    from fpa import pipeline_real, warehouse as wh
    monkeypatch.setattr(pipeline_real, "DP", tmp_path)
    con = wh.connect(tmp_path / "x.db")
    with pytest.raises(FileNotFoundError, match="fixture"):
        pipeline_real.build_olist(con, fixture=False)
    assert con.execute("SELECT COUNT(*) FROM fpa_run WHERE case_id='olist_brl'").fetchone()[0] == 0
    con.close()


# ---------------- CVM ----------------

HDR = "CNPJ_CIA;DT_REFER;VERSAO;DENOM_CIA;CD_CVM;GRUPO_DFP;MOEDA;ESCALA_MOEDA;ORDEM_EXERC;DT_INI_EXERC;DT_FIM_EXERC;CD_CONTA;DS_CONTA;VL_CONTA;ST_CONTA_FIXA"


def _row(dt_refer, ver, ini, fim, conta, nome, val, ordem="ÚLTIMO"):
    return f"11.111.111/0001-11;{dt_refer};{ver};CIA TESTE SA;001234;DF Consolidado - DRE;REAL;MIL;{ordem};{ini};{fim};{conta};{nome};{val};S"


def _zip(path, prefix, year, files):
    with zipfile.ZipFile(path, "w") as zf:
        for name, lines in files.items():
            zf.writestr(f"{prefix}_cia_aberta_{name}_{year}.csv" if name else f"{prefix}_cia_aberta_{year}.csv",
                        ("\n".join(lines) + "\n").encode("latin-1"))


def test_cvm_scale_versions_and_quarter_derivation(tmp_path):
    y = 2024
    itr = {"DRE_con": [HDR,
                       _row("2024-03-31", 1, "2024-01-01", "2024-03-31", "3.01", "Receita", "100"),
                       _row("2024-06-30", 1, "2024-04-01", "2024-06-30", "3.01", "Receita", "110"),
                       _row("2024-06-30", 1, "2024-01-01", "2024-06-30", "3.01", "Receita", "210"),
                       _row("2024-09-30", 1, "2024-07-01", "2024-09-30", "3.01", "Receita", "999"),   # versão 1 errada
                       _row("2024-09-30", 2, "2024-07-01", "2024-09-30", "3.01", "Receita", "120"),   # reapresentação
                       _row("2024-09-30", 2, "2024-01-01", "2024-09-30", "3.01", "Receita", "330"),
                       _row("2024-09-30", 2, "2023-07-01", "2023-09-30", "3.01", "Receita", "90", ordem="PENÚLTIMO")],
           "BPA_con": [HDR, _row("2024-09-30", 2, "", "2024-09-30", "1", "Ativo", "5000")],
           "": ["CNPJ_CIA;DT_REFER;VERSAO;DT_RECEB", "11.111.111/0001-11;2024-03-31;1;2024-05-10",
                "11.111.111/0001-11;2024-06-30;1;2024-08-10", "11.111.111/0001-11;2024-09-30;1;2024-11-10",
                "11.111.111/0001-11;2024-09-30;2;2024-12-01"]}
    dfp = {"DRE_con": [HDR, _row("2024-12-31", 1, "2024-01-01", "2024-12-31", "3.01", "Receita", "480")],
           "": ["CNPJ_CIA;DT_REFER;VERSAO;DT_RECEB", "11.111.111/0001-11;2024-12-31;1;2025-03-01"]}
    zi, zd = tmp_path / f"itr_cia_aberta_{y}.zip", tmp_path / f"dfp_cia_aberta_{y}.zip"
    _zip(zi, "itr", y, itr)
    _zip(zd, "dfp", y, dfp)
    df = pd.concat([cvm.parse_zip(zi, "ITR", [1234]), cvm.parse_zip(zd, "DFP", [1234])], ignore_index=True)
    assert set(df.scale_original) == {"MIL"}
    assert df[(df.account_code == "3.01") & (df.dt_fim == "2024-03-31")].value_cents.iloc[0] == 100 * 1000 * 100
    assert "PENÚLTIMO" not in set(df.get("ORDEM_EXERC", []))  # só exercício corrente
    # as-of antes da reapresentação usa a versão 1
    asof = cvm.latest_versions(df, as_of="2024-11-15")
    q3v = asof[(asof.dt_refer == "2024-09-30") & (asof.dt_ini == "2024-07-01")].value_cents.iloc[0]
    assert q3v == 999 * 1000 * 100
    q = cvm.quarterly_flows(df).set_index("quarter")
    assert q.loc[3, "value_cents"] == 120 * 100000 and q.loc[3, "derivation"] == "itr_3m"
    assert q.loc[4, "value_cents"] == (480 - 330) * 100000 and q.loc[4, "derivation"] == "dfp_minus_9m"
    assert q.value_cents.sum() == 480 * 100000          # soma dos trimestres = anual
    assert "BPA" not in set(cvm.quarterly_flows(df).statement)  # balanço nunca é subtraído


def test_cvm_unknown_scale_fails(tmp_path):
    zi = tmp_path / "itr_cia_aberta_2024.zip"
    _zip(zi, "itr", 2024, {"DRE_con": [HDR, _row("2024-03-31", 1, "2024-01-01", "2024-03-31", "3.01", "R", "1").replace(";MIL;", ";BILHAO;")]})
    with pytest.raises(ValueError, match="ESCALA"):
        cvm.parse_zip(zi, "ITR", [1234])


def test_cvm_entity_resolution_rejects_ambiguity(tmp_path):
    cad = tmp_path / "cad.csv"
    cad.write_text("CNPJ_CIA;DENOM_SOCIAL;CD_CVM;SIT\n1;LOJA ALFA SA;1;ATIVO\n2;LOJA ALFA BETA SA;2;ATIVO\n3;OUTRA SA;3;CANCELADA\n",
                   encoding="latin-1")
    with pytest.raises(ValueError, match="2 companhias"):
        cvm.resolve_entities(cad, {"X": "LOJA ALFA"})
    assert cvm.resolve_entities(cad, {"Y": "ALFA BETA"})[0].cd_cvm == 2


# ---------------- laboratório ----------------

def test_lab_generator_is_deterministic_and_identities_hold():
    a = sr.generate(sr.LabConfig(profile="small", seed=7))
    b = sr.generate(sr.LabConfig(profile="small", seed=7))
    assert a.sales.equals(b.sales) and a.gl.equals(b.gl)
    s = a.sales
    assert ((s.gross_cents - s.discount_cents - s.return_cents - s.tax_cents) == s.net_cents).all()
    assert (s.returned_qty <= s.qty).all()
    bal = a.gl.groupby("entry_id")[["debit_cents", "credit_cents"]].sum()
    assert (bal.debit_cents == bal.credit_cents).all()
    inv = a.inventory
    assert ((inv.opening_qty + inv.purchases_qty - inv.sold_net_qty - inv.shrinkage_qty) == inv.closing_qty).all()
    assert {x["id"] for x in a.anomalies} == {"AN-01", "AN-02", "AN-03", "AN-04", "AN-05"}


def test_lab_profiles_scale_and_label_synthetic():
    card = sr.data_card(sr.generate(sr.LabConfig(profile="small")))
    assert card["origin"] == "synthetic" and "fictícia" in card["disclaimer"]
    assert card["row_counts"]["sales"] > 1000


def test_depreciation_schedule_sums_to_capex():
    capex = pd.DataFrame([{"asset_id": "A", "period": "2024-01", "description": "x", "amount_cents": 100001, "useful_life_months": 12}])
    d = sr.depreciation_schedule(capex, [str(p) for p in pd.period_range("2024-01", "2025-06", freq="M")])
    assert d.da_cents.sum() == 100001 and len(d) == 12
