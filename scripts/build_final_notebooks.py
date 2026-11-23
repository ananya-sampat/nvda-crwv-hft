"""Create five ordered final notebooks. Expensive replay/processing stays outside cells."""

from pathlib import Path

import nbformat

ROOT = Path(__file__).resolve().parents[1]
SETUP = """from pathlib import Path
import sys
root = Path.cwd() if (Path.cwd()/"configs/final_strategy.json").exists() else Path.cwd().parent
sys.path.insert(0, str(root/"src"))
import json
import pandas as pd
from IPython.display import display
from ai_hft.notebook_support import table, private_table, figure
assert json.loads((root/"results/final/reconciliation.json").read_text())["status"] == "passed"
"""


def write(name, sections):
    cells = [nbformat.v4.new_code_cell(SETUP)]
    cells = [nbformat.v4.new_markdown_cell(sections[0][1])] + cells
    for kind, source in sections[1:]:
        cells.append(
            nbformat.v4.new_markdown_cell(source)
            if kind == "md"
            else nbformat.v4.new_code_cell(source)
        )
    nb = nbformat.v4.new_notebook(cells=cells)
    nb.metadata.kernelspec = {
        "name": "python3",
        "display_name": "Python 3 (project environment)",
        "language": "python",
    }
    nbformat.validate(nb)
    nbformat.write(nb, ROOT / "notebooks" / (name + ".ipynb"))


