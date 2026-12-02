"""
Caso D — demonstrações públicas da CVM (DFP anual e ITR trimestral).

Fonte: Portal de Dados Abertos da CVM (https://dados.cvm.gov.br), conjuntos
`cia_aberta-doc-dfp`, `cia_aberta-doc-itr` e `cia_aberta-cad`. Licença: ODbL
(conforme página do portal). Os ZIPs ficam em datasets/raw/fpa/cvm/ (fora do Git);
o repositório só guarda scripts, metadados e resultados agregados pequenos.

Regras implementadas (docs/fpa/FINANCIAL_POLICY.md §CVM):
- companhia resolvida pelo **cadastro CVM** (nome → CD_CVM/CNPJ verificados), não por ID chutado;
- `ESCALA_MOEDA` (MIL/UNIDADE) aplicada; valores guardados em centavos;
- preferência por demonstrações **consolidadas** (`_con_`); individuais são ignoradas;
- todas as versões (`VERSAO`) guardadas com data de recebimento (`DT_RECEB`) para as-of;
  a visão padrão usa a última versão entregue até a data de corte;
- só linhas `ORDEM_EXERC = ÚLTIMO` (o exercício corrente do documento);
- trimestre: ITR traz o 3M e o acumulado; Q4 = DFP anual − 9M acumulado do ITR do 3º tri,
  só para contas de **fluxo** (DRE/DFC), nunca para balanço (BPA/BPP).
"""
from __future__ import annotations

import io
import zipfile
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Dict, Iterable, List, Optional

import pandas as pd

from .fetch import SourceManifest, download, utc_now

BASE = "https://dados.cvm.gov.br/dados/CIA_ABERTA"
CAD_URL = f"{BASE}/CAD/DADOS/cad_cia_aberta.csv"
LICENSE = "ODbL — Portal de Dados Abertos CVM (verificar https://dados.cvm.gov.br/dataset/cia_aberta-doc-dfp)"

STATEMENTS = ("DRE", "BPA", "BPP", "DFC_MI", "DFC_MD")
FLOW_STATEMENTS = {"DRE", "DFC_MI", "DFC_MD"}

# Busca no cadastro (DENOM_SOCIAL contém o termo; situação ativa).
DEFAULT_ENTITIES = {
    "MGLU": "MAGAZINE LUIZA",
    "BHIA": "GRUPO CASAS BAHIA",
}

# Mapa auditável conta CVM → linha da DRE gerencial pública (plano padronizado
# CVM para empresas comerciais/industriais). Ver docs/fpa/FINANCIAL_POLICY.md.
DRE_MAP = {
    "3.01": "receita_liquida",
    "3.02": "cmv",
    "3.03": "lucro_bruto",
    "3.04": "despesas_operacionais",
    "3.04.01": "despesas_vendas",
    "3.04.02": "despesas_gerais_adm",
    "3.05": "ebit",
    "3.06": "resultado_financeiro",
    "3.07": "lair",
    "3.08": "ir_csll",
    "3.11": "lucro_liquido",
}


@dataclass(frozen=True)
class Entity:
    ticker: str
    cd_cvm: int
    cnpj: str
    name: str


def raw_dir(root: Path) -> Path:
    return root / "datasets" / "raw" / "fpa" / "cvm"


def fetch(root: Path, dfp_years: Iterable[int], itr_years: Iterable[int]) -> SourceManifest:
    """Baixa cadastro + ZIPs DFP/ITR (idempotente) e grava manifest.json."""
    out = raw_dir(root)
    manifest_path = out / "manifest.json"
    old = SourceManifest.read(manifest_path)
    files: Dict[str, dict] = dict(old.files) if old else {}
    targets = [("cad_cia_aberta.csv", CAD_URL)]
    targets += [(f"dfp_cia_aberta_{y}.zip", f"{BASE}/DOC/DFP/DADOS/dfp_cia_aberta_{y}.zip") for y in dfp_years]
    targets += [(f"itr_cia_aberta_{y}.zip", f"{BASE}/DOC/ITR/DADOS/itr_cia_aberta_{y}.zip") for y in itr_years]
    for name, url in targets:
        # cadastro muda diariamente: sempre rebaixa; ZIPs: reaproveita se o SHA confere
        expected = None if name.endswith(".csv") else files.get(name, {}).get("sha256")
        res = download(url, out / name, expected_sha256=expected, timeout=120)
        files[name] = {"sha256": res["sha256"], "bytes": res["bytes"], "url": url, "fetched_at": utc_now()}
    m = SourceManifest(
        case_id="cvm_public_brl", source_id="cvm_dfp_itr", url=f"{BASE}/DOC/", license=LICENSE,
        status="downloaded", fetched_at=utc_now(), currency="BRL",
        period=f"DFP {min(dfp_years)}–{max(dfp_years)}; ITR {min(itr_years)}–{max(itr_years)}",
        version="arquivos do portal na data de download", files=files,
        notes="ZIPs oficiais; reapresentações preservadas pela coluna VERSAO.",
    )
    m.write(manifest_path)
    return m


