"""Final academic Markdown report and submission tables, generated from verified ledgers."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import numpy as np
import pandas as pd

from ai_hft.backtest.metrics import block_interval


def markdown(frame: pd.DataFrame, digits: int = 3) -> str:
    def cell(value):
        if pd.isna(value):
            return "—"
        if isinstance(value, (float, np.floating)):
            return f"{value:,.{digits}f}"
        return str(value).replace("|", "/")

    return "\n".join(
        [
            "| " + " | ".join(map(str, frame.columns)) + " |",
            "| " + " | ".join(["---"] * len(frame.columns)) + " |",
        ]
        + [
            "| " + " | ".join(cell(v) for v in row) + " |"
            for row in frame.itertuples(index=False, name=None)
        ]
    )


def generate(output: Path = Path("results/final")) -> None:
    config = json.loads(Path("configs/final_strategy.json").read_text())
    check = json.loads((output / "reconciliation.json").read_text())
    if check["status"] != "passed" or not check.get("cases"):
        raise ValueError(
            "Frozen publication requires private archived comparisons; no-archive replay outputs remain available."
        )
    tables = output / "tables"
    metrics = pd.read_csv(tables / "performance.csv")
    daily = pd.read_csv(output / "private/daily.csv")
    trades = pd.read_csv(output / "private/trades.csv")
    coverage = pd.read_csv(output / "private/coverage.csv")
    market = pd.read_csv(tables / "market_summary.csv")
    primary = metrics.loc[metrics.scenario.eq("ioc_500ms") & metrics.period.eq("all")].iloc[0]
    primary_trades = trades.loc[trades.scenario.eq("ioc_500ms")]
    months = metrics.loc[metrics.scenario.eq("ioc_500ms") & metrics.period.str.match(r"2026-\d\d")]
    scenarios = metrics.loc[metrics.period.eq("all")].copy()
    periods = metrics.loc[
        metrics.period.isin(["development", "examined_validation"])
        & metrics.scenario.isin(["ioc_500ms", "double_cost", "baseline_500ms"])
    ]
    validation = periods.loc[
        periods.period.eq("examined_validation") & periods.scenario.eq("ioc_500ms")
    ].iloc[0]
    stress_validation = periods.loc[
        periods.period.eq("examined_validation") & periods.scenario.eq("double_cost")
    ].iloc[0]
    by_side = pd.read_csv(tables / "direction.csv")
    by_side["direction"] = by_side.side.map({-1: "Short", 1: "Long"})
    comparisons = []
    for label, mask in [
        ("all", daily.date.notna()),
        ("development", daily.date.lt("2026-08-01")),
        ("examined_validation", daily.date.ge("2026-08-01")),
    ]:
        panel = (
            daily.loc[mask].pivot(index="date", columns="scenario", values="net_pnl").sort_index()
        )
        difference = panel.ioc_500ms - panel.baseline_500ms
        lo, hi = block_interval(difference.to_numpy(), config["seed"])
        comparisons.append(
            {
                "period": label,
                "acceptance_net": panel.ioc_500ms.sum(),
                "simple_breakout_net": panel.baseline_500ms.sum(),
                "net_difference": difference.sum(),
                "paired_mean_ci_low": lo,
                "paired_mean_ci_high": hi,
            }
        )
    baseline = pd.DataFrame(comparisons)
    baseline.to_csv(tables / "baseline_comparison.csv", index=False)
    public = [
        "scenario",
        "period",
        "sessions",
        "trades",
        "net_pnl",
        "net_return",
        "sharpe",
        "max_drawdown",
        "gross_pnl",
        "fill_gross_pnl",
        "fees",
        "spread_cost",
        "slippage",
        "borrow_cost",
        "win_rate",
        "profit_factor",
        "holding_seconds",
        "exposure_fraction",
        "ci_daily_low",
        "ci_daily_high",
    ]
    metrics.loc[:, public].to_csv(tables / "verified_performance.csv", index=False)
    report_rows = [
        ["Regular sessions", int(primary.sessions)],
        ["Completed round trips", int(primary.trades)],
        ["Midpoint-reference gross P&L (USD)", primary.gross_pnl],
        ["Executed-price gross P&L (USD)", primary.fill_gross_pnl],
        ["Net P&L (USD)", primary.net_pnl],
        ["Net / fixed capital (%)", primary.net_return * 100],
        ["Daily-return Sharpe", primary.sharpe],
        ["Maximum daily-close drawdown (%)", primary.max_drawdown * 100],
        ["Win rate (%)", primary.win_rate * 100],
        ["Net profit factor", primary.profit_factor],
        ["Mean holding duration (seconds)", primary.holding_seconds],
        ["Time in market (%)", primary.exposure_fraction * 100],
        ["Mean daily net: CI low (USD)", primary.ci_daily_low],
        ["Mean daily net: CI high (USD)", primary.ci_daily_high],
    ]
    performance_summary = pd.DataFrame(report_rows, columns=["Metric", "Verified value"])
    performance_summary.to_csv(tables / "performance_summary.csv", index=False)
    manifest = json.loads((output / "figure_manifest.json").read_text())

    def figure(name):
        return f"![{name}](../results/figures/{name}.png)\n\n*{manifest[name + '.png']}*"

    body = [
        "# Opening-Range Acceptance in NVDA: An Execution-Aware Intraday Trading Study",
        "**Columbia University · Graduate Algorithmic Trading final project · November 2026**\n\nFrozen descriptive strategy; no parameter tuning in finalization. All historical evaluation periods have previously been examined.",
    ]

    def section(title, text):
        body.extend(["## " + title, text])

    section(
        "1. Abstract",
        f"""This project evaluates an NVDA 15-minute opening-range breakout with one-minute acceptance confirmation using purchased Databento Nasdaq TotalView-ITCH data. A frozen, causally aligned, marketable-order simulator is replayed across 126 regular sessions from April 1 through September 30, 2026. The strategy completes {int(primary.trades)} round trips and earns **${primary.net_pnl:.2f} net**, or **{primary.net_return * 100:.3f}%** of a fixed $25,000 capital base, after crossed spreads, commissions, minimum order fees, adverse slippage and modeled short borrow. The daily-return Sharpe is {primary.sharpe:.2f}, and maximum daily-close drawdown is {abs(primary.max_drawdown) * 100:.3f}%. A five-session moving-block bootstrap gives a 95% interval of **[${primary.ci_daily_low:.2f}, ${primary.ci_daily_high:.2f}]** for mean daily net P&L. The interval includes zero. June and August are losing months. Examined August–September net of **${validation.net_pnl:.2f}** becomes **${stress_validation.net_pnl:.2f}** under doubled explicit costs. These results establish a positive selected historical trading outcome under the specified model, not independently demonstrated alpha. The main contribution is a reproducible implementation that reconciles exactly to the archived strategy and exposes the sensitivity of small intraday edges to execution and research selection.""",
    )
    section(
        "2. Introduction and motivation",
        """Nvidia and CoreWeave provide a natural setting for studying AI-infrastructure equities: a hardware supplier and a capital-intensive GPU cloud operator can share broad demand exposure while responding differently to company information and financing conditions. The project initially investigated cross-stock lead–lag, reversal, factor-adjusted dislocation and cointegration. Those experiments did not establish stable, executable predictive relationships. Rather than impose a pairs-trading equilibrium, the final project studies a single-instrument NVDA rule that emerged from the recorded research process.

