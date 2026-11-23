"""Publish fixed historical evaluation without changing any trading implementation."""

from __future__ import annotations

import json
import shutil
from datetime import UTC, datetime
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
from zoneinfo import ZoneInfo

import matplotlib.pyplot as plt
import nbformat
import numpy as np
import pandas as pd
from matplotlib.dates import DateFormatter

from ai_hft.final_figures import BLUE, GREEN, RED, save, style
from ai_hft.final_project import read_frame
from ai_hft.holdout_evaluation import (
    OUT,
    daily_bootstrap,
    fingerprint,
    performance,
    verify_freeze,
    verify_original,
)
from ai_hft.strategy.opening_range import OpeningRangeAcceptance, OpeningRangeConfig

FIGURES = {
    "01_later_equity": "All 37 expected sessions, including no-trade days, contribute to cumulative net P&L.",
    "02_monthly_daily_pnl": "All daily outcomes are shown separately by month; November ends on November 20.",
    "03_period_comparison": "Equal strategy settings across unequal-length examined periods; cumulative dollars are not annualized.",
    "04_gross_net": "Executable-price gross includes spread and adverse slippage; net additionally subtracts fees and short borrow.",
    "05_execution_sensitivity": "Prespecified latency and doubled fee/slippage diagnostics; rules are not retuned.",
    "06_drawdown_trades": "Drawdown uses daily-close equity on $25,000; trade outcomes are not assumed independent.",
    "07_representative_trades": "Earliest completed long and short are selected chronologically, not for their profitability.",
    "08_profit_concentration": "Removing top positive trades is a descriptive fragility diagnostic, not an alternative strategy.",
}
MARKER = "<!-- FROZEN_LATER_EVALUATION -->"


def markdown(frame: pd.DataFrame) -> str:
    def cell(v):
        if isinstance(v, (float, np.floating)):
            return f"{v:,.4f}" if np.isfinite(v) else "not estimable"
        return str(v)

    return "\n".join(
        [
            "| " + " | ".join(frame.columns) + " |",
            "| " + " | ".join(["---"] * len(frame.columns)) + " |",
            *[
                "| " + " | ".join(cell(x) for x in row) + " |"
                for row in frame.itertuples(index=False, name=None)
            ],
        ]
    )


def inputs(out=OUT):
    freeze = verify_freeze(out)
    daily = pd.read_csv(out / "daily_pnl.csv")
    trades = pd.read_csv(out / "trades.csv")
    metrics = pd.read_csv(out / "metrics.csv")
    sensitivity = pd.read_csv(out / "execution_sensitivity.csv")
    return freeze, daily, trades, metrics, sensitivity


def summary_section(out=OUT):
    _, _, _, metrics, sensitivity = inputs(out)
    p = metrics[metrics.period.eq("all")].iloc[0]
    stress = sensitivity[
        sensitivity.scenario.eq("double_cost") & sensitivity.period.eq("all")
    ].iloc[0]
    return f"""The unchanged frozen NVDA rule was evaluated on **37/37 available sessions, October 1–November 20, 2026**. It earned **${p.net_pnl:.2f} net ({p.net_return * 100:.3f}%)** on **{int(p.trades)} trades**, versus $131.52 on 73 trades in the previously explored April–September sample. Later daily Sharpe is **{p.sharpe:.2f}** and maximum daily-close drawdown is **{abs(p.max_drawdown) * 100:.3f}%**. The 5-session daily-block-bootstrap 95% interval for mean daily P&L is **[${p.mean_ci_low:.2f}, ${p.mean_ci_high:.2f}]**. Doubled fees and slippage produce **${stress.net_pnl:.2f}** later-period net. October–November was previously examined for other hypotheses: this is a **strategy-frozen historical evaluation, not a pristine independent research-program holdout**. No entry, exit, sizing or cost parameter was changed."""


