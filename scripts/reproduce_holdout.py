"""Guarded reproduction of a frozen evaluation; preserve the original base-result record."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--notebook-backend", choices=["ipython", "jupyter"], default="ipython")
    parser.add_argument("--pdf-python", default=sys.executable)
    args = parser.parse_args()
    os.chdir(ROOT)
    os.environ["PYTHONPATH"] = str(ROOT / "src")
    os.environ.setdefault("MPLCONFIGDIR", "/private/tmp/hft-final-mpl")
    from ai_hft.holdout_evaluation import OUT, fingerprint, verify_freeze, verify_original

    verify_freeze()

    def run(*command):
        subprocess.run(list(command), check=True)

    if not (OUT / "original_replay/reconciliation.json").exists():
        run(
            sys.executable,
            "-m",
            "ai_hft.final_project",
            "--output",
            str(OUT / "original_replay"),
            "--workers",
            str(args.workers),
        )
    verify_original()
    record_path = OUT / "base_result_record.json"
    prior = record_path.read_bytes() if record_path.exists() else None
    if prior is None or not all(
        (OUT / name).exists() for name in json.loads(prior)["base_output_sha256"]
    ):
        if prior is not None:
            backup = OUT / "private/base_record_before_reproduction.json"
            backup.parent.mkdir(parents=True, exist_ok=True)
            backup.write_bytes(prior)
        run(
            sys.executable,
            "-m",
            "ai_hft.holdout_evaluation",
            "--phase",
            "base",
            "--workers",
            str(args.workers),
        )
        if prior is not None:
            for name, digest in json.loads(prior)["base_output_sha256"].items():
                assert fingerprint(OUT / name) == digest, (
                    f"Reproduced base differs: {name}; preserved original record in private/"
                )
            record_path.write_bytes(prior)
    for name, digest in json.loads(record_path.read_text())["base_output_sha256"].items():
        assert fingerprint(OUT / name) == digest, f"Original base changed: {name}"
    print("Recorded base result preserved and verified.", flush=True)
    run(
        sys.executable,
        "-m",
        "ai_hft.holdout_evaluation",
        "--phase",
        "diagnostics",
        "--workers",
        str(args.workers),
    )
    run(sys.executable, "-m", "ai_hft.holdout_publication")
    run(
        sys.executable,
        "scripts/finalize_project.py",
        "--reuse-replay",
        "--notebook-backend",
        args.notebook_backend,
        "--pdf-python",
        args.pdf_python,
    )
    run(sys.executable, "scripts/validate_holdout.py")
    verify_freeze()


if __name__ == "__main__":
    main()
