"""Fail-fast final artifact, metric, cash, timestamp and local-link checks."""

from __future__ import annotations

import json
import re
from pathlib import Path

import nbformat
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]


def validate():
    out = ROOT / "results/final"
    p = pd.read_csv(out / "tables/performance.csv")
    d = pd.read_csv(out / "private/daily.csv")
    t = pd.read_csv(out / "private/trades.csv")
    for row in p[p.period.eq("all")].itertuples():
        assert np.isclose(row.net_pnl, t[t.scenario.eq(row.scenario)].net_pnl.sum())
        assert np.isclose(row.net_pnl, d[d.scenario.eq(row.scenario)].net_pnl.sum())
    assert np.isfinite(p.select_dtypes("number").to_numpy()).all()
    assert d.unresolved_shares.eq(0).all()
    assert (t.fill_ns >= t.decision_ns).all()
    assert (t.exit_fill_ns >= t.fill_ns).all()
    cash = pd.read_csv(out / "private/cash_inventory.csv")
    last = cash.groupby(["scenario", "date"]).tail(1)
    assert last.inventory.eq(0).all()
    causal = pd.read_csv(out / "private/causal_execution_checks.csv")
    assert causal.causal.all()
    notebooks = sorted((ROOT / "notebooks").glob("0[1-5]_*.ipynb"))
    assert len(notebooks) == 5
    for path in notebooks:
        n = nbformat.read(path, as_version=4)
        nbformat.validate(n)
        for c in n.cells:
            if c.cell_type == "code":
                assert c.execution_count is not None, path
                assert not any(o.output_type == "error" for o in c.outputs), path
    manifest = json.loads((out / "figure_manifest.json").read_text())
    figures = sorted((ROOT / "results/figures").glob("[0-9][0-9]_*.png"))
    assert len(figures) >= 12
    missing = []
    for path in [
        ROOT / "README.md",
        ROOT / "reports/FINAL_REPORT.md",
        ROOT / "presentation/README.md",
    ]:
        for target in re.findall(r"!?\[[^\]]*\]\(([^)]+)\)", path.read_text()):
            if "://" in target or target.startswith("#"):
                continue
            target = target.split("#")[0]
            if not (path.parent / target).exists():
                missing.append(f"{path.name}: {target}")
    assert not missing, missing
    assert json.loads((out / "reconciliation.json").read_text())["status"] == "passed"
    report = {
        "status": "passed",
        "notebooks": len(notebooks),
        "final_figures": len(figures),
        "metric_ledger_checks": "passed",
        "cash_inventory": "passed",
        "causal_execution": "passed",
        "documentation_links": "passed",
        "figure_manifest_entries": len(manifest),
        "notebook_environment_note": "Executed with isolated IPython; sandbox blocks Jupyter sockets.",
    }
    (out / "validation_summary.json").write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    validate()