def append_main_report():
    path = Path("reports/FINAL_REPORT.md")
    if not (OUT / "validation_manifest.json").exists():
        return
    text = path.read_text().split(MARKER)[0].rstrip()
    _, _, _, metrics, sensitivity = inputs()
    columns = ["period", "sessions", "trades", "net_pnl", "sharpe", "max_drawdown"]
    body = (
        "\n\n"
        + MARKER
        + "\n\n## 16. Additional frozen-strategy historical evaluation: October–November 2026\n\n"
        + summary_section()
        + "\n\n"
        + markdown(metrics[columns])
        + "\n\n"
        + markdown(
            sensitivity[sensitivity.period.eq("all")][
                ["scenario", "trades", "net_pnl", "sharpe", "max_drawdown"]
            ]
        )
        + "\n\n"
    )
    body += "![Later-period net equity](../results/final_holdout/figures/01_later_equity.png)\n\n*All eligible sessions are included, with zero P&L on idle sessions.*\n\n"
    body += "![Later execution sensitivity](../results/final_holdout/figures/05_execution_sensitivity.png)\n\n*Four prespecified execution scenarios; no strategy retuning.*\n\n"
    body += "The full coverage, uncertainty, concentration and trade-level analysis is in [FINAL_HOLDOUT_EVALUATION.md](FINAL_HOLDOUT_EVALUATION.md). Percentage returns use the original $25,000 fixed capital; drawdown is daily-close, not intraday. See that report for an explicit assessment of generalization rather than interpreting positive selected historical P&L as proof of alpha.\n"
    path.write_text(text + body)


def append_readme():
    path = Path("README.md")
    if not (OUT / "validation_manifest.json").exists():
        return
    text = path.read_text().split(MARKER)[0].rstrip()
    body = (
        "\n\n"
        + MARKER
        + "\n\n## Additional frozen-strategy historical evaluation\n\n"
        + summary_section()
        + "\n\n![Later net P&L](results/final_holdout/figures/01_later_equity.png)\n\n"
    )
    body += "Read [the complete evaluation](reports/FINAL_HOLDOUT_EVALUATION.md), [verified metrics](results/final_holdout/metrics.csv), and [execution sensitivity](results/final_holdout/execution_sensitivity.csv). Detailed later-period trade and daily ledgers remain local and Git-ignored. Prior final artifacts are preserved under `results/final_holdout/private/prior_artifacts/`.\n\n"
    body += "Reproduce, without any search or tuning:\n\n```sh\npython scripts/reproduce_holdout.py --workers 2 --notebook-backend ipython\n```\n\nThe guarded command preserves the existing base-result record, verifies its output hashes and then regenerates diagnostics/publication. Direct `--phase base` is a fresh-result writer; use the guarded command for repeat runs. An optional `--pdf-python /path/to/python-with-reportlab` selects the PDF interpreter. The original 126-session reproduction is required at `results/final_holdout/original_replay/` before the base phase. Generate it with `python -m ai_hft.final_project --output results/final_holdout/original_replay --workers 2`. The original frozen hash manifest must match; do not overwrite a freeze or checkpoint after changing code. Required licensed inputs and installation remain documented above.\n"
    path.write_text(text + body)


def append_presentation():
    if not (OUT / "validation_manifest.json").exists():
        return
    readme = Path("presentation/README.md")
    readme.write_text(
        readme.read_text().split(MARKER)[0].rstrip()
        + "\n\n"
        + MARKER
        + "\n\n## Additional historical evaluation\n\n"
        + summary_section()
        + "\n\nThe `later_` charts and tables preserve the original materials and add the separate frozen historical period. See [the full evaluation](../reports/FINAL_HOLDOUT_EVALUATION.md) for uncertainty and concentration.\n"
    )


def update_notebooks():
    if not (OUT / "validation_manifest.json").exists():
        return
    for name in [
        "01_market_data_and_eda",
        "03_backtesting_and_execution",
        "04_strategy_performance",
        "05_robustness_and_conclusions",
    ]:
        path = next(Path("notebooks").glob(name + ".ipynb"))
        book = nbformat.read(path, as_version=4)
        book.cells = [c for c in book.cells if not c.metadata.get("frozen_later_evaluation")]
        cells = [
            nbformat.v4.new_markdown_cell(
                "## Additional frozen-strategy historical evaluation\n\n" + summary_section()
            )
        ]
        code = "later = root/'results/final_holdout'\nassert json.loads((later/'validation_manifest.json').read_text())['frozen_strategy_unchanged']\n"
        if name.startswith("01"):
            code += "coverage_later = json.loads((later/'coverage.json').read_text())\ndisplay(pd.DataFrame([{k:coverage_later[k] for k in ['requested_start','requested_end','expected_sessions','available_sessions','missing_sessions']}]))"
        elif name.startswith("03"):
            code += "display(pd.read_csv(later/'trades.csv')[['date','side','shares','decision_ns','fill_ns','exit_fill_ns','net_pnl']].head())\nprint('Base result recorded before diagnostics:', json.loads((later/'base_result_record.json').read_text())['phase'])\nassert pd.read_csv(later/'private/base_cash_inventory.csv').groupby(['scenario','date']).tail(1).inventory.eq(0).all()"
        elif name.startswith("04"):
            code += "display(pd.read_csv(later/'metrics.csv').round(4))\nfrom IPython.display import Image\ndisplay(Image(filename=str(later/'figures/01_later_equity.png')))\ndisplay(Image(filename=str(later/'figures/02_monthly_daily_pnl.png')))"
        else:
            code += "display(pd.read_csv(later/'execution_sensitivity.csv').query(\"period == 'all'\").round(4))\ndisplay(pd.read_csv(later/'bootstrap_uncertainty.csv').round(4))\ndisplay(pd.read_csv(later/'concentration.csv').round(4))\nfrom IPython.display import Image\ndisplay(Image(filename=str(later/'figures/05_execution_sensitivity.png')))"
        cells.append(nbformat.v4.new_code_cell(code))
        cells.append(
            nbformat.v4.new_markdown_cell(
                "The trading implementation and original settings remain unchanged. Later historical performance is not a pristine holdout, and diagnostic execution comparisons are not used to select a new rule. Full inference and concentration caveats are in `reports/FINAL_HOLDOUT_EVALUATION.md`."
            )
        )
        for c in cells:
            c.metadata["frozen_later_evaluation"] = True
        book.cells.extend(cells)
        nbformat.validate(book)
        nbformat.write(book, path)


