"""Reproduce the frozen final submission without launching strategy search."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from hashlib import sha256
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reuse-replay", action="store_true")
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--notebook-backend", choices=["jupyter", "ipython"], default="jupyter")
    parser.add_argument("--pdf-python", default=sys.executable)
    args = parser.parse_args()
    os.chdir(ROOT)
    os.environ["PYTHONPATH"] = str(ROOT / "src")
    os.environ.setdefault("MPLCONFIGDIR", "/private/tmp/hft-final-mpl")

    def run(*cmd):
        subprocess.run(list(cmd), check=True)

    if args.reuse_replay:
        from ai_hft.final_project import discover, reconcile

        cfg_path = ROOT / "configs/final_strategy.json"
        cfg = json.loads(cfg_path.read_text())
        provenance = json.loads((ROOT / "results/final/provenance.json").read_text())
        assert sha256(cfg_path.read_bytes()).hexdigest() == provenance["config_sha256"]
        coverage = pd.read_csv(ROOT / "results/final/private/coverage.csv").set_index("date")
        paths = discover(cfg)
        assert set(paths) == set(coverage.index)
        for day, path in paths.items():
            row = coverage.loc[day]
            assert sha256(path.read_bytes()).hexdigest() == row.feature_sha256, day
            assert (
                sha256((path.parents[1] / "manifest.json").read_bytes()).hexdigest()
                == row.manifest_sha256
            ), day
            assert (
                path.parents[1] / "events" / day / "NVDA.parquet"
            ).stat().st_size == row.event_file_bytes, day
        reconcile(
            pd.read_csv(ROOT / "results/final/private/trades.csv"),
            pd.read_csv(ROOT / "results/final/private/daily.csv"),
            cfg,
        )
        print("Cached replay inputs/configuration and archived ledger verified.", flush=True)
    else:
        run(sys.executable, "-m", "ai_hft.final_project", "--workers", str(args.workers))
    for module in ["final_figures", "final_report", "final_publication"]:
        run(sys.executable, "-m", f"ai_hft.{module}")
    run(sys.executable, "scripts/build_final_notebooks.py")
    run(sys.executable, "scripts/execute_final_notebooks.py", "--backend", args.notebook_backend)
    available = (
        subprocess.run(
            [args.pdf_python, "-c", "import reportlab"], capture_output=True, check=False
        ).returncode
        == 0
    )
    if available:
        run(args.pdf_python, "scripts/render_final_pdf.py")
    else:
        print("Optional PDF unavailable: install requirements-pdf.txt. Complete Markdown retained.")
    run(sys.executable, "-m", "pytest", "-q")
    run(sys.executable, "-m", "ruff", "check", "src", "scripts", "tests")
    run(sys.executable, "-m", "ruff", "format", "--check", "src", "scripts", "tests")
    run(sys.executable, "scripts/validate_final_project.py")


if __name__ == "__main__":
    main()
