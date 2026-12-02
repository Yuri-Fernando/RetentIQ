"""
Persistência do warehouse FP&A (`warehouse/fpa.db`) e dos snapshots versionados.

- carga por caso é atômica (uma transação): apaga só as linhas do case_id e reinsere;
- toda inserção é conferida com COUNT(*) (lição do bug real do legado: `to_sql` silencioso);
- snapshots são imutáveis (triggers) e só ficam visíveis à API com status `published`;
- consultas sempre parametrizadas; nomes de tabela vêm de uma allowlist interna.
"""
from __future__ import annotations

import hashlib
import json
import math
import sqlite3
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Iterable, List, Optional

import numpy as np
import pandas as pd

from . import POLICY_VERSION, __version__
from .pnl import Template
from .provenance import CASES

SCHEMA = Path(__file__).with_name("sql") / "schema_fpa.sql"
CASE_TABLES = {"dim_product", "dim_store", "fact_retail_sales", "fact_opex", "fact_gl", "fact_inventory",
               "fact_order_item", "fact_order_payment", "fact_public_statement", "dim_account",
               "dim_metric_provenance", "dim_source", "fact_campaign_cost"}


def connect(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(db_path, timeout=30)
    con.execute("PRAGMA foreign_keys = ON")
    con.execute("PRAGMA journal_mode = DELETE")  # WAL não é confiável em pasta sincronizada
    con.executescript(SCHEMA.read_text(encoding="utf-8"))
    for c in CASES.values():
        con.execute("INSERT OR REPLACE INTO dim_case VALUES (?,?,?,?,?)",
                    (c.case_id, c.label, c.currency, c.base_origin.value, c.notes))
    con.commit()
    return con


def _py(v):
    if v is None:
        return None
    if isinstance(v, (np.integer,)):
        return int(v)
    if isinstance(v, (np.floating, float)):
        return None if math.isnan(v) or math.isinf(v) else float(v)
    if isinstance(v, Decimal):
        return float(v)
    if isinstance(v, (np.bool_,)):
        return bool(v)
    if v is pd.NA or v is pd.NaT:
        return None
    return v


def replace_case_rows(con: sqlite3.Connection, table: str, case_id: str, df: pd.DataFrame) -> int:
    if table not in CASE_TABLES:
        raise ValueError(f"tabela fora da allowlist: {table}")
    cols = [r[1] for r in con.execute(f"PRAGMA table_info({table})")]
    df = df.assign(case_id=case_id)
    use = [c for c in cols if c in df.columns]
    con.execute(f"DELETE FROM {table} WHERE case_id = ?", (case_id,))
    rows = ([_py(v) for v in rec] for rec in df[use].itertuples(index=False, name=None))
    con.executemany(f"INSERT INTO {table} ({','.join(use)}) VALUES ({','.join('?' * len(use))})", rows)
    n = con.execute(f"SELECT COUNT(*) FROM {table} WHERE case_id = ?", (case_id,)).fetchone()[0]
    if n != len(df):
        raise RuntimeError(f"carga divergente em {table}: esperado {len(df)}, gravado {n}")
    return n


def write_accounts(con: sqlite3.Connection, case_id: str, t: Template) -> None:
    df = pd.DataFrame([{"template_id": t.template_id, "code": a.code, "name": a.name, "kind": a.kind,
                        "parent_code": a.parent, "components": ",".join(a.components) or None,
                        "sort_order": i, "na_reason": a.unavailable_reason or None}
                       for i, a in enumerate(t.accounts)])
    replace_case_rows(con, "dim_account", case_id, df)


def dataset_hash(parts: Iterable[str]) -> str:
    h = hashlib.sha256()
    for p in parts:
        h.update(str(p).encode())
    return h.hexdigest()


def start_run(con: sqlite3.Connection, case_id: str, ds_hash: str, cutoff: Optional[str], params: dict) -> str:
    run_id = f"{case_id}-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}-{uuid.uuid4().hex[:6]}"
    con.execute("INSERT INTO fpa_run (run_id, case_id, created_at, status, dataset_hash, policy_version, code_version, "
                "cutoff, scenario_id, currency, params_json) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (run_id, case_id, datetime.now(timezone.utc).isoformat(timespec="seconds"), "running", ds_hash,
                 POLICY_VERSION, __version__, cutoff, params.get("scenario_id", "base"), CASES[case_id].currency,
                 json.dumps(params, ensure_ascii=False, sort_keys=True)))
    return run_id


def to_jsonable(obj):
    if isinstance(obj, pd.DataFrame):
        return [{k: to_jsonable(v) for k, v in r.items()} for r in obj.to_dict("records")]
    if isinstance(obj, pd.Series):
        return {str(k): to_jsonable(v) for k, v in obj.items()}
    if isinstance(obj, dict):
        return {str(k): to_jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [to_jsonable(v) for v in obj]
    if hasattr(obj, "__dataclass_fields__"):
        return {k: to_jsonable(getattr(obj, k)) for k in obj.__dataclass_fields__}
    return _py(obj)


def write_snapshot(con: sqlite3.Connection, run_id: str, case_id: str, key: str, payload, origin: str) -> None:
    con.execute("INSERT INTO fact_metric_snapshot VALUES (?,?,?,?,?)",
                (run_id, case_id, key, origin, json.dumps(to_jsonable(payload), ensure_ascii=False)))


def write_quality(con: sqlite3.Connection, run_id: str, case_id: str, checks: List[dict]) -> None:
    for c in checks:
        con.execute("INSERT INTO fpa_quality_check VALUES (?,?,?,?,?,?,?,?)",
                    (run_id, case_id, c["check_id"], c["name"], c["severity"], c["status"],
                     None if c.get("observed") is None else str(c["observed"]),
                     None if c.get("expected") is None else str(c["expected"])))


def finish_run(con: sqlite3.Connection, run_id: str, status: str, duration_s: float) -> None:
    con.execute("UPDATE fpa_run SET status = ?, duration_s = ? WHERE run_id = ?", (status, round(duration_s, 3), run_id))


def latest_snapshot(con: sqlite3.Connection, case_id: str, key: str):
    row = con.execute(
        "SELECT s.payload_json FROM fact_metric_snapshot s JOIN fpa_run r USING (run_id) "
        "WHERE s.case_id = ? AND s.snapshot_key = ? AND r.status = 'published' ORDER BY r.created_at DESC LIMIT 1",
        (case_id, key)).fetchone()
    return None if row is None else json.loads(row[0])
