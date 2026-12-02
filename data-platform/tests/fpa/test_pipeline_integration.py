"""Integração: gerador → warehouse → motor → snapshots → jobs; imutabilidade, segregação e SQL injection."""
import json
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

from fpa import jobs, pipeline, pipeline_real
from fpa import warehouse as wh
from fpa.variance import bridge_sums_exactly

CLI = Path(__file__).resolve().parents[2] / "fpa" / "cli.py"


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    db = tmp_path_factory.mktemp("fpa") / "fpa_test.db"
    con = wh.connect(db)
    lab = pipeline.build_lab(con, "small", 42)
    ol = pipeline_real.build_olist(con, fixture=True)
    con.close()
    return db, lab, ol


def test_runs_published_with_lineage(built):
    db, lab, ol = built
    assert lab["status"] == "published" and ol["status"] == "published"
    con = sqlite3.connect(db)
    r = con.execute("SELECT policy_version, code_version, dataset_hash, currency, cutoff FROM fpa_run WHERE run_id=?",
                    (lab["run_id"],)).fetchone()
    assert r[0] == "fpa-policy-1.0" and r[1] == "2.3.0" and len(r[2]) == 64 and r[3] == "BRL" and r[4] == "2026-10"
    keys = {k for (k,) in con.execute("SELECT snapshot_key FROM fact_metric_snapshot WHERE run_id=?", (lab["run_id"],))}
    assert {"meta", "overview", "pnl", "budget", "forecast", "variance", "profitability", "campaigns", "closing",
            "quality"} <= keys


def test_bridges_reconcile_exactly(built):
    v = built[1]["snaps"]["variance"]
    for k in ("pvm_vs_budget", "gp_bridge_vs_budget", "gp_bridge_yoy_sku"):
        assert bridge_sums_exactly(v[k]), k


def test_pnl_reconciles_to_subledger_cents(built):
    lab = built[1]
    ds, actual = lab["ds"], lab["actual"]
    gross = int(actual[actual.leaf == "RB.01"].amount_cents.sum())
    assert gross == int(ds.sales.gross_cents.sum())
    rl = int(actual[actual.leaf.isin(["RB.01", "DED.01", "DED.02", "DED.03"])].amount_cents.sum())
    assert rl == int(ds.sales.net_cents.sum())
    assert -int(actual[actual.leaf == "CMV.01"].amount_cents.sum()) == int(ds.sales.cogs_cents.sum())


def test_close_blocks_injected_gl_duplicate_and_adjustment_fixes(built):
    db = built[0]
    closing = built[1]["snaps"]["closing"]
    blocked = {c["period"]: c for c in closing["summary"] if c["status"] == "blocked"}
    assert set(blocked) == {"2026-08"} and set(blocked["2026-08"]["critical_failures"]) == {"C02", "C03"}
    prop = closing["proposals"][0]
    assert prop["after_adjustment"]["can_close"] is True
    res = jobs.close_recheck({"case_id": "lab_omni_brl", "period": "2026-08", "adjustments": prop["adjustments"]}, db)
    assert res["can_close"] is True
    res0 = jobs.close_recheck({"case_id": "lab_omni_brl", "period": "2026-08", "adjustments": []}, db)
    assert res0["can_close"] is False


def test_locked_budget_is_immutable_in_database(built):
    con = sqlite3.connect(built[0])
    st = con.execute("SELECT status FROM plan_version WHERE version_id='FY2026-B1'").fetchone()[0]
    assert st == "locked"
    with pytest.raises(sqlite3.DatabaseError, match="imutável"):
        con.execute("UPDATE fact_plan SET amount_cents = amount_cents + 1 WHERE version_id='FY2026-B1'")
    with pytest.raises(sqlite3.DatabaseError, match="imutável"):
        con.execute("DELETE FROM fact_plan WHERE version_id='FY2026-B1'")
    with pytest.raises(sqlite3.DatabaseError, match="travada"):
        con.execute("UPDATE plan_version SET status='draft' WHERE version_id='FY2026-B1'")
    # draft continua editável
    con.execute("UPDATE fact_plan SET amount_cents = amount_cents WHERE version_id='FY2027-B1'")
    con.rollback()


def test_published_snapshot_is_immutable(built):
    con = sqlite3.connect(built[0])
    with pytest.raises(sqlite3.DatabaseError, match="imutável"):
        con.execute("UPDATE fact_metric_snapshot SET payload_json='{}' WHERE snapshot_key='overview'")
    with pytest.raises(sqlite3.DatabaseError, match="imutável"):
        con.execute("DELETE FROM fact_metric_snapshot WHERE snapshot_key='overview'")