def resolve_entities(cad_csv: Path, wanted: Dict[str, str] = DEFAULT_ENTITIES) -> List[Entity]:
    """Resolve CD_CVM/CNPJ pelo cadastro oficial. Falha se o termo for ambíguo."""
    cad = pd.read_csv(cad_csv, sep=";", encoding="latin-1", dtype=str)
    cad["SIT"] = cad["SIT"].fillna("")
    found = []
    for ticker, term in wanted.items():
        hit = cad[cad["DENOM_SOCIAL"].str.upper().str.contains(term, na=False) & (cad["SIT"] == "ATIVO")]
        hit = hit.drop_duplicates("CD_CVM")
        if len(hit) != 1:
            raise ValueError(f"cadastro CVM: termo {term!r} retornou {len(hit)} companhias ativas")
        row = hit.iloc[0]
        found.append(Entity(ticker, int(row["CD_CVM"]), row["CNPJ_CIA"], row["DENOM_SOCIAL"]))
    return found


def _read_member(zf: zipfile.ZipFile, name: str) -> Optional[pd.DataFrame]:
    if name not in zf.namelist():
        return None
    with zf.open(name) as fh:
        return pd.read_csv(io.TextIOWrapper(fh, encoding="latin-1"), sep=";", dtype=str)


def parse_zip(zip_path: Path, doc_type: str, cd_cvms: Iterable[int]) -> pd.DataFrame:
    """Extrai as demonstrações consolidadas das companhias pedidas, já normalizadas."""
    year = zip_path.stem.split("_")[-1]
    prefix = f"{doc_type.lower()}_cia_aberta"
    keep = {str(c) for c in cd_cvms}
    frames = []
    with zipfile.ZipFile(zip_path) as zf:
        meta = _read_member(zf, f"{prefix}_{year}.csv")
        for st in STATEMENTS:
            df = _read_member(zf, f"{prefix}_{st}_con_{year}.csv")
            if df is None:
                continue
            df["CD_CVM"] = df["CD_CVM"].str.lstrip("0")
            df = df[df["CD_CVM"].isin(keep)].copy()
            if df.empty:
                continue
            df["statement"] = st
            frames.append(df)
    if not frames:
        return pd.DataFrame()
    df = pd.concat(frames, ignore_index=True)
    df["doc_type"] = doc_type
    if meta is not None and "DT_RECEB" in meta.columns:
        meta = meta[["CNPJ_CIA", "DT_REFER", "VERSAO", "DT_RECEB"]].drop_duplicates()
        df = df.merge(meta, on=["CNPJ_CIA", "DT_REFER", "VERSAO"], how="left")
    else:
        df["DT_RECEB"] = None
    return normalize(df)


def normalize(df: pd.DataFrame) -> pd.DataFrame:
    """Aplica escala, converte para centavos e padroniza nomes de colunas."""
    df = df[df["ORDEM_EXERC"].str.upper().str.startswith("ÚLTIMO") | (df["ORDEM_EXERC"].str.upper() == "ULTIMO")].copy()
    scale = df["ESCALA_MOEDA"].str.upper().map({"MIL": 1000, "UNIDADE": 1})
    if scale.isna().any():
        bad = sorted(df.loc[scale.isna(), "ESCALA_MOEDA"].unique())
        raise ValueError(f"ESCALA_MOEDA desconhecida: {bad}")
    from decimal import Decimal

    def cents(v: str, s: int) -> Optional[int]:
        if v is None or (isinstance(v, float) and pd.isna(v)) or str(v).strip() == "":
            return None  # nulo continua nulo
        return int(Decimal(str(v)) * s * 100)

    df["value_cents"] = [cents(v, int(s)) for v, s in zip(df["VL_CONTA"], scale)]
    out = pd.DataFrame({
        "cd_cvm": df["CD_CVM"].astype(int),
        "cnpj": df["CNPJ_CIA"],
        "entity_name": df["DENOM_CIA"],
        "doc_type": df["doc_type"],
        "statement": df["statement"],
        "scope": "consolidado",
        "dt_refer": df["DT_REFER"],
        "version": df["VERSAO"].astype(int),
        "publication_date": df["DT_RECEB"],
        "dt_ini": df.get("DT_INI_EXERC"),
        "dt_fim": df["DT_FIM_EXERC"],
        "account_code": df["CD_CONTA"],
        "account_name": df["DS_CONTA"],
        "currency": df["MOEDA"].str.upper().map({"REAL": "BRL"}).fillna(df["MOEDA"]),
        "scale_original": df["ESCALA_MOEDA"].str.upper(),
        "value_cents": df["value_cents"],
    })
    return out