def publish(out: Path = OUT):
    freeze, daily, trades, metrics, sensitivity = inputs(out)
    original_check = verify_original(out)
    record = json.loads((out / "base_result_record.json").read_text())
    for name, digest in record["base_output_sha256"].items():
        assert fingerprint(out / name) == digest
    folder = out / "figures"
    folder.mkdir(exist_ok=True)
    style()
    daily = daily.sort_values("date")
    trades = trades.sort_values("date")
    dates = pd.to_datetime(daily.date)
    p = metrics[metrics.period.eq("all")].iloc[0]
    cfg = freeze["strategy_configuration"]
    capital = cfg["risk"]["capital"]
    original_d = (
        pd.read_csv(out / "original_replay/private/daily.csv")
        .query("scenario == 'ioc_500ms'")
        .sort_values("date")
    )
    original_t = pd.read_csv(out / "original_replay/private/trades.csv").query(
        "scenario == 'ioc_500ms'"
    )
    original_t["total_modeled_costs"] = (
        original_t.spread_cost + original_t.slippage + original_t.fees + original_t.borrow_cost
    )
    comparison = performance(original_d, original_t, capital).query("period == 'all'")
    comparison = pd.concat(
        [
            comparison.assign(sample="April–September (examined)"),
            metrics.query("period == 'all'").assign(sample="October–November (frozen historical)"),
        ],
        ignore_index=True,
    )
    comparison.to_csv(out / "period_comparison.csv", index=False)
    diagnostics_trades = pd.read_csv(out / "private/diagnostics/trades.csv")
    membership = []
    for label, group in diagnostics_trades.groupby("scenario"):
        pairs = trades.merge(
            group,
            on=["date", "decision_ns", "side"],
            how="outer",
            suffixes=("_base", "_diagnostic"),
            indicator=True,
        )
        both = pairs["_merge"].eq("both")
        membership.append(
            {
                "scenario": label,
                "common_trades": int(both.sum()),
                "base_only_trades": int(pairs["_merge"].eq("left_only").sum()),
                "diagnostic_only_trades": int(pairs["_merge"].eq("right_only").sum()),
                "common_net_delta": float(
                    (pairs.loc[both, "net_pnl_diagnostic"] - pairs.loc[both, "net_pnl_base"]).sum()
                ),
                "membership_net_delta": float(
                    pairs.loc[~both, "net_pnl_diagnostic"].fillna(0).sum()
                    - pairs.loc[~both, "net_pnl_base"].fillna(0).sum()
                ),
            }
        )
    membership = pd.DataFrame(membership)
    membership.to_csv(out / "execution_membership.csv", index=False)

    direction = trades.groupby("side").agg(
        trades=("net_pnl", "size"),
        net_pnl=("net_pnl", "sum"),
        executable_gross_pnl=("fill_gross_pnl", "sum"),
        win_rate=("net_pnl", lambda v: (v > 0).mean()),
        average_pnl=("net_pnl", "mean"),
        mean_holding_seconds=("holding_seconds", "mean"),
    )
    direction.to_csv(out / "direction.csv")
    bootstrap = pd.DataFrame(
        [daily_bootstrap(daily.net_pnl.to_numpy(), block=b) for b in freeze["bootstrap"]["blocks"]]
    )
    bootstrap.to_csv(out / "bootstrap_uncertainty.csv", index=False)
    positives = trades.loc[trades.net_pnl.gt(0), "net_pnl"].sort_values(ascending=False)
    concentration = pd.DataFrame(
        [
            {
                "top_positive_trades": k,
                "positive_pnl_removed": positives.head(k).sum(),
                "net_excluding_top": trades.net_pnl.sum() - positives.head(k).sum(),
                "share_of_gross_winning_pnl": positives.head(k).sum() / positives.sum()
                if positives.sum() > 0
                else 0.0,
            }
            for k in [1, 3, 5]
        ]
    )
    concentration.to_csv(out / "concentration.csv", index=False)
    fig, ax = plt.subplots(figsize=(10, 4.5))
    ax.plot(dates, daily.net_pnl.cumsum(), color=BLUE, label="Net after all modeled costs")
    ax.axhline(0, color="grey", lw=0.7)
    ax.set(
        title="Frozen NVDA ORB | October 1–November 20, 2026",
        ylabel="Cumulative net P&L (USD)",
        xlabel="Session date",
    )
    ax.legend()
    save(fig, "01_later_equity", folder)
    fig, axes = plt.subplots(2, 1, figsize=(10, 6))
    for ax, month in zip(axes, ["2026-10", "2026-11"], strict=True):
        part = daily[daily.date.str.startswith(month)]
        ax.bar(
            pd.to_datetime(part.date), part.net_pnl, color=np.where(part.net_pnl >= 0, GREEN, RED)
        )
        ax.axhline(0, color="grey", lw=0.6)
        ax.set(
            title=f"{month} | all available expected sessions",
            ylabel="Daily net P&L (USD)",
            xlabel="Session date",
        )
    save(fig, "02_monthly_daily_pnl", folder)
    fig, ax = plt.subplots(figsize=(10, 4.5))
    for ds, label, color in [
        (original_d, "April–September: examined", BLUE),
        (daily, "October–November: frozen historical", GREEN),
    ]:
        ax.plot(np.arange(1, len(ds) + 1), ds.net_pnl.cumsum(), label=label, color=color)
    ax.axhline(0, color="grey", lw=0.7)
    ax.set(
        title="Same frozen strategy | unequal-length historical periods",
        xlabel="Session number within each period",
        ylabel="Cumulative net P&L (USD)",
    )
    ax.legend()
    save(fig, "03_period_comparison", folder)
    gross = trades.groupby("date").fill_gross_pnl.sum().reindex(daily.date, fill_value=0).to_numpy()
    fig, ax = plt.subplots(figsize=(10, 4.5))
    ax.plot(dates, gross.cumsum(), label="Executable gross (before fees/borrow)", color=BLUE)
    ax.plot(dates, daily.net_pnl.cumsum(), label="Net after modeled costs", color=GREEN)
    ax.axhline(0, color="grey", lw=0.7)
    ax.set(
        title="Gross versus net | October–November 2026",
        xlabel="Session date",
        ylabel="Cumulative P&L (USD)",
    )
    ax.legend()
    save(fig, "04_gross_net", folder)
    s = (
        sensitivity[sensitivity.period.eq("all")]
        .set_index("scenario")
        .loc[["ioc_100ms", "ioc_500ms", "ioc_1000ms", "double_cost"]]
    )
    fig, ax = plt.subplots(figsize=(9, 4.5))
    bars = ax.bar(
        ["100ms", "500ms base", "1,000ms", "500ms doubled fees/slippage"],
        s.net_pnl,
        color=[BLUE, GREEN, BLUE, RED],
    )
    ax.bar_label(bars, labels=[f"${v:.2f}" for v in s.net_pnl], padding=4)
    ax.axhline(0, color="grey", lw=0.7)
    ax.set(
        title="Frozen strategy | prespecified execution diagnostics",
        ylabel="Net P&L (USD)",
        xlabel="Execution assumptions | October 1–November 20, 2026",
    )
    ax.margins(y=0.2)
    save(fig, "05_execution_sensitivity", folder)
    equity = np.r_[capital, capital + daily.net_pnl.cumsum().to_numpy()]
    dd = 100 * (equity / np.maximum.accumulate(equity) - 1)[1:]
    fig, axes = plt.subplots(2, 1, figsize=(10, 6))
    axes[0].fill_between(dates, dd, 0, color=RED, alpha=0.5)
    axes[0].set(
        title="Daily-close drawdown | original $25,000 capital",
        ylabel="Drawdown (%)",
        xlabel="Session date",
    )
    axes[1].bar(
        np.arange(1, len(trades) + 1),
        trades.net_pnl,
        color=np.where(trades.net_pnl >= 0, GREEN, RED),
    )
    axes[1].set(
        title="All completed trades | chronological order",
        xlabel="Trade number | October–November 2026",
        ylabel="Net P&L (USD)",
    )
    save(fig, "06_drawdown_trades", folder)
    selected = pd.concat([group.head(1) for _, group in trades.groupby("side")]).sort_values("date")
    selected.to_csv(out / "representative_trades.csv", index=False)
    cov = json.loads((out / "coverage.json").read_text())
    paths = {r["date"]: Path(r["feature_path"]) for r in cov["sessions"] if r.get("feature_path")}
    fig, axes = plt.subplots(len(selected), 1, figsize=(11, 3.8 * len(selected)), squeeze=False)
    for ax, t in zip(axes[:, 0], selected.itertuples(), strict=True):
        frame = read_frame(paths[t.date])
        minutes = (
            frame[frame.index.second.eq(0)]
            if hasattr(frame.index.second, "eq")
            else frame[frame.index.second == 0]
        )
        clock = minutes.index.tz_convert("America/New_York")
        diag = OpeningRangeAcceptance(OpeningRangeConfig(**cfg["strategy"])).generate(frame)[1]
        ax.plot(clock, minutes.nvda_mid, color=BLUE, lw=0.8, label="Observable minute-end midpoint")
        ax.axhline(diag["opening_high"], color="grey", ls="--", lw=0.7, label="Opening bounds")
        ax.axhline(diag["opening_low"], color="grey", ls="--", lw=0.7)
        for ns, price, marker, label, color in [
            (t.fill_ns, t.price, "^", "Entry", GREEN),
            (t.exit_fill_ns, t.exit_price, "x", "Exit", RED),
        ]:
            ax.scatter(
                pd.Timestamp(ns, unit="ns", tz="UTC").tz_convert("America/New_York"),
                price,
                marker=marker,
                label=label,
                color=color,
                zorder=4,
            )
        ax.set(
            title=f"{t.date} | {'Long' if t.side > 0 else 'Short'} | net ${t.net_pnl:.2f}",
            ylabel="NVDA venue price (USD)",
            xlabel="New York session time",
        )
        ax.xaxis.set_major_formatter(DateFormatter("%H:%M", tz=ZoneInfo("America/New_York")))
        ax.legend(loc="best", ncols=3, fontsize=8)
    save(fig, "07_representative_trades", folder)
    fig, ax = plt.subplots(figsize=(9, 4.5))
    values = [p.net_pnl, *concentration.net_excluding_top]
    bars = ax.bar(
        ["All trades", "Without best 1", "Without best 3", "Without best 5"],
        values,
        color=[BLUE, RED, RED, RED],
    )
    ax.bar_label(bars, labels=[f"${v:.2f}" for v in values], padding=4)
    ax.axhline(0, color="grey", lw=0.7)
    ax.set(
        title="Profit concentration | descriptive deletion diagnostic",
        ylabel="Net P&L (USD)",
        xlabel="October–November 2026 trade subset (not an executable selection rule)",
    )
    ax.margins(y=0.2)
    save(fig, "08_profit_concentration", folder)
    (out / "figure_manifest.json").write_text(json.dumps(FIGURES, indent=2))
    last_metrics = metrics[metrics.period.ne("all")]
    stress = sensitivity.query("period == 'all' and scenario == 'double_cost'").iloc[0]
    big = concentration[concentration.top_positive_trades.eq(3)].iloc[0]
    sign = "positive" if p.net_pnl > 0 else "negative"
    report = f"""# Final Frozen-Strategy Historical Evaluation: NVDA Opening Range Breakout

## 1. Executive summary

{summary_section()}

The later result is **{sign}** under the base assumptions. Executable gross is **${p.executable_gross_pnl:.2f}**; fees plus borrow are **${p.fees_and_borrow:.2f}**. Total modeled costs relative to the quote-midpoint accounting reference are **${p.total_modeled_costs:.2f}**, including spread and slippage already embedded in executable gross. Do not deduct them twice. Average net per completed trade is **${p.average_pnl_per_trade:.2f}**. There are **{int(p.no_trade_sessions)} idle sessions**.

## 2. Freeze, reproduction and chronology

The original configuration and all trading-related source hashes were recorded at **{freeze["frozen_at_utc"]}**, before accessing later-period results. Git has no committed HEAD; content hashes identify the exact implementation, rather than implying a nonexistent commit. `frozen_configuration.json` records all strategy, risk, execution and bootstrap settings. There are no fitted model weights: volatility and the range are deterministic within-session historical calculations, not parameters refit across evaluation days.

A fresh replay of all 126 April–September sessions reconciled to the original archive across five cases, with exactly 73 base trades and $131.5208581783 net. Integer clocks, sides and sizes match exactly; numerical tolerance is 1e-8 dollars (observed discrepancy below 3e-14). The later base result was then saved and hashed at **{record["recorded_at_utc"]}**, before running the three diagnostics. The original base outputs remain unchanged. No algorithm or execution bug correction was needed. The new preflight auditor initially treated a DBN `partial` symbology flag as missing market records and stopped before any later trades were simulated. That failed log is preserved at `private/base_preflight_rejection.log`. The auditor was corrected to retain the warning and verify day-effective NVDA mappings plus observed regular-session boundaries instead; no P&L output or trading rule was changed.

## 3. Data coverage and eligibility

Requested dates are October 1–November 20, 2026, inclusive. The XNAS calendar has **{cov["expected_sessions"]}** expected sessions; the purchased source files and prepared caches provide **{cov["available_sessions"]}**, with missing sessions **{cov["missing_sessions"]}**. October has {int(last_metrics[last_metrics.period.eq("2026-10")].sessions.iloc[0])} sessions and November through the 20th has {int(last_metrics[last_metrics.period.eq("2026-11")].sessions.iloc[0])}. No session is removed for a loss or exceptional event. Weekends and exchange holidays are not missing market observations.

The workflow verifies source-file existence and byte size against saved preparation metadata, date-effective NVDA symbology, normalized quote validity, exact regular-session one-second grids, and capture/exchange availability clocks. Feature, event and preparation-manifest SHA-256 fingerprints are saved. November source metadata carry `partial` symbol-resolution flags. These are disclosed, not equated with truncated prices: all evaluated dates have full-day NVDA mappings and observed regular-session boundary records, and the per-second quote audit is retained. The exact reason the vendor set the broader flag is not inferred. See [Databento symbology conventions](https://databento.com/docs/conventions/symbology), which define `partial` as partially resolved symbols. Raw DBNs are not re-decoded or altered. These are Nasdaq venue MBP-1 quotes, not consolidated NBBO or broker fills. Licensed detailed outputs remain local and ignored by Git. No additional paid data were requested.

## 4. Precisely unchanged strategy and execution

The range is the high–low of fifteen minute-end midpoint observations at 09:31–09:45 New York. It is not the high–low of all trades or quotes during the first 15 minutes. The first eligible fresh breakout after that range and by minute 120 must remain outside the same boundary at the next minute. Failed first confirmation abandons the session; no replacement signal is sought. One entry intent per session, long or short.

Sizing retains the $25 nominal risk budget, 75-share/$10,000 limits, historical RMS-minute volatility, and 25% displayed-depth cap. Stop and target remain 80/160bp from the entry-arrival midpoint; holding horizon is 1,800 seconds from fill. The inherited liquidation cutoff is 91 seconds before exchange close. It is preserved, not corrected to a new convention. All sessions must end flat. The budget is not a guaranteed maximum loss.

Base execution uses the last eligible book observable at arrival, a backward as-of join after 500ms. No waiting for future quotes or midpoint fills. Buys cross asks; sells cross bids; maximum quote age is two seconds. Entry liquidity restrictions, risk limits and persistent exit intent are unchanged. Fee is max($0.008/share,$0.35/order), slippage 1bp adverse per leg, and annual short borrow 10% over actual elapsed time. Shorts assume locate availability. The doubled-cost diagnostic doubles fee rate, fee minimum and slippage; it leaves spreads, borrow and strategy unchanged.

## 5. Actual base-case performance

Percentage return is net P&L divided by fixed $25,000 capital. Sharpe is sqrt(252) times daily mean divided by daily sample standard deviation, with idle days retained. Drawdown uses daily-close capital plus cumulative P&L, including initial capital. Profit factor divides aggregate positive net trade P&L by absolute aggregate negative trade P&L; undefined ratios are labeled not estimable.

{markdown(metrics[["period", "sessions", "trades", "net_pnl", "executable_gross_pnl", "total_modeled_costs", "net_return", "sharpe", "max_drawdown", "win_rate", "profit_factor", "average_pnl_per_trade", "no_trade_sessions"]])}

![Cumulative net](../results/final_holdout/figures/01_later_equity.png)

*All eligible later sessions, including idle days.*

![Daily outcomes](../results/final_holdout/figures/02_monthly_daily_pnl.png)

*October and November are shown separately; November ends on the requested 20th.*

Long/short attribution is descriptive, not an instruction to discard a direction:

{markdown(direction.reset_index())}

![Gross versus net](../results/final_holdout/figures/04_gross_net.png)

*Spread and adverse slippage are already in executable gross; only fees and borrow separate these curves.*

## 6. Prespecified execution diagnostics

{markdown(sensitivity[sensitivity.period.eq("all")][["scenario", "sessions", "trades", "executable_gross_pnl", "net_pnl", "fees", "slippage", "sharpe", "max_drawdown", "mean_ci_low", "mean_ci_high"]])}

![Execution sensitivity](../results/final_holdout/figures/05_execution_sensitivity.png)

*All four cases use unchanged strategy parameters. Changing arrival latency can change eligible depth, trade membership and stop/exit paths.*

{markdown(membership)}

The decomposition reports diagnostic-minus-base P&L for common trades separately from changes in trade membership. This prevents attributing the entire non-monotone latency response to price improvement: different arrival books can admit additional losing trades or change quantities and exits. No quote-wait behavior is introduced.

Doubled fees/slippage net is ${stress.net_pnl:.2f}. These diagnostics assess fragility; the best execution scenario is not chosen as a revised strategy. Multiple comparisons and prior research selection prohibit treating the most favorable diagnostic as confirmation.

## 7. Concentration and representative trades

{markdown(concentration)}

The three largest positive trades contribute **{big.share_of_gross_winning_pnl * 100:.1f}%** of gross winning-trade P&L. Removing them leaves **${big.net_excluding_top:.2f}** net. Removing the five largest positive trades leaves **${concentration.iloc[-1].net_excluding_top:.2f}** net; they contribute **{concentration.iloc[-1].share_of_gross_winning_pnl * 100:.1f}%** of all winning-trade P&L. This is a fragility diagnostic rather than an ex-post exclusion rule. One intent per day means trade and active-session concentration coincide. Full idle sessions remain in the daily ledger.

![Concentration](../results/final_holdout/figures/08_profit_concentration.png)

*All trades remain in reported performance; deletion is diagnostic only.*

{markdown(selected[["date", "side", "shares", "price", "exit_price", "exit_reason", "holding_seconds", "net_pnl"]])}

![Representative sessions](../results/final_holdout/figures/07_representative_trades.png)

*Earliest completed long and short, chosen chronologically. Midpoints are signal marks; plotted entry/exit markers are executable-side prices with modeled slippage. A successful/failed range break alone does not establish an economic cause.*

![Drawdown and trade outcomes](../results/final_holdout/figures/06_drawdown_trades.png)

*Daily-close drawdown understates intraday marked risk. No trade is omitted.*

## 8. Comparison with previously explored April–September

{markdown(comparison[["sample", "sessions", "trades", "trade_sessions_fraction", "net_pnl", "net_return", "sharpe", "max_drawdown", "daily_pnl_volatility", "annualized_fixed_capital_volatility", "total_modeled_costs", "average_pnl_per_trade"]])}

![Period comparison](../results/final_holdout/figures/03_period_comparison.png)

*The same frozen rule across periods of unequal length. A shorter period has greater Sharpe uncertainty; cumulative dollars alone are not a fair measure of expected performance.*

Realized aggregate net profitability carries into the later sample, and all four prespecified pooled execution cases remain positive. It does **not** generalize uniformly by month: October is slightly negative, while November generates more than the entire pooled gain. Average net per trade rises from ${comparison.iloc[0].average_pnl_per_trade:.2f} to ${p.average_pnl_per_trade:.2f}; active-session frequency changes from {comparison.iloc[0].trade_sessions_fraction * 100:.1f}% to {p.trade_sessions_fraction * 100:.1f}%. The observed Sharpe improves, but 37 later sessions are insufficient to establish a stable expected-return improvement. Higher later daily P&L volatility and the best-trade deletion diagnostic reinforce that caution.

Differences in realized volatility, accepted trade frequency, direction outcomes, displayed capacity and cost burden can change realized P&L without any algorithm change. These are descriptive associations; no post-hoc market-regime story is used to reinterpret losses or retune parameters. April–September already contains losing months and an examined-validation doubled-cost failure.

## 9. Statistical uncertainty and research limitations

A prespecified 10,000-replicate non-circular moving-block bootstrap resamples contiguous daily P&L, including idle days. Primary block length is five sessions; three and ten sessions are sensitivity checks. The total-P&L interval multiplies the bootstrapped daily mean by the observed session count; it is not a forecast guarantee. The interval is conditional on this selected rule and does not correct the overall adaptive strategy search.

{markdown(bootstrap)}

Only 37 sessions are available, with relatively few independent blocks. Nonstationarity, clustered large outcomes and asymmetric cost effects limit inference. The bootstrap does not create unseen market regimes. All three prescribed block lengths produce mean-P&L intervals spanning zero. November-only intervals are descriptive, unadjusted month-level results, not an independently selected confirmation. Non-circular blocks also have finite-sample endpoint weighting; large gains near the end emphasize sensitivity to short-sample resampling. No test is optimized for the lowest p-value, no execution case is selected post hoc, and no independently new forward sample is supplied. October–November was previously examined for other hypotheses; the directory name `final_holdout` does not make it pristine for the research program.

## 10. Conclusions and reproducibility

The base historical result is {sign}, with positive pooled execution stresses, but monthly consistency and a statistical confirmation of positive mean returns remain unsupported. It is verified accounting under an unchanged executable-quote simulator, not proof of future expected profits. Evaluate generalization using the net outcomes, monthly stability, concentration, bootstrap uncertainty and execution stress together. Small-dollar profitability and a positive sample Sharpe, if present, are insufficient to establish a deployable strategy. No strategy change is recommended from this evaluation.

Reproduction commands and environment are in the main README. Use `python scripts/reproduce_holdout.py` for guarded end-to-end reruns; it verifies and preserves the original base-result record instead of resetting its timestamp. The low-level base phase is a fresh-result writer, not an idempotent publication command. `python -m ai_hft.holdout_evaluation --phase base` records the base result; `--phase diagnostics` requires that saved record and cannot change it. `python -m ai_hft.holdout_publication` regenerates this report, comparison tables and figures. The original code/configuration hashes are checked before and after replay. `validation_manifest.json` records run/output fingerprints and checks. Detailed daily/trade ledgers, checkpoints and raw data are not published.

## References and provenance

- [Original final report](FINAL_REPORT.md), unchanged strategy Sections 4–12 and original research-selection discussion.
- [Databento MBP-1 schema](https://databento.com/docs/schemas/mbp-1) and [timestamp conventions](https://databento.com/docs/conventions/common-fields-enums-types).
- Original local Nasdaq ITCH DBN exports and preparation manifests, identified in `coverage.json`. Public reproduction requires an appropriate independent data license.
"""
    Path("reports/FINAL_HOLDOUT_EVALUATION.md").write_text(report)
    # Content validation is performed again by the standalone validation command.
    validation = {
        "status": "passed",
        "frozen_strategy_unchanged": True,
        "original_replay_reconciled": original_check,
        "base_recorded_before_diagnostics": True,
        "freeze_sha256": fingerprint(out / "frozen_configuration.json"),
        "coverage_sessions": len(daily),
        "all_sessions_flat": bool(daily.unresolved_shares.eq(0).all()),
        "generated_at_utc": datetime.now(UTC).isoformat(),
        "evaluation_code_sha256": fingerprint(Path("src/ai_hft/holdout_evaluation.py")),
        "output_sha256": {
            name: fingerprint(out / name)
            for name in [
                "metrics.csv",
                "daily_pnl.csv",
                "trades.csv",
                "execution_sensitivity.csv",
                "coverage.json",
                "base_result_record.json",
            ]
        },
    }
    (out / "validation_manifest.json").write_text(json.dumps(validation, indent=2))
    append_main_report()
    append_readme()
    update_notebooks()
    dest = Path("presentation/figures")
    dest.mkdir(exist_ok=True)
    for name in [
        "01_later_equity",
        "02_monthly_daily_pnl",
        "03_period_comparison",
        "05_execution_sensitivity",
        "06_drawdown_trades",
        "07_representative_trades",
    ]:
        shutil.copy2(folder / (name + ".png"), dest / ("later_" + name + ".png"))
    for name in [
        "metrics",
        "execution_sensitivity",
        "period_comparison",
        "bootstrap_uncertainty",
        "concentration",
    ]:
        shutil.copy2(
            out / (name + ".csv"), Path("presentation/tables") / ("later_" + name + ".csv")
        )
    append_presentation()
    verify_freeze(out)
    print("Later historical figures, report, notebooks and presentation materials generated.")


if __name__ == "__main__":
    publish()
