"""Publication metadata, portable README and equation figures for the frozen project."""

from __future__ import annotations

import json
import re
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd


def build() -> None:
    root = Path.cwd()
    out = root / "results/final"
    tables = out / "tables"
    m = pd.read_csv(tables / "performance.csv")
    p = m[m.scenario.eq("ioc_500ms") & m.period.eq("all")].iloc[0]
    v = m[m.scenario.eq("ioc_500ms") & m.period.eq("examined_validation")].iloc[0]
    s = m[m.scenario.eq("double_cost") & m.period.eq("examined_validation")].iloc[0]
    report = (root / "reports/FINAL_REPORT.md").read_text()
    for i, source in enumerate(re.findall(r"\$\$\s*(.*?)\s*\$\$", report, re.DOTALL), 1):
        parts = (
            re.sub(r"\\(ge|le)(?![a-zA-Z])", lambda m: "\\" + m[1] + "q", source)
            .replace("\n", " ")
            .split(r"\qquad")
        )
        fig = plt.figure(figsize=(11, 0.48 * len(parts)))
        for j, part in enumerate(parts):
            fig.text(
                0.5,
                1 - (j + 0.5) / len(parts),
                "$" + part.strip().strip(",") + "$",
                ha="center",
                va="center",
                fontsize=13,
            )
        fig.savefig(
            out / "private" / f"equation_{i:02d}.png", dpi=240, bbox_inches="tight", pad_inches=0.08
        )
        plt.close(fig)
    readme = f"""# Opening-Range Acceptance in NVDA

### An execution-aware intraday trading study

Graduate Algorithmic Trading final project, Columbia University.

**Abstract.** A frozen NVDA 15-minute opening-range breakout with one-minute acceptance generated **${p.net_pnl:.2f} net** on **{int(p.trades)} trades** over 126 examined April–September 2026 sessions under a 500ms Nasdaq arrival-state IOC model. Net return is **{p.net_return * 100:.3f}%** on a fixed $25,000 capital denominator; daily Sharpe is **{p.sharpe:.2f}** and maximum daily-close drawdown **{abs(p.max_drawdown) * 100:.3f}%**. The mean-P&L confidence interval includes zero; June and August lose money, and examined validation fails doubled-cost stress. This is a positive selected historical outcome, **not proven alpha**.

[Final research report](reports/FINAL_REPORT.md) · [PDF report](reports/FINAL_REPORT.pdf) · [Presentation materials](presentation/README.md) · [Final notebooks](notebooks/) · [Verified metrics](results/final/tables/performance_summary.csv)

![Equity and drawdown](results/figures/04_equity_drawdown.png)

## Motivation and trading hypothesis

Initial NVDA–CRWV lead–lag, reversal, dislocation, passive-entry and cointegration research did not establish robust after-cost predictive value. The final single-instrument rule asks whether opening price discovery that survives one more completed minute produces executable continuation. NVDA is traded; CRWV remains market context. The finalization stage does not search, refit or retune strategy parameters.

## Exact frozen strategy

- At exact New York minute endpoints 09:31–09:45, calculate the high and low of the 15 available midpoint observations. Require all anchors and a log range of at least 10bp. **This is sampled-midpoint range, not full trade/quote OHLC.**
- Select the first fresh minute-end break above/below that range by 11:30. At the following minute endpoint, require price still beyond the same boundary. Otherwise abandon the day; do not search for a later favorable breakout. Long and short rules are symmetric; at most one entry intent per session.
- Size with a $25 risk budget, 75-share maximum, $10,000 exposure cap and 25% displayed-depth cap. Use trailing 30-slot RMS minute log returns with at least 10 valid observations. Stops/targets are 80/160bp from the entry-arrival quote midpoint; maximum hold is 30 minutes. Exit intent persists through failed exit attempts; unresolved end-of-day inventory invalidates the run.
- Base fills cross the observable Nasdaq ask/bid after 500ms, with two-second maximum quote age and full-size arrival depth. Add 1bp adverse slippage/leg; commission is max($0.008/share, $0.35/order); short borrow is 10% annualized over actual holding time. These are modeled assumptions, not guaranteed broker/borrow terms.

For midpoint $m_t$, trailing RMS $\\widehat\\sigma_t$, horizon $h=1800$ seconds and displayed sizes $B_t,A_t$:

$$d_t=\\max(0.008,\\widehat\\sigma_t\\sqrt{{h/60}}),\\quad q_t=\\left\\lfloor\\min\\left(75,10000/m_t,25/(m_td_t),0.25\\min(B_t,A_t)\\right)\\right\\rfloor.$$

For side $u\\in\\{{-1,+1\\}}$, executed prices $P_e,P_x$, fees $f_e,f_x$ and borrow $b$, net P&L is $u q(P_x-P_e)-f_e-f_x-b$. The $25 budget sizes exposure; it is not a guaranteed maximum realized loss.

![Real annotated example](results/figures/01_opening_range_example.png)

The implementation is [opening_range.py](src/ai_hft/strategy/opening_range.py); all final parameters are in [final_strategy.json](configs/final_strategy.json). It has no notebook state or mutable research-context dependency.

## Data and provenance

Purchased Databento **XNAS.ITCH MBP-1** for NVDA and CRWV supplies normalized event records and causal one-second features. MBO and earlier queue studies remain preserved but are not needed for this marketable-order final strategy. Nasdaq BBO is venue-specific, not NBBO. Availability uses the later of exchange/capture clocks; invalidations prevent stale look-through.

The final replay verifies all 126 expected sessions, quote/clock validity, source fingerprints and flat closing inventory. It exactly reconciles archived trade membership, side, shares and integer-nanosecond fill clocks; prices/costs reconcile within $1e-8. No raw data are modified or unnecessarily copied. [Reconciliation output](results/final/reconciliation.json) records the checks.

On this machine the active repository is `~/Documents/Projects/nvda-crwv-hft`. The preserved earlier project is `~/Documents/nvda-crwv-hft`. The active `data/raw` and `data/processed` links are inputs only; new preparation must use a separate writable destination. The final replay reads existing cached Parquet to avoid decoding months of DBN files again.

## Repository organization

```text
configs/final_strategy.json       Frozen signal/risk/execution settings
src/ai_hft/strategy/opening_range.py  Standalone strategy
src/ai_hft/final_project.py        Validation, replay, reconciliation, metrics
src/ai_hft/final_figures.py        Empirical figure generation
src/ai_hft/final_report.py         Generated academic report and tables
scripts/finalize_project.py       Single-command final workflow
notebooks/01_...05_...            Executed final research narrative
results/final/tables/             Shareable numerical summaries
results/final/private/            Private derived ledgers and diagnostics (ignored)
results/figures/                  High-resolution final figures
reports/FINAL_REPORT.md           Academic report (PDF alongside when available)
presentation/                    Ready-to-insert figures and verified tables
archive/                         Preserved pre-final source/notebooks
```

Original research code/reports and the machine-readable experiment history are retained. Historical source snapshots and original records remain authoritative for their old source hashes. Formatting/refactoring does not rewrite those records. Use the final workflow below, **not the historical autonomous search command**, to reproduce this submission.

## Installation

Use Python 3.12 (Python 3.11+ is supported by the package). The tested package versions are pinned:

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-final.txt
python -m pip install -e . --no-deps
```

`requirements-pdf.txt` adds the optional ReportLab renderer. The final cached-data pipeline does not call a paid API or require an API key. The original Databento SDK decoder is available if raw data must be prepared.

## Reproduce the complete final project

With the licensed prepared cache available:

```sh
python scripts/finalize_project.py --workers 2 --notebook-backend jupyter
```

This runs the frozen strategy and fixed execution/baseline cases, validates all inputs, reconciles against the archived trades when present, generates figures/tables/report, executes and validates all five notebooks, renders PDF when ReportLab is available, and runs pytest, Ruff and documentation-link checks. It performs **no strategy search or tuning**.

For this restricted Codex environment, local Jupyter socket binding is denied. The notebooks were actually executed in separate IPython processes, with rich outputs saved and nbformat schema validation:

```sh
python scripts/finalize_project.py --reuse-replay --notebook-backend ipython
```

The IPython backend uses the same Python cells, isolated namespaces and real artifacts; it is not a fabricated-output substitute. Normal Jupyter notebooks remain portable and can run with the standard kernel outside the sandbox. A PDF interpreter override is available through `--pdf-python /path/to/python-with-reportlab`.

Individual phases:

```sh
python -m ai_hft.final_project --workers 2
python -m ai_hft.final_figures
python -m ai_hft.final_report
python -m ai_hft.final_publication
python scripts/build_final_notebooks.py
python scripts/execute_final_notebooks.py --backend jupyter
python scripts/render_final_pdf.py
python -m pytest -q
python -m ruff check src scripts tests
python -m ruff format --check src scripts tests
python scripts/validate_final_project.py
```

`--reuse-replay` checks frozen configuration, feature fingerprints, preparation manifests and reconciliation before rebuilding presentation artifacts. It does not silently substitute old data after an error. Outputs are deterministic apart from execution metadata. Raw source data, trade/event ledgers, credentials and caches are Git-ignored.

## Supplying licensed data independently

A clean clone deliberately omits Databento DBN files, Parquet market caches and detailed historical trade ledgers. Supply your own licensed NVDA/CRWV XNAS.ITCH MBP-1 export for April–September 2026. Preserve Databento symbology metadata and prepare it using the existing commands with an explicit destination:

```sh
python scripts/prepare_data.py --start 2026-04-01 --end 2026-04-01 --processed-dir /your/private/prepared
```

Use `prepare_sessions.py --help` for the bounded multi-session preparation command, retaining its manifests and per-day normalized events/features. Point `data.processed_root` in the configuration to the prepared research root. Expected layout is `run-YYYY-MM-DD-YYYY-MM-DD/features/YYYY-MM-DD.parquet` and corresponding `events/YYYY-MM-DD/NVDA.parquet` and `CRWV.parquet`. Metadata and required fields are documented in [data/README.md](data/README.md).

The current final configuration also points to an existing private archive for exact historical reconciliation. If supplying different licensed observations without that archive, use the documented `--no-archive` replay option: it still performs causal, cash/inventory and end-of-day checks, but cannot claim a match to the original private ledger. Do not reuse the original reported numbers for different inputs. The frozen narrative generator requires archived comparison cases and fails clearly after a no-archive replay; independently supplied observations can still reproduce the numerical replay tables and figures, but require a separately audited report. Without licensed data, the report, notebooks with saved outputs, figures, summary CSVs and synthetic mathematical tests remain usable.

## Verified performance and interpretation

| Metric | Frozen 500ms result |
|---|---:|
| Examined sessions | 126 |
| Completed trades | {int(p.trades)} |
| Net P&L | ${{p.net_pnl:.2f}} |
| Net / $25,000 | {p.net_return * 100:.3f}% |
| Daily-return Sharpe | {p.sharpe:.2f} |
| Maximum daily-close drawdown | {abs(p.max_drawdown) * 100:.3f}% |
| Win rate | {p.win_rate * 100:.2f}% |
| Net profit factor | {p.profit_factor:.3f} |
| Examined August–September net | ${v.net_pnl:.2f} |
| Same period, doubled explicit costs | ${s.net_pnl:.2f} |

![Monthly net P&L](results/figures/05_monthly_pnl.png)

The primary mean-daily-P&L 95% block-bootstrap interval is **[${p.ci_daily_low:.2f}, ${p.ci_daily_high:.2f}]**. It crosses zero. Results at 100/500/1,000ms remain pooled-positive, but monthly consistency and examined-validation cost robustness fail. Compare [the simple baseline](results/figures/11_baseline.png) and [cost sensitivity](results/figures/10_doubled_costs.png).

All April–September observations were reused during research; October–November also remains previously examined history. No period is relabeled pristine. Current-library multiple-testing adjustment cannot erase earlier/adaptive data snooping. Venue quotes do not prove live fill capture; short locates, routing and impact remain unverified. The drawdown is daily-close, not an intraday guarantee. The appropriate conclusion is a functioning research algorithm with positive selected historical cash P&L, **not a recommendation to deploy live capital**.

## Final artifacts

The five executed notebooks cover market data/EDA, exact strategy mathematics, execution/accounting, performance, and robustness/conclusions. [Presentation materials](presentation/README.md) contain selected high-resolution charts and verified tables, with no slide deck or presentation script. [The final report](reports/FINAL_REPORT.md) includes all definitions, empirical tables, figures, limitations and literature references.

Derived charts and illustrative examples remain subject to the applicable Databento data agreement; this repository grants no right to redistribute licensed records. No GitHub push or remote change is performed by the workflow.
"""
    readme = readme.replace("${p.net_pnl:.2f}", f"${p.net_pnl:.2f}")
    (root / "README.md").write_text(readme)
    public = json.loads((out / "provenance.json").read_text())
    public.pop("source_sha256", None)
    public["source_fingerprints_file"] = "provenance.json (local complete run)"
    (out / "provenance_public.json").write_text(json.dumps(public, indent=2))
    if Path("results/final_holdout/validation_manifest.json").exists():
        from ai_hft.holdout_publication import append_readme

        append_readme()
    print("Portable README, equation bitmaps and public provenance generated.")


if __name__ == "__main__":
    build()