def latest_versions(df: pd.DataFrame, as_of: Optional[str] = None) -> pd.DataFrame:
    """Última versão de cada documento entregue até `as_of` (YYYY-MM-DD)."""
    d = df.copy()
    if as_of:
        d = d[d["publication_date"].isna() | (d["publication_date"] <= as_of)]
    key = ["cd_cvm", "doc_type", "dt_refer"]
    maxv = d.groupby(key)["version"].transform("max")
    return d[d["version"] == maxv]


def _months(dt_ini: str, dt_fim: str) -> int:
    a, b = date.fromisoformat(dt_ini), date.fromisoformat(dt_fim)
    return (b.year - a.year) * 12 + (b.month - a.month) + 1


def quarterly_flows(df: pd.DataFrame) -> pd.DataFrame:
    """Série trimestral de contas de fluxo (DRE/DFC) por companhia.

    - Q1–Q3: linha 3M do ITR (dt_ini–dt_fim com 3 meses). Quando o ITR só trouxer o
      acumulado (caso da DFC), o 3M é derivado por diferença entre acumulados do
      mesmo exercício (`derivation = ytd_diff`).
    - Q4: DFP anual (12M) − acumulado 9M do ITR do 3º trimestre (`derivation = dfp_minus_9m`).
    Balanço patrimonial nunca entra aqui (estoque não se subtrai).
    """
    d = latest_versions(df)
    d = d[d["statement"].isin(FLOW_STATEMENTS) & d["dt_ini"].notna()].copy()
    d["months"] = [_months(a, b) for a, b in zip(d["dt_ini"], d["dt_fim"])]
    d["fy"] = d["dt_fim"].str[:4].astype(int)
    d["q"] = ((d["dt_fim"].str[5:7].astype(int) - 1) // 3) + 1
    key = ["cd_cvm", "statement", "account_code", "fy"]
    rows = []
    for k, g in d.groupby(key):
        ytd: Dict[int, Optional[int]] = {}
        three: Dict[int, Optional[int]] = {}
        name = g["account_name"].iloc[-1]
        for _, r in g.iterrows():
            if r["doc_type"] == "ITR" and r["months"] == 3:
                three[r["q"]] = r["value_cents"]
            if r["months"] == r["q"] * 3:  # acumulado desde o início do exercício
                if r["doc_type"] == "DFP" and r["q"] == 4:
                    ytd[4] = r["value_cents"]
                elif r["doc_type"] == "ITR":
                    ytd[r["q"]] = r["value_cents"]
        for q in (1, 2, 3, 4):
            val, how = None, None
            if q in three and q < 4:
                val, how = three[q], "itr_3m"
            elif q == 1 and 1 in ytd:
                val, how = ytd[1], "itr_ytd_q1"
            elif q in (2, 3) and q in ytd and (q - 1) in ytd and None not in (ytd[q], ytd[q - 1]):
                val, how = ytd[q] - ytd[q - 1], "ytd_diff"
            elif q == 4 and 4 in ytd and 3 in ytd and None not in (ytd[4], ytd[3]):
                val, how = ytd[4] - ytd[3], "dfp_minus_9m"
            if how is None:
                continue
            rows.append({
                "cd_cvm": k[0], "statement": k[1], "account_code": k[2], "account_name": name,
                "fy": k[3], "quarter": q, "value_cents": val, "derivation": how,
            })
    return pd.DataFrame(rows)


def annual_dre(df: pd.DataFrame) -> pd.DataFrame:
    """DRE anual (DFP 12M, última versão) mapeada para linhas gerenciais públicas."""
    d = latest_versions(df)
    d = d[(d["doc_type"] == "DFP") & (d["statement"] == "DRE") & d["account_code"].isin(DRE_MAP)].copy()
    d["fy"] = d["dt_fim"].str[:4].astype(int)
    d["line"] = d["account_code"].map(DRE_MAP)
    return d[["cd_cvm", "entity_name", "fy", "account_code", "account_name", "line", "value_cents", "version", "publication_date"]]


def depreciation_from_dfc(df: pd.DataFrame) -> pd.DataFrame:
    """D&A verificável: linhas de ajuste da DFC (6.01.01.xx) cujo nome cita depreciação/amortização.

    Devolve soma por companhia/exercício e as contas usadas (auditável). Se nenhuma linha
    existir, a companhia fica sem EBITDA calculado (não se inventa D&A).
    """
    d = latest_versions(df)
    d = d[(d["doc_type"] == "DFP") & d["statement"].isin({"DFC_MI", "DFC_MD"})].copy()
    d = d[d["account_code"].str.startswith("6.01.01.")]
    mask = d["account_name"].str.lower().str.contains("deprecia|amortiza", regex=True, na=False)
    d = d[mask & d["value_cents"].notna()]
    d["fy"] = d["dt_fim"].str[:4].astype(int)
    agg = d.groupby(["cd_cvm", "fy"]).agg(
        da_cents=("value_cents", "sum"),
        accounts=("account_code", lambda s: ",".join(sorted(set(s)))),
    ).reset_index()
    return agg