The question is deliberately narrower than whether technical analysis generally works: **does the frozen opening-range acceptance rule produce economically meaningful net performance under an explicit, causal, venue-quote execution model?** A positive ledger is a necessary accounting outcome, but insufficient evidence of a reusable market anomaly. This report distinguishes marketable fills from predictive midpoint changes, development from previously examined validation, and observed P&L from statistical confidence. The finalization task adds no strategy search, refitting or threshold selection.""",
    )
    section(
        "3. Market microstructure and economic rationale",
        """The opening session combines overnight information assimilation, inventory adjustment and substantial trading activity. A break of the initial observed price range may indicate continued price discovery. Requiring the next minute-end price to remain outside the same boundary is intended to distinguish acceptance from a transient boundary crossing. The mechanism is plausible, not identified as causal by this sample. Both upward and downward breaks are traded using symmetric rules.

Opening-range research by [Holmberg, Lönnbark and Lundström](https://doi.org/10.1016/j.frl.2012.09.001) motivates investigating range expansion; it does not establish profitability for these equities, years or execution costs. [Cont, Kukanov and Stoikov](https://arxiv.org/abs/1011.6402) connect short-horizon price changes to order-book events and depth, motivating explicit liquidity constraints. The selected rule itself does not fit an order-flow model. Queue-imbalance predictability is also distinct from a tradeable spread-crossing edge; no passive queue fill is inferred from MBP-1.

This is an individual-stock directional strategy. Its P&L can reflect market exposure, sample drift and selection. No factor-neutral or market-neutral alpha interpretation is warranted.""",
    )
    section(
        "4. Data description and processing",
        f"""The primary input is the user's purchased **Databento XNAS.ITCH, schema MBP-1**, for NVDA and CRWV. MBP-1 contains top-of-book price/size information and event fields; it is not a consolidated NBBO or a full order-level queue. See the [Databento schema documentation](https://databento.com/docs/schemas/mbp-1) and [clock/type conventions](https://databento.com/docs/conventions/common-fields-enums-types). MBO files and earlier queue studies are preserved, but the final strategy uses marketable orders and does not require a new MBO replay.

There are **126 complete expected equity sessions: 84 April–July development sessions and 42 August–September examined-validation sessions**. The existing cache contains one-second feature grids plus normalized per-instrument events. The final workflow verifies exchange-calendar dates, grid monotonicity and duplicates, quote positivity and spread ordering, quote availability at decision time, and two-second quote-age limits. Source feature files and preparation manifests are fingerprinted. The relevant NVDA event partitions contain {int(coverage.event_records.sum()):,} records in total. Clock checks use the later of exchange and capture time; invalidations remain in the as-of stream, preventing look-through to an older valid book. No market observations are filled with synthetic prices.

{markdown(market)}

Coverage fractions refer to valid one-second quote observations. Venue volume is not total consolidated equity volume. Descriptive price indices use the last valid quote in the final session minute; they are **unadjusted quote-price indices, not total-return indices**. Within-session realized variation excludes missing one-second price changes, so incomplete CRWV coverage can understate its measured variation. No independent corporate-action history or consolidated feed is added. The selected strategy is intraday and never holds overnight.

{figure("13_market_overview")}

{figure("14_opening_liquidity")}

The active repository depends on read-only links to the preserved earlier project's licensed data. The raw DBN files are not modified, duplicated or redistributed. Users without the licensed files can read the report and summary outputs and run synthetic software tests; they cannot independently replay the empirical market history until they supply equivalent licensed inputs.""",
    )
    section(
        "5. Mathematical strategy formulation",
        r"""Let \(m_t=(b_t+a_t)/2\) denote the causally available midpoint at a completed minute endpoint. The frozen opening observation set is **09:31, 09:32, …, 09:45 New York time**. Define

$$
H = \max_{t\in O}m_t,\quad L=\min_{t\in O}m_t,\quad W=10^4\log(H/L).
$$

The rule requires all 15 opening midpoint anchors and \(W\ge10\) basis points. **This is the high–low of minute-end midpoint samples, not the high–low of all prints or quotes in the first 15 minutes.** Finalization preserves that archived definition rather than silently replacing it with a conventional trade-OHLC range.

The first eligible completed minute after 09:45 and no later than 11:30 is the breakout time \(\tau\). It must have a valid quote no older than two seconds, leave enough scheduled session time for the full hold and liquidation buffer, and satisfy either \(m_\tau>H\) or \(m_\tau<L\). Direction is \(s=+1\) for an upward break and \(s=-1\) for a downward break. Acceptance is evaluated once at \(t=\tau+60\) seconds:

$$
A_t=1\{s=1,\ m_t>H\}+1\{s=-1,\ m_t<L\}.
$$

A valid current quote is again required. If acceptance fails, the day is abandoned: the algorithm does **not** search for a later breakout, repeatedly retry entry, or use the subsequent price path to select the better side. At most one entry intent exists in a session.

For sizing, let \(r_j=\log(m_j/m_{j-1})\) on the exact minute grid. The trailing 30-slot estimator is an RMS log-return magnitude, not a demeaned standard deviation:

$$
\widehat\sigma_t=\sqrt{\frac{1}{n_t}\sum_{j\in V_t}r_j^2},\qquad n_t\ge10.
$$

\(V_t\) contains the nonmissing returns in the trailing 30 completed minute slots. This estimate includes the current completed minute and is carried forward causally to the second grid. For a maximum holding horizon \(h=1{,}800\) seconds, the sizing distance and integer quantity are

$$
d_t=\max(0.008,\widehat\sigma_t\sqrt{h/60}),\qquad q_t=\left\lfloor\min\left(75,\frac{10{,}000}{m_t},\frac{25}{m_td_t},0.25\min(B_t,A_t^{size})\right)\right\rfloor.
$$

Here \(B_t,A_t^{size}\) are displayed bid/ask sizes, not the acceptance indicator. A zero quantity means abstention. Full-size displayed liquidity is checked again at order arrival; no partial fill is invented.""",
    )
    section(
        "6. Signal construction",
        f"""The final module is `src/ai_hft/strategy/opening_range.py`, with a frozen configuration in `configs/final_strategy.json`. It has no notebook or mutable research-context dependency. Its minute features preserve missing endpoints rather than using a later valid sample inside a bucket. The first eligible breakout is fixed before confirmation. The acceptance decision is known only at the next completed minute, so no order is placed retrospectively at the breakout boundary.

Signal time, arrival time, quote-observation time and fill time are distinct. The model may use a midpoint as a signal or stop mark, but execution always crosses the appropriate quoted side. All final signal and timing outputs are reconciled against the archived research ledger; the simpler no-confirmation baseline is reconciled as well.

{figure("01_opening_range_example")}

{figure("02_intraday_trade")}

The examples are the earliest completed long and short sessions in the verified ledger, a deterministic choice that does not select the most profitable or aesthetically favorable trade.""",
    )
    section(
        "7. Risk management",
        f"""The account denominator is **$25,000**, with a **$25 sizing-risk budget**, **75-share maximum**, **$10,000 exposure cap**, **25% displayed-depth participation**, and **8bp decision-spread cap**. Stops are 80bp and profit targets 160bp, measured from the entry-arrival **quote midpoint**, exactly as in the archived engine. Stops/targets trigger exit intent; they are not guaranteed fill prices. A nominal $25 sizing budget does not cap realized losses after fees, slippage, price gaps or delayed liquidation.

The strategy closes on the first stop, target, 1,800-second holding-time trigger or session cutoff. Once an exit intent exists, it persists through subsequent execution attempts. There are no signal-reversal or forecast-based exits. The inherited cutoff is the final cached decision timestamp minus 90 seconds; because that last decision precedes the exchange close by one second, the literal cutoff is 91 seconds before close. This small convention is preserved and documented. Entry is allowed only if the full configured holding period fits before that cutoff. The engine also enforces a $125 daily realized-loss entry cutoff; with one intent per day it is seldom binding.

All replay sessions end flat. An unresolved liquidation causes the final pipeline to fail rather than silently exclude the date or assign a favorable closing price. Short trades assume borrow availability and pay modeled borrow cost; actual locates are not verified.

{figure("15_exposure_holding")}""",
    )
    section(
        "8. Backtesting and execution methodology",
        r"""For a decision at \(t\), the base arrival is \(t+500\) ms. The simulator uses the latest eligible Nasdaq book state **already observable at arrival**, via backward-as-of matching. Eligible updates are the inherited A/C/M/R book actions or an invalidation; valid trade-only records do not replace that book state. This exact observation convention is retained, not reinterpreted as a consolidated exchange simulation. The book must be valid, its exchange timestamp no older than two seconds at arrival, and the order no larger than 25% of the relevant displayed arrival-side depth. Otherwise the entry is rejected. There is no wait for a convenient subsequent quote update.

Long entries buy the ask and short entries sell the bid; exits cross the opposite side. Each execution receives 1bp adverse slippage. Fees are \(f(q)=\max(0.008q,0.35)\) dollars per order. A short position pays 10% annualized borrow on entry notional, prorated by actual holding seconds over 365.25 calendar days. These are explicit modeled assumptions, not verified broker-specific historical commissions, funding terms or locates. Slippage is additional to the crossed spread. No maker rebates, midpoint fills or price improvement are assumed.

For signed direction \(s\), quantity \(q\), executed entry/exit prices \(P_e,P_x\), and borrow cost \(B\), net round-trip P&L is

$$
\Pi=sq(P_x-P_e)-f_e-f_x-B.
$$

Entry cash changes by \(-sqP_e-f_e\); inventory becomes \(sq\). Exit cash changes by \(+sqP_x-f_x-B\); inventory returns to zero. Each session's P&L is computed from a fixed starting denominator; profits are not used to compound position sizes. The displayed cumulative equity adds the verified daily cash P&L to $25,000.

Two gross concepts are distinguished. **Executed-price gross P&L** is \(sq(P_x-P_e)\), already including spread and modeled slippage in the prices. **Midpoint-reference gross** uses entry/exit quote midpoints and is only an accounting benchmark. Subtracting crossed spreads, adverse slippage, fees and borrow from that reference reconciles to net. No trade is filled at the midpoint.

The reproducibility workflow reads cached normalized Parquet instead of re-decoding months of DBN data, verifies records, constructs minute features, generates signals, replays five fixed cases, exports cash/inventory and order audits, and reconciles against historical fills. All archived fill clocks, side and share counts must match exactly; numerical prices/costs use a tolerance of $10^{-8}$. Raw-data preparation remains available separately through the original pipeline.""",
    )
    section(
        "9. Experimental design",
        """The selected rule was not an ex-ante independent test. Earlier work had already examined April–July development, August–September exploratory validation and October–November historical evaluation. The autonomous continuation screened 37 signal configurations, including two drift baselines, and evaluated 14 event-replay arms before six explicit sizing/capacity replays. The chosen $25-risk acceptance rule emerged adaptively. The finalization stage fixes it and reproduces its output without a new search.

The earlier NVDA–CRWV lead–lag and short-horizon order-flow models did not produce consistent after-cost prediction. Reversal/dislocation studies lacked adequate stable fills; cointegration did not establish a durable equilibrium. A positive continuation result depended on quote-wait trade membership and lost under arrival-state IOC. The existing studies and failed configurations remain archived rather than omitted from the narrative. They explain why the final project emphasizes execution and uncertainty instead of fitting another complex forecasting model.

April–July results are called **development**; August–September results are **examined validation**. Neither is a pristine holdout for this selected strategy. October–November is preserved as previously examined history and is not newly replayed or relabeled as clean final evidence. Only genuinely new sessions could support a subsequent forward test.

The simple opening-range baseline is an ablation of the acceptance rule, using the same $25 risk, horizon, stop/target, cost model and 500ms IOC. It is a requested comparison, not a newly optimized alternative. All other robustness cases change only prespecified execution assumptions.

"""
        + figure("12_research_funnel"),
    )
    section(
        "10. Empirical results",
        rf"""{markdown(performance_summary)}

Sharpe is \(\sqrt{{252}}\) times mean daily fixed-capital P&L divided by its sample standard deviation (ddof=1), including idle sessions. It is not a forecast or a long-run risk-adjusted alpha estimate. The maximum drawdown is computed from cumulative **daily-close** equity, not from intraday marked positions. Profit factor uses net winning versus losing trade sums. Net return is the actual sample P&L divided by fixed capital; it is not an annualized return.

{figure("03_gross_net_pnl")}

{figure("04_equity_drawdown")}

Monthly outcomes are heterogeneous:

{markdown(months[["period", "trades", "net_pnl", "fees", "win_rate"]])}

{figure("05_monthly_pnl")}

{figure("06_trade_distribution")}

Direction attribution:

{markdown(by_side[["direction", "trades", "net_pnl", "win_rate", "mean_holding_seconds", "mean_entry_notional"]])}

{figure("07_direction")}

{figure("08_cost_attribution")}

These directional components are descriptive; no long-only or short-only strategy was selected using them in finalization. The largest three net trades contribute ${primary_trades.net_pnl.nlargest(3).sum():.2f}, a concentration diagnostic rather than a reason to remove them. The model produces positive pooled net cash, but the modest dollar result and negative months limit an economic claim.""",
    )
    section(
        "11. Execution sensitivity and robustness",
        f"""All fixed cases are recomputed using the same signals and risk parameters. The doubled-cost case doubles per-share commission, minimum order fees and adverse slippage, while keeping spread, latency and depth mechanics unchanged.

{markdown(scenarios[["scenario", "trades", "net_pnl", "fill_gross_pnl", "fees", "slippage"]])}

{figure("09_latency")}

Changing latency alters which orders have sufficient observable depth and can affect exit paths; the differences are not merely deterministic repricing of identical trades. Increasing the risk budget during the original capacity study likewise changed trade membership. Finalization preserves the chosen risk level rather than attributing every improvement solely to fee amortization.

{markdown(periods[["period", "scenario", "trades", "net_pnl", "ci_daily_low", "ci_daily_high"]])}

{figure("10_doubled_costs")}

The pooled doubled-cost result is positive, yet examined-validation P&L is negative. A claim that the strategy is robust to costs based only on the pooled total would conceal this failure.

Baseline comparison, including paired block-bootstrap intervals for the **mean daily difference**:

{markdown(baseline)}

{figure("11_baseline")}

Acceptance changes entry times, position sizes and which sessions trade, so the difference is not a causal estimate of the value of waiting one minute. The baseline and final strategy were both part of examined research history.""",
    )
    section(
        "12. Statistical uncertainty and multiple-testing limitations",
        f"""A moving-block bootstrap resamples consecutive **five-session blocks**, including flat days, with 2,000 replicates and seed {config["seed"]}. The primary 95% interval for mean daily net is [${primary.ci_daily_low:.3f}, ${primary.ci_daily_high:.3f}], which includes zero. This is a marginal, descriptive interval conditional on a selected strategy; it does not undo selection. Within each strategy there is at most one trade per day and no overnight position, limiting mechanical overlapping-trade outcomes. Serial dependence across sessions and shared observations across variants remain.

The research archive also reports a joint centered max-statistic block bootstrap over 43 development portfolios, with no persuasive current-library rejection. That adjustment cannot reconstruct unrecorded or earlier searches, turn adaptive validation into untouched data, or provide a project-wide familywise guarantee. [Bailey and López de Prado](https://davidhbailey.com/dhbpapers/deflated-sharpe.pdf) explain why selecting the largest Sharpe inflates apparent performance; [Bailey and coauthors](https://www.davidhbailey.com/dhbpapers/backtest-prob.pdf) formalize backtest-overfitting concerns. No new deflated-Sharpe or PBO estimate is asserted when the complete historical search process is not known.

Only 73 primary trades across six months, heavy tails, changing volatility and the post-selection choice of risk size restrict inference. Confidence intervals may themselves be unstable under regime shifts. Positive P&L is a verified accounting outcome, whereas the hypothesis of a stable positive expected return remains unestablished.""",
    )
    section(
        "13. Discussion",
        """The strategy's economic story is coherent: a range breach that survives one more completed minute may reflect persistent opening demand rather than a transient quote. The final implementation makes this story operational and measurable without a fitted black box. Nevertheless, the data do not isolate informed trading, and no signed news surprise or market-factor identification supports a causal interpretation.

Execution assumptions matter as much as the chart pattern. Small depth-constrained positions face minimum order fees, slippage and spread costs; an apparently meaningful midpoint move need not be tradeable. The venue-specific IOC approximation is a disciplined historical model, not proof that a real broker would capture displayed liquidity. Routing, impact beyond displayed depth, borrow availability, halts and real acknowledgments remain practical limits. A stop is a trigger, not a guaranteed loss bound.

The standalone rewrite is evaluated by reconciliation rather than by searching for improved performance. The distinction between the sampled-midpoint opening range and a conventional OHLC range, and the literal one-second liquidation convention, are documented instead of silently corrected. Formatting and modularization change source hashes but not the frozen algorithm; pre-final source snapshots and the immutable historical ledger remain available. A user who supplies the licensed cache can reproduce the report from the command line. No raw market data, credentials or remote publication are required to read the submission.""",
    )
    section(
        "14. Conclusion",
        f"""The frozen NVDA opening-range acceptance strategy earns **${primary.net_pnl:.2f} after modeled costs** over the examined April–September 2026 sample, and its full replay matches the archived strategy. It is a complete, configurable and reproducible trading algorithm with explicit risk, causal timing, marketable execution and cash/inventory accounting.

It is **not proven alpha**. The mean-P&L interval crosses zero, June and August lose money, and examined validation fails doubled-cost stress. The appropriate conclusion is a positive historical result with limited statistical and practical support, not a recommendation for live deployment. The project demonstrates how economic hypotheses, precise execution mechanics and honest failure reporting can produce an academically useful trading study even when reliable profitability remains unconfirmed.""",
    )
    section(
        "15. References",
        """1. Databento. [Market by price, MBP-1 schema](https://databento.com/docs/schemas/mbp-1), and [common fields, enums and types](https://databento.com/docs/conventions/common-fields-enums-types). Vendor schema/clock references; purchased XNAS.ITCH files remain local.
2. Cont, R., Kukanov, A. and Stoikov, S. (2014). [The Price Impact of Order Book Events](https://arxiv.org/abs/1011.6402). *Journal of Financial Econometrics*, 12(1), 47–88.
3. Holmberg, U., Lönnbark, C. and Lundström, C. (2013). [Assessing the profitability of intraday opening range breakout strategies](https://doi.org/10.1016/j.frl.2012.09.001). *Finance Research Letters*, 10(1), 27–33.
4. Gould, M. D. and Bonart, J. [Queue Imbalance as a One-Tick-Ahead Price Predictor in a Limit Order Book](https://arxiv.org/abs/1512.03492). Mechanism reference, not evidence of a new passive strategy in this project.
5. Bailey, D. H. and López de Prado, M. (2014). [The Deflated Sharpe Ratio: Correcting for Selection Bias, Backtest Overfitting, and Non-Normality](https://davidhbailey.com/dhbpapers/deflated-sharpe.pdf).
6. Bailey, D. H., Borwein, J. M., López de Prado, M. and Zhu, Q. J. [The Probability of Backtest Overfitting](https://www.davidhbailey.com/dhbpapers/backtest-prob.pdf).
7. Project research archive: [autonomous study](autonomous_research.md), [execution audit](continuation_audit.md), and the source-backed experiment registry under `results/autonomous-summary/`. These record exploratory decisions and failures, not independent confirmations.

**Artifact provenance.** Numerical tables, figure captions, reconciliation checks and source/config fingerprints are generated by `ai_hft.final_project`, `ai_hft.final_figures` and `ai_hft.final_report`. The original outside-workspace project and licensed DBNs are preserved. The final active repository is `~/Documents/Projects/nvda-crwv-hft`.""",
    )
    report = "\n\n".join(body) + "\n"
    Path("reports/FINAL_REPORT.md").write_text(report)
    selected = [
        "01_opening_range_example",
        "02_intraday_trade",
        "03_gross_net_pnl",
        "04_equity_drawdown",
        "05_monthly_pnl",
        "08_cost_attribution",
        "09_latency",
        "10_doubled_costs",
        "11_baseline",
        "12_research_funnel",
    ]
    for name in selected:
        shutil.copy2(
            Path("results/figures") / (name + ".png"),
            Path("presentation/figures") / (name + ".png"),
        )
    for name in ["performance_summary", "verified_performance", "baseline_comparison", "direction"]:
        shutil.copy2(tables / (name + ".csv"), Path("presentation/tables") / (name + ".csv"))
    text = f"""# Final-project presentation materials

**NVDA 15-Minute Opening Range Breakout with One-Minute Acceptance Confirmation**

The project turns an exploratory rule into a reconciled algorithm and transparent execution study. The frozen range is the high–low of 09:31–09:45 minute-end midpoint observations. The next-minute price must remain outside the first breached boundary. One entry intent per day; both directions; $25 sizing risk, 80bp stop, 160bp target and 30-minute maximum hold. Fills cross Nasdaq venue quotes after 500ms with depth, freshness, fee, slippage and borrow assumptions.

Verified pooled result: **${primary.net_pnl:.2f} net**, **{int(primary.trades)} trades**, **{primary.net_return * 100:.3f}%** on $25,000, daily Sharpe **{primary.sharpe:.2f}**, maximum daily-close drawdown **{abs(primary.max_drawdown) * 100:.3f}%**. Mean-daily-net 95% block-bootstrap interval **[${primary.ci_daily_low:.2f}, ${primary.ci_daily_high:.2f}]** crosses zero. June and August lose money. Examined August–September net **${validation.net_pnl:.2f}** becomes **${stress_validation.net_pnl:.2f}** under doubled costs.

All periods have been examined; strategy and risk size were selected through extensive research. Positive historical P&L is verified, but reliable alpha is not. Venue BBO is not NBBO, short locates are assumed, and daily-close drawdown understates intraday risk. No live deployment is recommended from this evidence.

The `figures/` directory contains high-resolution PNGs ready to insert into your own slides. `tables/` contains the complete verified numerical summary and robustness comparisons. No slide deck or presentation script is provided. Read [the final report](../reports/FINAL_REPORT.md) and [repository README](../README.md) for definitions, provenance and reproduction commands. These are derived licensed-data outputs; no bulk market observations or credentials are included.
"""
    Path("presentation/README.md").write_text(text)
    (output / "report_metrics.json").write_text(
        json.dumps(
            {
                "primary": primary.replace({np.nan: None}).to_dict(),
                "reconciliation": check,
                "retuned": False,
            },
            indent=2,
            allow_nan=False,
        )
    )
    if Path("results/final_holdout/validation_manifest.json").exists():
        from ai_hft.holdout_publication import append_main_report, append_presentation

        append_main_report()
        append_presentation()
    print("Final Markdown report and presentation materials generated from reconciled artifacts.")


if __name__ == "__main__":
    generate()
