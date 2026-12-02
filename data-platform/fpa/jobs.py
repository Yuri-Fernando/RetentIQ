"""
Jobs sob demanda chamados pela API via `execFile` (sem shell), payload JSON por stdin.

- `scenario`: what-if sobre uma versão de budget (overrides validados, faixa limitada);
  devolve DRE anual da versão base e do cenário, com desvios. Não altera a versão base.
- `close_recheck`: refaz as checagens de fechamento de um período com ajustes propostos
  (aplicados por cima do GL, sem editá-lo). Só o caso laboratório tem GL.

Validação rígida: chaves desconhecidas, tipos errados ou valores fora da faixa → erro.
"""
from __future__ import annotations

import re
import sqlite3
from pathlib import Path
from typing import Dict

import pandas as pd

from . import closing, planning
from . import warehouse as wh
from .pnl import LAB_TEMPLATE
from .variance import variance_rows

OVERRIDE_LIMITS = {
    "volume_change": (-0.5, 1.0), "price_change": (-0.5, 0.5), "cost_change": (-0.5, 0.5),
    "discount_rate_delta": (-0.2, 0.3), "opex_change": (-0.5, 0.5),
}
VERSION_RE = re.compile(r"^[A-Z0-9][A-Z0-9\-]{1,30}$")
ACCOUNT_RE = re.compile(r"^[0-9](\.[0-9]{1,2}){1,3}$")


class JobError(ValueError):
    pass


def _ro(db: Path) -> sqlite3.Connection:
    if not db.exists():
        raise JobError("warehouse FP&A não encontrado; rode `fpa build` primeiro")
    return sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True)


def validate_overrides(ov: dict, categories) -> dict:
    if not isinstance(ov, dict):
        raise JobError("overrides deve ser um objeto")
    clean = {}
    for k, v in ov.items():
        if k == "volume_growth_by_category":
            if not isinstance(v, dict):
                raise JobError("volume_growth_by_category deve ser objeto categoria → taxa")
            sub = {}
            for cat, g in v.items():
                if cat not in categories:
                    raise JobError(f"categoria desconhecida: {cat!r}")
                if not isinstance(g, (int, float)) or not -0.5 <= g <= 1.0:
                    raise JobError(f"taxa fora da faixa para {cat!r} (−50% a +100%)")
                sub[cat] = float(g)
            clean[k] = sub
        elif k in OVERRIDE_LIMITS:
            lo, hi = OVERRIDE_LIMITS[k]
            if not isinstance(v, (int, float)) or isinstance(v, bool) or not lo <= v <= hi:
                raise JobError(f"{k} fora da faixa [{lo}, {hi}]")
            clean[k] = float(v)
        else:
            raise JobError(f"override não permitido: {k!r}")
    return clean


def scenario(payload: Dict, db: Path) -> Dict:
    case_id = payload.get("case_id")
    if case_id != "lab_omni_brl":
        raise JobError("what-if disponível só no caso laboratório (único com budget/drivers)")
    vid = str(payload.get("base_version", ""))
    if not VERSION_RE.match(vid):
        raise JobError("base_version inválida")
    con = _ro(db)
    try:
        drv = pd.read_sql_query("SELECT * FROM fact_plan_driver WHERE case_id = ? AND version_id = ?", con, params=(case_id, vid))
        fixed = pd.read_sql_query("SELECT period, leaf, amount_cents FROM fact_plan_fixed WHERE case_id = ? AND version_id = ?",
                                  con, params=(case_id, vid))
        meta = wh.latest_snapshot(con, case_id, "meta")
    finally:
        con.close()
    if drv.empty:
        raise JobError(f"versão {vid} sem drivers")
    ov = validate_overrides(payload.get("overrides") or {}, set(drv.category))
    net_debt = int((meta or {}).get("net_debt_cents") or 0)
    base_leaves = planning.driver_leaves(drv, fixed)
    d2, f2 = planning.apply_overrides(drv, fixed, ov)
    scen_leaves = planning.driver_leaves(d2, f2)
    base = planning.annual_statement(base_leaves, net_debt)
    scen = planning.annual_statement(scen_leaves, net_debt)
    names = {a.code: a.name for a in LAB_TEMPLATE.accounts}
    deltas = variance_rows({r["code"]: r["value_cents"] for r in scen}, {r["code"]: r["value_cents"] for r in base}, names)
    by_cat = []
    for label, lv in (("base", base_leaves), ("scenario", scen_leaves)):
        x = lv[lv.category.notna()]
        g = x.groupby(["category", "leaf"])["amount_cents"].sum().unstack(fill_value=0)
        rl = g[[c for c in ("RB.01", "DED.01", "DED.02", "DED.03") if c in g]].sum(axis=1)
        lb = rl + g.get("CMV.01", 0)
        by_cat += [{"version": label, "category": c, "rl_cents": int(rl[c]), "lb_cents": int(lb[c])} for c in g.index]
    return {"case_id": case_id, "base_version": vid, "overrides": ov, "currency": "BRL", "origin": "synthetic",
            "base_statement": base, "scenario_statement": scen, "deltas": deltas, "by_category": by_cat,
            "note": "Cenário sobre drivers sintéticos do laboratório; a versão base não é alterada."}