def test_case_segregation_in_fact_tables(built):
    con = sqlite3.connect(built[0])
    for table, case in (("fact_retail_sales", "lab_omni_brl"), ("fact_gl", "lab_omni_brl"), ("fact_order_item", "olist_brl")):
        cases = {c for (c,) in con.execute(f"SELECT DISTINCT case_id FROM {table}")}
        assert cases == {case}, table
    curr = dict(con.execute("SELECT case_id, currency FROM dim_case"))
    assert curr == {"uci_gbp": "GBP", "olist_brl": "BRL", "lab_omni_brl": "BRL", "cvm_public_brl": "BRL"}


def test_fixture_run_is_labeled_not_real(built):
    meta = built[2]["snaps"]["meta"]
    assert meta["mode"] == "fixture" and "FIXTURE" in meta["badge"]


def test_scenario_job_validates_and_computes(built):
    db = built[0]
    base = jobs.scenario({"case_id": "lab_omni_brl", "base_version": "FY2027-B1", "overrides": {}}, db)
    up = jobs.scenario({"case_id": "lab_omni_brl", "base_version": "FY2027-B1", "overrides": {"price_change": 0.05}}, db)
    rl = lambda r: {x["code"]: x["value_cents"] for x in r["scenario_statement"]}["RL"]
    assert rl(up) > rl(base)
    assert {x["code"]: x["delta_cents"] for x in base["deltas"]}["RL"] == 0  # sem override: Δ zero
    for bad in ({"price_change": 5}, {"rm_rf": 1}, {"price_change": True}, {"volume_growth_by_category": {"Inexistente": 0.1}}):
        with pytest.raises(jobs.JobError):
            jobs.scenario({"case_id": "lab_omni_brl", "base_version": "FY2027-B1", "overrides": bad}, db)
    for vid in ("x'; DROP TABLE fact_plan; --", "../../etc", ""):
        with pytest.raises(jobs.JobError):
            jobs.scenario({"case_id": "lab_omni_brl", "base_version": vid}, db)
    with pytest.raises(jobs.JobError):
        jobs.scenario({"case_id": "olist_brl", "base_version": "FY2027-B1"}, db)


def test_close_recheck_rejects_malformed_adjustments(built):
    db = built[0]
    for adj in ([{"account_code": "3.1.01; DROP", "debit_cents": 1, "credit_cents": 0, "reason": "x"}],
                [{"account_code": "3.1.01", "debit_cents": -5, "credit_cents": 0, "reason": "x"}],
                [{"account_code": "3.1.01", "debit_cents": 1.5, "credit_cents": 0, "reason": "x"}],
                [{"account_code": "3.1.01", "debit_cents": 1, "credit_cents": 0, "reason": "  "}]):
        with pytest.raises(jobs.JobError):
            jobs.close_recheck({"case_id": "lab_omni_brl", "period": "2026-08", "adjustments": adj}, db)
    with pytest.raises(jobs.JobError):
        jobs.close_recheck({"case_id": "lab_omni_brl", "period": "2026-13"}, db)


def test_cli_scenario_via_stdin_returns_json_and_error_code(built):
    db = built[0]
    ok = subprocess.run([sys.executable, str(CLI), "scenario", "--db", str(db)], input=json.dumps(
        {"case_id": "lab_omni_brl", "base_version": "FY2027-B1", "overrides": {"volume_change": 0.1}}),
        capture_output=True, text=True, encoding="utf-8", timeout=180)
    assert ok.returncode == 0 and json.loads(ok.stdout)["overrides"] == {"volume_change": 0.1}
    bad = subprocess.run([sys.executable, str(CLI), "scenario", "--db", str(db)], input="{\"case_id\": \"x\"}",
                         capture_output=True, text=True, encoding="utf-8", timeout=180)
    assert bad.returncode == 3 and "error" in json.loads(bad.stdout)


