"""
CLI do FP&A. Uso (a partir da raiz do repositório):

    python data-platform/fpa/cli.py build --case lab [--profile small|medium|large] [--db PATH]
    python data-platform/fpa/cli.py build --case uci
    python data-platform/fpa/cli.py build --case olist [--fixture]     # --real é o padrão; fixture só se pedido
    python data-platform/fpa/cli.py build --case cvm
    python data-platform/fpa/cli.py fetch --source olist|cvm          # downloads reais (rede)
    python data-platform/fpa/cli.py export [--out DIR]                # Excel, CSV/Parquet, DAX, pacote executivo
    python data-platform/fpa/cli.py scenario < payload.json           # what-if (usado pela API)
    python data-platform/fpa/cli.py close-recheck < payload.json      # refaz checagens com ajustes (usado pela API)

Nenhum comando cai silenciosamente para fixture: `build --case olist` sem dado real
falha com mensagem explicando como baixar ou importar.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parents[1]))  # data-platform/ no path → `import fpa`

from fpa import pipeline  # noqa: E402
from fpa import warehouse as wh  # noqa: E402


def _print(obj) -> None:
    sys.stdout.write(json.dumps(wh.to_jsonable(obj), ensure_ascii=False) + "\n")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="fpa")
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--case", required=True, choices=["lab", "uci", "olist", "cvm", "all"])
    b.add_argument("--profile", default="medium", choices=["small", "medium", "large"])
    b.add_argument("--seed", type=int, default=42)
    b.add_argument("--fixture", action="store_true", help="Olist: usa a fixture mínima (rotulada) em vez do dado real")
    b.add_argument("--db", type=Path, default=pipeline.DEFAULT_DB)
    f = sub.add_parser("fetch")
    f.add_argument("--source", required=True, choices=["olist", "cvm"])
    e = sub.add_parser("export")
    e.add_argument("--db", type=Path, default=pipeline.DEFAULT_DB)
    e.add_argument("--out", type=Path, default=pipeline.DP / "warehouse" / "fpa_exports")
    s = sub.add_parser("scenario")
    s.add_argument("--db", type=Path, default=pipeline.DEFAULT_DB)
    c = sub.add_parser("close-recheck")
    c.add_argument("--db", type=Path, default=pipeline.DEFAULT_DB)
    i = sub.add_parser("import-assumptions")
    i.add_argument("--db", type=Path, default=pipeline.DEFAULT_DB)
    cp = sub.add_parser("campaign")
    cp.add_argument("--db", type=Path, default=pipeline.DEFAULT_DB)
    args = ap.parse_args(argv)

    if args.cmd == "build":
        con = wh.connect(args.db)
        cases = ["lab", "uci", "olist", "cvm"] if args.case == "all" else [args.case]
        out = {}
        for case in cases:
            if case == "lab":
                r = pipeline.build_lab(con, args.profile, args.seed)
            elif case == "uci":
                r = pipeline.build_uci(con)
            elif case == "olist":
                r = pipeline.build_olist(con, fixture=args.fixture)
            else:
                r = pipeline.build_cvm(con)
            out[case] = {k: r[k] for k in ("run_id", "status", "duration_s") if k in r}
        _print(out)
        return 0 if all(v.get("status") == "published" for v in out.values()) else 2
    if args.cmd == "fetch":
        from fpa.sources import cvm, olist
        if args.source == "olist":
            kaggle = Path(sys.executable).parent / "Scripts" / "kaggle.exe"
            m = olist.fetch(pipeline.DP, str(kaggle) if kaggle.exists() else "kaggle")
        else:
            m = cvm.fetch(pipeline.DP, range(2021, 2026), range(2022, 2027))
        _print({"status": m.status, "files": list(m.files)})
        return 0 if m.status in ("downloaded", "cached", "manual_import") else 2
    if args.cmd == "export":
        from fpa import reporting
        _print(reporting.export_all(args.db, args.out))
        return 0
    if args.cmd in ("scenario", "close-recheck", "import-assumptions", "campaign"):
        from fpa import jobs
        try:
            payload = json.loads(sys.stdin.read() or "{}")
            fn = {"scenario": jobs.scenario, "close-recheck": jobs.close_recheck,
                  "import-assumptions": jobs.import_assumptions, "campaign": jobs.campaign}[args.cmd]
            _print(fn(payload, args.db))
            return 0
        except (jobs.JobError, json.JSONDecodeError) as exc:
            _print({"error": str(exc)})
            return 3
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
