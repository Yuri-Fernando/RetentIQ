"""
Download e catalogação de fontes públicas, com as salvaguardas do data contract:

- allowlist de hosts (nenhuma URL arbitrária);
- timeout e número limitado de tentativas com backoff;
- escrita atômica (arquivo temporário + os.replace) e SHA-256;
- idempotência: se o arquivo já existe com o mesmo SHA do manifest, não baixa de novo;
- extração de ZIP protegida contra path traversal e bombas (limite de tamanho);
- manifest.json por fonte (case_id, source_id, url, licença, fetched_at UTC, SHA, bytes...).

Credenciais (Kaggle) são lidas do ambiente/arquivo do usuário e **nunca** são
gravadas em manifest, log ou mensagem de erro.
"""
from __future__ import annotations

import hashlib
import json
import os
import time
import zipfile
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Optional
from urllib.parse import urlparse

ALLOWED_HOSTS = {
    "dados.cvm.gov.br",
    "api.bcb.gov.br",
    "apisidra.ibge.gov.br",
    "www.kaggle.com",
    "storage.googleapis.com",  # destino de redirecionamento dos downloads do Kaggle
    "archive.ics.uci.edu",
}
MAX_EXTRACT_BYTES = 2 * 1024**3  # 2 GiB por arquivo extraído


class FetchError(RuntimeError):
    pass


@dataclass
class SourceManifest:
    case_id: str
    source_id: str
    url: str
    license: str
    status: str  # downloaded | cached | manual_import | fixture | unavailable
    fetched_at: str = ""
    period: str = ""
    currency: str = ""
    version: str = ""
    files: Dict[str, dict] = field(default_factory=dict)  # nome -> {sha256, bytes}
    notes: str = ""

    def write(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_text(json.dumps(asdict(self), indent=2, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, path)

    @staticmethod
    def read(path: Path) -> Optional["SourceManifest"]:
        if not path.exists():
            return None
        data = json.loads(path.read_text(encoding="utf-8"))
        return SourceManifest(**data)


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_file(path: Path, chunk: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(chunk), b""):
            h.update(block)
    return h.hexdigest()


def check_url(url: str) -> None:
    parsed = urlparse(url)
    if parsed.scheme != "https":
        raise FetchError(f"apenas https é permitido: {url}")
    if parsed.hostname not in ALLOWED_HOSTS:
        raise FetchError(f"host fora da allowlist: {parsed.hostname}")


def download(
    url: str,
    dest: Path,
    *,
    headers: Optional[dict] = None,
    timeout: float = 60.0,
    retries: int = 3,
    expected_sha256: Optional[str] = None,
) -> dict:
    """Baixa `url` para `dest` de forma atômica. Devolve {sha256, bytes, cached}."""
    import requests  # import tardio: o restante do pacote funciona offline

    check_url(url)
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and expected_sha256 and sha256_file(dest) == expected_sha256:
        return {"sha256": expected_sha256, "bytes": dest.stat().st_size, "cached": True}

    tmp = dest.with_name(dest.name + ".part")
    last_exc: Optional[Exception] = None
    for attempt in range(1, retries + 1):
        try:
            with requests.get(url, headers=headers or {}, timeout=timeout, stream=True, allow_redirects=True) as r:
                final_host = urlparse(r.url).hostname
                if final_host not in ALLOWED_HOSTS:
                    raise FetchError(f"redirecionamento para host fora da allowlist: {final_host}")
                if r.status_code != 200:
                    raise FetchError(f"HTTP {r.status_code} em {urlparse(url).path}")
                with open(tmp, "wb") as fh:
                    for block in r.iter_content(chunk_size=1 << 20):
                        if block:
                            fh.write(block)
            os.replace(tmp, dest)
            digest = sha256_file(dest)
            if expected_sha256 and digest != expected_sha256:
                raise FetchError(f"SHA-256 divergente para {dest.name}")
            return {"sha256": digest, "bytes": dest.stat().st_size, "cached": False}
        except FetchError as exc:
            last_exc = exc
            if "HTTP 4" in str(exc) or "allowlist" in str(exc):
                break  # erro definitivo: não insistir (respeita rate limit/termos)
        except Exception as exc:  # rede/timeout
            last_exc = exc
        finally:
            if tmp.exists():
                tmp.unlink(missing_ok=True)
        time.sleep(min(2**attempt, 10))
    raise FetchError(f"falha ao baixar {urlparse(url).path}: {last_exc}")


def safe_extract(zip_path: Path, out_dir: Path, members: Optional[list] = None) -> list:
    """Extrai ZIP rejeitando caminhos absolutos, '..' e arquivos acima do limite."""
    out_dir = out_dir.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    extracted = []
    with zipfile.ZipFile(zip_path) as zf:
        for info in zf.infolist():
            if members is not None and info.filename not in members:
                continue
            name = info.filename
            if name.endswith("/"):
                continue
            if name.startswith(("/", "\\")) or ":" in name or ".." in Path(name).parts:
                raise FetchError(f"entrada de ZIP insegura: {name!r}")
            target = (out_dir / name).resolve()
            if out_dir not in target.parents and target != out_dir:
                raise FetchError(f"entrada de ZIP fora do destino: {name!r}")
            if info.file_size > MAX_EXTRACT_BYTES:
                raise FetchError(f"entrada de ZIP grande demais: {name!r}")
            target.parent.mkdir(parents=True, exist_ok=True)
            tmp = target.with_name(target.name + ".part")
            with zf.open(info) as src, open(tmp, "wb") as dst:
                written = 0
                for block in iter(lambda: src.read(1 << 20), b""):
                    written += len(block)
                    if written > MAX_EXTRACT_BYTES:
                        raise FetchError(f"entrada de ZIP excede o limite ao extrair: {name!r}")
                    dst.write(block)
            os.replace(tmp, target)
            extracted.append(target)
    return extracted


def kaggle_headers() -> Optional[dict]:
    """Cabeçalho de autenticação Kaggle a partir do que o usuário já configurou.

    Ordem: KAGGLE_API_TOKEN (env) → ~/.kaggle/access_token → ~/.kaggle/kaggle.json
    (username/key, Basic). Devolve None se nada estiver configurado. O valor
    nunca é registrado em log.
    """
    import base64

    token = os.environ.get("KAGGLE_API_TOKEN")
    home = Path(os.environ.get("USERPROFILE") or Path.home())
    if not token:
        tok_file = home / ".kaggle" / "access_token"
        if tok_file.exists():
            token = tok_file.read_text(encoding="utf-8").strip()
    if token:
        return {"Authorization": f"Bearer {token}"}
    kj = home / ".kaggle" / "kaggle.json"
    if kj.exists():
        data = json.loads(kj.read_text(encoding="utf-8"))
        raw = f"{data['username']}:{data['key']}".encode()
        return {"Authorization": "Basic " + base64.b64encode(raw).decode()}
    return None