def main():
    write(
        "01_market_data_and_eda",
        [
            (
                "md",
                "# 01 — Market Data and Exploratory Analysis\n\n**Question:** what do the available venue records let us observe? This notebook reads actual prepared Databento artifacts; it never downloads data or manufactures a price path. The original DBNs remain unchanged and licensed. All April–September 2026 sessions have been examined; nothing here is pristine out of sample.",
            ),
            (
                "md",
                "## Source, coverage and availability\n\nThe purchased XNAS.ITCH MBP-1 feed contains Nasdaq venue quotes and events for NVDA and CRWV. One-second features are sampled using the later of exchange and capture clocks. Invalidations and missing quotes are preserved. The final replay checks 126 exchange sessions, causal availability and quote validity. Raw processing is outside the notebook.\n\nThe final strategy trades NVDA; CRWV remains economic context. MBP-1 does not establish queue priority, NBBO liquidity or guaranteed live fills.",
            ),
            (
                "code",
                "display(table('market_summary').round(4))\ncoverage = private_table('coverage')\ndisplay(coverage[['date','decision_seconds','nvda_valid_quote_fraction','crwv_valid_quote_fraction']].head())\nprint('Verified regular sessions:', len(coverage))",
            ),
            (
                "md",
                "## Price, volatility and volume\n\nThe price panel is an unadjusted end-of-session quote index. It is not an adjusted total-return index. Within-session realized variation omits unavailable changes and can be understated when quote coverage is incomplete. Volume is Nasdaq venue volume, not consolidated market volume.",
            ),
            ("code", "figure('13_market_overview')"),
            (
                "md",
                "## Why study the opening?\n\nOpening trading activity and changing quoted spreads motivate a price-discovery hypothesis. The profile below is descriptive and is not fitted to the final signal. Shading marks the first 15 minutes. Greater volume is not itself evidence of profitable predictability.",
            ),
            ("code", "figure('14_opening_liquidity')"),
            (
                "md",
                "## Data limitations\n\nNo consolidated quote/routing history, independently verified short locates, or new corporate-action feed is added. MBO and earlier queue studies remain archived, but the final rule uses crossed venue quotes. A reader without licensed data can inspect these derived results and run synthetic tests; empirical replay requires the prepared cache or independently supplied equivalent data.",
            ),
        ],
    )
    write(
        "02_strategy_and_mathematics",
        [
            (
                "md",
                "# 02 — Trading Strategy and Mathematical Framework\n\n**Frozen strategy:** NVDA 15-minute opening-range breakout with one-minute acceptance. No tuning or refitting occurs in these notebooks.",
            ),
            (
                "md",
                r"""## Exact range and confirmation

For available minute-end midpoints $m_t$, let $O=\{09{:}31,\ldots,09{:}45\}$ in New York time:

$$H=\max_{t\in O}m_t,\quad L=\min_{t\in O}m_t,\quad W=10^4\log(H/L).$$

All 15 anchors are required and $W\ge10$ bp. This preserves the archived **minute-end midpoint** definition; it is not the high/low of every trade or quote.

The first fresh minute endpoint beyond the boundary before 11:30 sets direction. At the next minute endpoint, price must remain beyond that **same** boundary. If confirmation fails, abandon the day; do not select a later successful breakout. At most one entry intent per session. Long and short logic are symmetric.""",
            ),
            (
                "code",
                "config = json.loads((root/'configs/final_strategy.json').read_text())\ndisplay(pd.Series(config['strategy'], name='Frozen signal parameters'))\nfrom ai_hft.strategy.opening_range import OpeningRangeAcceptance, OpeningRangeConfig\nstrategy = OpeningRangeAcceptance(OpeningRangeConfig(**config['strategy']))\nprint('Standalone module:', strategy.__class__.__module__)",
            ),
            (
                "md",
                r"""## Volatility, quantity and exits

The sizing input is RMS minute log-return magnitude over 30 completed slots, with at least 10 nonmissing returns:

$$\hat\sigma_t=\sqrt{n_t^{-1}\sum_{j\in V_t}(\Delta\log m_j)^2}.$$

For $h=1800$ seconds:

$$d_t=\max(0.008,\hat\sigma_t\sqrt{h/60}),\quad q_t=\left\lfloor\min\left(75,10000/m_t,25/(m_td_t),0.25\min(B_t,A_t)\right)\right\rfloor.$$

The $25 is a nominal sizing budget, not a guaranteed loss cap. An 80bp stop, 160bp target, 30-minute holding timeout and session cutoff trigger exit intent from the entry-arrival quote midpoint. Actual exits cross available quotes after latency; they are not guaranteed at the trigger price. Full arrival depth is checked again. All completed historical sessions end flat.""",
            ),
            (
                "code",
                "display(pd.Series(config['risk'], name='Frozen risk controls'))\nfigure('01_opening_range_example')",
            ),
            (
                "md",
                "## Real opposite-direction example and intuition\n\nThe earliest completed long and short examples are selected deterministically, not by profit. Persistent opening demand is the economic hypothesis; these pictures do not identify informed trading or prove a causal mechanism.",
            ),
            ("code", "figure('02_intraday_trade')"),
        ],
    )
    write(
        "03_backtesting_and_execution",
        [
            (
                "md",
                "# 03 — Backtesting and Execution\n\n**Question:** how does a completed signal become a cash-accounted trade? Reconciliation is a requirement, not an assumed consequence of a plotted signal.",
            ),
            (
                "md",
                "## Decision, arrival and observable book\n\nBase arrival is decision + 500ms. Backward-as-of IOC uses the latest eligible book state already observable at arrival, with a two-second freshness limit. Invalidations block stale look-through. Full quantity must fit within 25% of displayed opposite-side depth; otherwise entry fails. There is no wait for a favorable future update.\n\nBuy fills use ask plus 1bp adverse slippage; sell fills use bid minus 1bp. Per-leg commission is max($0.008 × shares, $0.35). Short borrow is modeled at 10% annually over actual holding seconds. These are assumptions, not verified broker/borrow contracts.",
            ),
            (
                "code",
                "config = json.loads((root/'configs/final_strategy.json').read_text())\ndisplay(pd.Series(config['execution'], name='Execution model'))\nchecks = json.loads((root/'results/final/reconciliation.json').read_text())\ndisplay(pd.DataFrame(checks['cases']))\nprint('Maximum accounting residual:', checks['max_accounting_residual'])\nprint('All sessions end flat:', checks['eod_inventory_zero'])",
            ),
            (
                "md",
                r"""## Cash, inventory and P&L

For side $s$, quantity $q$, executed entry/exit prices $P_e,P_x$ and borrow $B$:

$$C_e=C_0-sqP_e-f_e,\quad I_e=sq,$$
$$C_x=C_e+sqP_x-f_x-B,\quad I_x=0,$$
$$\Pi=sq(P_x-P_e)-f_e-f_x-B.$$

Midpoint-reference gross P&L is only an accounting benchmark. Executed-price gross already includes the crossed spread and modeled slippage; fees/borrow then reduce it to net. A stop triggers an order; it does not supply an automatic midpoint fill. Unresolved inventory fails the empirical run instead of being silently discarded.""",
            ),
            (
                "code",
                "trades = private_table('trades').query(\"scenario == 'ioc_500ms'\")\ndisplay(trades[['date','side','shares','price','exit_price','exit_reason','fees','borrow_cost','net_pnl']].head().round(4))\ncash = private_table('cash_inventory').query(\"scenario == 'ioc_500ms'\")\ndisplay(cash.head(6).round(4))\nassert cash.query(\"order == 'exit'\").inventory.eq(0).all()",
            ),
            ("code", "figure('08_cost_attribution')"),
            (
                "md",
                "## Coverage and timing audit\n\nThe CLI recomputes the strategy from cached features and actual normalized event quotes. Archived membership and integer nanosecond clocks are compared exactly; costs and prices use a $1e−8 tolerance. The notebooks read those expensive checks rather than replaying event history.",
            ),
            (
                "code",
                "causal = private_table('causal_execution_checks')\nassert causal.causal.all()\nprint('Verified causal execution-leg checks:', len(causal))",
            ),
        ],
    )
    write(
        "04_strategy_performance",
        [
            (
                "md",
                "# 04 — Strategy Performance\n\n**Interpretation:** these are actual reconciled simulated outcomes on examined history, not proof of future profitability. The account denominator is fixed at $25,000; position sizes do not reinvest accumulated profits.",
            ),
            ("code", "display(table('performance_summary').round(4))"),
            (
                "md",
                "## Gross versus net and drawdown\n\nExecuted-price gross includes spread/slippage in the entry/exit prices. Net also deducts commissions and borrow. Drawdown below is measured at daily closes, so it understates possible intraday marked risk.",
            ),
            ("code", "figure('03_gross_net_pnl')\nfigure('04_equity_drawdown')"),
            (
                "md",
                "## Daily and monthly outcomes\n\nFlat sessions remain in the Sharpe calculation and bootstrap. Monthly losses are retained; June and August are not removed.",
            ),
            (
                "code",
                "daily = private_table('daily').query(\"scenario == 'ioc_500ms'\")\ndisplay(daily[['date','completed_trades','net_pnl']].head(10))\nperformance = table('performance')\ndisplay(performance.query(\"scenario == 'ioc_500ms'\").loc[lambda x: x.period.str.match(r'2026-\\d\\d'), ['period','trades','net_pnl','win_rate','profit_factor']].round(4))\nfigure('05_monthly_pnl')\nfigure('06_trade_distribution')",
            ),
            (
                "md",
                "## Direction, exposure and holding periods\n\nDirection attribution is descriptive and is not used to choose a new long-only or short-only strategy. Exposure is constrained by volatility risk and displayed depth.",
            ),
            (
                "code",
                "display(table('direction').round(4))\nfigure('07_direction')\nfigure('15_exposure_holding')",
            ),
        ],
    )
    write(
        "05_robustness_and_conclusions",
        [
            (
                "md",
                "# 05 — Robustness, Limitations and Conclusions\n\nThe selected candidate earns positive pooled net P&L under its base model, but the robustness evidence does not establish deployable alpha.",
            ),
            (
                "md",
                "## Latency and cost sensitivity\n\nThe same frozen rule is replayed at 100/500/1,000ms. Arrival depth and exit paths change, so these are not merely identical trades repriced at different latency. Doubled costs double per-share fees, order minimums and adverse slippage. Pooled positivity must not hide negative examined-validation stress results.",
            ),
            (
                "code",
                "performance = table('performance')\ndisplay(performance.query(\"period == 'all'\")[['scenario','trades','net_pnl','sharpe','max_drawdown','ci_daily_low','ci_daily_high']].round(4))\nfigure('09_latency')\nfigure('10_doubled_costs')",
            ),
            (
                "md",
                "## Baseline and research funnel\n\nThe simple first-breakout baseline uses the same $25 sizing risk and 500ms execution, but no extra acceptance minute. Waiting changes price, quantity and traded sessions; the P&L difference is not a causal treatment effect. Thirty-seven signal configurations and six capacity replays preceded final selection. These are dependent research variants, not independent discoveries.",
            ),
            (
                "code",
                "display(table('baseline_comparison').round(4))\nfigure('11_baseline')\nfigure('12_research_funnel')",
            ),
            (
                "md",
                "## Statistical uncertainty and conclusion\n\nA five-session, 2,000-replicate moving-block bootstrap includes idle days and preserves short-run serial dependence. The primary mean-daily-net 95% interval crosses zero. Current-library max-statistic correction cannot erase prior/adaptive data snooping. April–July is development; August–September is previously examined validation; October–November remains examined history. None is a pristine holdout for this selected rule.\n\nNo factor-neutral identification, guaranteed short locates, NBBO routing, broker acknowledgments, or independent forward evidence is supplied. Positive historical P&L is a real accounting result under the assumptions, not a reliable positive expected return. The finished strategy is a research/paper candidate; live deployment is not supported by these results.\n\nSee `reports/FINAL_REPORT.md`, `configs/final_strategy.json`, and the final reconciliation/provenance artifacts for complete definitions and reproduction commands.",
            ),
        ],
    )
    if (ROOT / "results/final_holdout/validation_manifest.json").exists():
        from ai_hft.holdout_publication import update_notebooks

        update_notebooks()
    print("Created five coherent final notebooks; historical notebooks are archived.")


if __name__ == "__main__":
    main()