def test_exports_workbook_bi_and_pack_from_same_run(built, tmp_path):
    """Excel/BI/PPTX saem do mesmo run_id; os SUMIFS da aba P&L, emulados em pandas sobre a
    tabela Data do próprio arquivo, batem com o valor do motor gravado ao lado (paridade dos
    dados que alimentam as fórmulas — o recálculo NATIVO depende de Excel/LibreOffice)."""
    import pandas as pd
    from openpyxl import load_workbook
    from fpa import reporting

    try:  # python-pptx é opcional (requirements-optional.txt)
        from pptx import Presentation
    except ImportError:
        Presentation = None
    db = built[0]
    man = reporting.export_all(db, tmp_path)
    run_id = built[1]["run_id"]
    assert man["run_id"] == run_id
    names = {f["path"] for f in man["files"]}
    assert f"fpa_workbook_{run_id}.xlsx" in names and f"monthly_report_{run_id}.html" in names
    assert (f"management_pack_{run_id}.pptx" in names) == (Presentation is not None)
    assert "bi/measures.dax" in names and "bi/fact_pnl.parquet" in names and "budget_import_template.xlsx" in names
    wb = load_workbook(tmp_path / f"fpa_workbook_{run_id}.xlsx")  # fórmulas (sem cache de valores)
    expected_sheets = {"Readme", "Data", "P&L", "Actual", "Budget", "Forecast", "Inputs", "Variance", "PVM",
                       "Profitability", "Campaigns", "Reconciliation", "Actions", "Benchmark", "KPIs", "Checks"}
    assert expected_sheets <= set(wb.sheetnames)
    ws = wb["Data"]
    rows = list(ws.iter_rows(values_only=True))
    data = pd.DataFrame(rows[1:], columns=rows[0])
    pl = wb["P&L"]
    cutoff = built[1]["snaps"]["meta"]["cutoff"]
    checked = 0
    for r in range(2, pl.max_row + 1):
        code, f_act, engine = pl.cell(r, 1).value, pl.cell(r, 3).value, pl.cell(r, 8).value
        assert str(f_act).startswith("=SUMIFS(tData[Valor]")
        sel = data[(data.Cenario == "Actual") & (data.Codigo == code) & (data.Ano == cutoff[:4]) & (data.Periodo <= cutoff)]
        if engine is None:
            assert sel.empty
            continue
        assert abs(float(sel.Valor.sum()) - float(engine)) < 0.005, code
        checked += 1
    assert checked >= 20
    assert wb["Campaigns"]["B17"].value.startswith("=") and isinstance(wb["Campaigns"]["C17"].value, float)
    html_text = (tmp_path / f"monthly_report_{run_id}.html").read_text(encoding="utf-8")
    assert run_id in html_text and "DADOS SINTÉTICOS" in html_text
    if Presentation is not None:
        texts = " ".join(sh.text_frame.text for s in Presentation(tmp_path / f"management_pack_{run_id}.pptx").slides
                         for sh in s.shapes if sh.has_text_frame)
        assert run_id in texts and "SINTÉTICOS" in texts


def test_import_assumptions_job_preview_and_errors(built, tmp_path):
    import base64
    import xlsxwriter
    p = tmp_path / "prem.xlsx"
    wb = xlsxwriter.Workbook(str(p))
    ws = wb.add_worksheet("Premissas")
    for i, row in enumerate([["driver", "valor", "categoria"], ["preco", 0.03], ["custo", 9.0], ["xpto", 0.1],
                             ["volume_categoria", 0.1, "Smartphones"]]):
        ws.write_row(i, 0, row)
    wb.close()
    res = jobs.import_assumptions({"filename": "prem.xlsx", "content_base64": base64.b64encode(p.read_bytes()).decode()}, built[0])
    assert res["overrides"] == {"price_change": 0.03, "volume_growth_by_category": {"Smartphones": 0.1}}
    assert {e["row"] for e in res["errors"]} == {3, 4} and res["valid"] is False
    with pytest.raises(jobs.JobError):
        jobs.import_assumptions({"filename": "x.csv", "content_base64": "aGVsbG8="}, built[0])


def test_campaign_job_validates_and_simulates(built):
    r = jobs.campaign({"inputs": {"baseline_units": 1000, "uplift_pct": 0.3, "list_price": 100, "discount_pct": 0.1,
                                  "unit_cost": 50, "media_cost": 5000}}, built[0])
    assert r["roas"] == pytest.approx(1300 * 90 / 5000) and len(r["sensitivity"]) == 30
    for bad in ({"baseline_units": 1}, {"baseline_units": 1, "uplift_pct": 0, "list_price": 1, "discount_pct": 2, "unit_cost": 1},
                {"baseline_units": 1, "uplift_pct": 0, "list_price": 1, "discount_pct": 0, "unit_cost": 1, "hack": 1}):
        with pytest.raises(jobs.JobError):
            jobs.campaign({"inputs": bad}, built[0])


def test_rebuild_with_other_profile_refuses_to_overwrite_locked_budget(built):
    con = wh.connect(built[0])
    with pytest.raises(RuntimeError, match="não são sobrescritas"):
        pipeline.build_lab(con, "medium", 42)
    con.close()