CAMPAIGN_FIELDS = {
    # campo: (mínimo, máximo)
    "baseline_units": (0, 1e9), "uplift_pct": (-0.9, 5.0), "list_price": (0.01, 1e7), "discount_pct": (0, 0.95),
    "unit_cost": (0, 1e7), "tax_rate": (0, 0.6), "variable_cost_pct": (0, 0.9), "return_rate": (0, 0.9),
    "cannibalization_pct": (0, 1), "media_cost": (0, 1e10), "fixed_incremental_cost": (0, 1e10),
    "baseline_discount_pct": (0, 0.95),
}


def campaign(payload: Dict, db: Path) -> Dict:
    """Simulação de campanha + grade de sensibilidade (uplift × desconto) — premissas, não causalidade."""
    from .viability import CampaignInput, sensitivity, simulate_campaign

    inp = payload.get("inputs")
    if not isinstance(inp, dict):
        raise JobError("inputs deve ser um objeto")
    clean = {}
    for k, v in inp.items():
        if k not in CAMPAIGN_FIELDS:
            raise JobError(f"campo não permitido: {k!r}")
        lo, hi = CAMPAIGN_FIELDS[k]
        if not isinstance(v, (int, float)) or isinstance(v, bool) or not lo <= v <= hi:
            raise JobError(f"{k} fora da faixa [{lo}, {hi}]")
        clean[k] = float(v)
    for req in ("baseline_units", "uplift_pct", "list_price", "discount_pct", "unit_cost"):
        if req not in clean:
            raise JobError(f"campo obrigatório ausente: {req}")
    c = CampaignInput(**clean)
    res = simulate_campaign(c)
    res["sensitivity"] = sensitivity(c, [0.0, 0.1, 0.2, 0.3, 0.5, 0.8], [0.05, 0.10, 0.15, 0.20, 0.30])
    res["origin"] = "premissas do usuário sobre preset sintético"
    return res


IMPORT_DRIVERS = {
    "volume": "volume_change", "preco": "price_change", "preço": "price_change", "custo": "cost_change",
    "desconto_pp": "discount_rate_delta", "opex": "opex_change", "volume_categoria": "volume_growth_by_category",
}
MAX_IMPORT_BYTES = 1_000_000


def import_assumptions(payload: Dict, db: Path) -> Dict:
    """Lê premissas de um .xlsx (aba 'Premissas': driver | valor | categoria) e devolve
    pré-visualização + erros por linha, sem aplicar nada (o usuário confirma depois)."""
    import base64
    import io

    from openpyxl import load_workbook

    name = str(payload.get("filename", ""))
    if not name.lower().endswith(".xlsx"):
        raise JobError("envie um arquivo .xlsx")
    try:
        raw = base64.b64decode(str(payload.get("content_base64", "")), validate=True)
    except Exception as exc:
        raise JobError("conteúdo base64 inválido") from exc
    if not raw or len(raw) > MAX_IMPORT_BYTES:
        raise JobError("arquivo vazio ou maior que 1 MB")
    try:
        wb = load_workbook(io.BytesIO(raw), read_only=True, data_only=True)
    except Exception as exc:
        raise JobError("não foi possível ler o .xlsx") from exc
    ws = wb["Premissas"] if "Premissas" in wb.sheetnames else wb.worksheets[0]
    rows = list(ws.iter_rows(values_only=True))
    if not rows:
        raise JobError("planilha vazia")
    header = [str(h or "").strip().lower() for h in rows[0]]
    if "driver" not in header or "valor" not in header:
        raise JobError("cabeçalho esperado: driver | valor | categoria (opcional)")
    i_d, i_v = header.index("driver"), header.index("valor")
    i_c = header.index("categoria") if "categoria" in header else None
    con = _ro(db)
    try:
        cats = {c for (c,) in con.execute("SELECT DISTINCT category FROM fact_plan_driver WHERE case_id = 'lab_omni_brl'")}
    finally:
        con.close()
    overrides: Dict = {}
    preview, errors = [], []
    for n, r in enumerate(rows[1:201], start=2):
        if r is None or all(v is None for v in r):
            continue
        drv = str(r[i_d] or "").strip().lower()
        val = r[i_v]
        cat = str(r[i_c]).strip() if i_c is not None and r[i_c] is not None else None
        key = IMPORT_DRIVERS.get(drv)
        status = "ok"
        if key is None:
            status = f"driver desconhecido: {drv!r}"
        elif not isinstance(val, (int, float)) or isinstance(val, bool):
            status = "valor não numérico"
        else:
            try:
                if key == "volume_growth_by_category":
                    if not cat:
                        raise JobError("informe a categoria")
                    trial = {key: {**overrides.get(key, {}), cat: float(val)}}
                else:
                    trial = {key: float(val)}
                validate_overrides(trial, cats)
                if key == "volume_growth_by_category":
                    overrides.setdefault(key, {})[cat] = float(val)
                else:
                    overrides[key] = float(val)
            except JobError as exc:
                status = str(exc)
        preview.append({"row": n, "driver": drv, "valor": val, "categoria": cat, "status": status})
        if status != "ok":
            errors.append({"row": n, "error": status})
    if len(rows) > 201:
        errors.append({"row": None, "error": "apenas as primeiras 200 linhas foram lidas"})
    return {"overrides": overrides, "preview": preview, "errors": errors, "valid": not errors}


def close_recheck(payload: Dict, db: Path) -> Dict:
    if payload.get("case_id") != "lab_omni_brl":
        raise JobError("rechecagem com ajustes só no caso laboratório (único com GL)")
    period = str(payload.get("period", ""))
    if not re.match(r"^20[0-9]{2}-(0[1-9]|1[0-2])$", period):
        raise JobError("period inválido (AAAA-MM)")
    adjs = payload.get("adjustments") or []
    if not isinstance(adjs, list) or len(adjs) > 50:
        raise JobError("adjustments deve ser lista com até 50 linhas")
    clean = []
    for a in adjs:
        acct = str(a.get("account_code", ""))
        deb, cred = a.get("debit_cents", 0), a.get("credit_cents", 0)
        if not ACCOUNT_RE.match(acct):
            raise JobError(f"conta inválida: {acct!r}")
        if not all(isinstance(x, int) and not isinstance(x, bool) and 0 <= x < 10**13 for x in (deb, cred)):
            raise JobError("débito/crédito devem ser inteiros em centavos ≥ 0")
        if not str(a.get("reason", "")).strip():
            raise JobError("todo ajuste precisa de motivo")
        clean.append({"account_code": acct, "debit_cents": deb, "credit_cents": cred,
                      "reason": str(a["reason"])[:300], "author": str(a.get("author", "desconhecido"))[:100]})
    con = _ro(db)
    try:
        q = lambda t: pd.read_sql_query(f"SELECT * FROM {t} WHERE case_id = ? AND period = ?", con, params=("lab_omni_brl", period))
        sales, opex, gl, inv, cc = (q("fact_retail_sales"), q("fact_opex"), q("fact_gl"), q("fact_inventory"),
                                    q("fact_campaign_cost"))
    finally:
        con.close()
    if sales.empty:
        raise JobError(f"sem dados para {period}")
    return closing.lab_close_checks(sales, opex, cc, inv, gl, period, clean)
