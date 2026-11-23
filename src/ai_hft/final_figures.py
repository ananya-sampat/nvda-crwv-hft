"""Presentation-quality figures from reconciled final-project artifacts only."""

from __future__ import annotations

import json
from pathlib import Path
from zoneinfo import ZoneInfo

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from ai_hft.final_project import discover, read_frame
from ai_hft.strategy.opening_range import OpeningRangeAcceptance, OpeningRangeConfig

BLUE, GREEN, RED, GREY = "#235789", "#237862", "#aa403f", "#697582"
FIGURES = {
    "01_opening_range_example": "Opening range uses minute-end midpoint observations; first breakout and next-minute acceptance are annotated.",
    "02_intraday_trade": "A second real session illustrates the opposite trade direction; markers are crossed execution prices, not midpoint fills.",
    "03_gross_net_pnl": "Executed-price gross P&L already includes crossed spreads and modeled adverse slippage; net additionally deducts commissions and short borrow.",
    "04_equity_drawdown": "Equity uses a fixed $25,000 capital base; drawdown is measured at session closes and does not bound intraday losses.",
    "05_monthly_pnl": "June and August lose money; all six months are previously examined history.",
    "06_trade_distribution": "Net dollar P&L distribution for all 73 base-case round trips; observations are not assumed IID.",
    "07_direction": "Long/short P&L and trade counts are descriptive attribution, not separately selected strategies.",
    "08_cost_attribution": "Midpoint-reference gross is an accounting benchmark only; every simulated fill crosses a quoted bid or ask.",
    "09_latency": "Frozen rules replayed at 100, 500 and 1,000 ms IOC arrival; changing depth availability changes trade membership.",
    "10_doubled_costs": "Doubling commission/minimum fees and slippage leaves pooled net positive but reverses examined-validation net.",
    "11_baseline": "The simple first-breakout baseline uses the same $25 risk budget, quotes, hold, exits and 500 ms costs, with no acceptance wait.",
    "12_research_funnel": "The counts describe recorded research stages, not independent hypothesis tests or untouched holdouts.",
    "13_market_overview": "End-of-session quote indices and traded volume describe Nasdaq venue data, not adjusted total returns or consolidated volume.",
    "14_opening_liquidity": "Intraday profiles are descriptive across sessions; they are not fitted inputs to the frozen strategy.",
    "15_exposure_holding": "Entry notional and realized holding durations show the effect of risk and displayed-depth constraints.",
}


def style() -> None:
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 10,
            "axes.titlesize": 13,
            "axes.labelsize": 10,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.grid": True,
            "grid.alpha": 0.18,
            "legend.frameon": False,
            "savefig.facecolor": "white",
        }
    )


def save(fig, name: str, folder: Path) -> None:
    fig.tight_layout(pad=1.5)
    fig.savefig(folder / (name + ".png"), dpi=240, bbox_inches="tight")
    plt.close(fig)


def market_eda(
    paths: dict[str, Path], tables: Path, private: Path
) -> tuple[pd.DataFrame, pd.DataFrame]:
    records, profiles = [], []
    for day, path in paths.items():
        f = read_frame(path)
        minute = f.resample("1min", closed="right", label="right")
        for key in ["nvda", "crwv"]:
            close = f.loc[f.index >= f.index[-1] - pd.Timedelta(seconds=59), key + "_mid"].dropna()
            records.append(
                {
                    "date": day,
                    "symbol": key.upper(),
                    "last_mid": close.iloc[-1] if len(close) else np.nan,
                    "intraday_rv_pct": 100 * np.sqrt(f[key + "_ret_1s"].pow(2).sum()),
                    "volume": f[key + "_volume"].sum(),
                    "median_spread_bps": f[key + "_spread_bps"].median(),
                    "valid_quote_fraction": f[key + "_mid"].notna().mean(),
                }
            )
            p = pd.DataFrame(
                {
                    "volume": minute[key + "_volume"].sum(),
                    "spread": minute[key + "_spread_bps"].median(),
                }
            )
            p["clock_minute"] = (
                p.index.tz_convert("America/New_York").hour * 60
                + p.index.tz_convert("America/New_York").minute
            )
            p["volume_share_pct"] = p.volume / p.volume.sum() * 100
            p["symbol"] = key.upper()
            profiles.append(p.reset_index(drop=True))
    daily = pd.DataFrame(records)
    profile = (
        pd.concat(profiles)
        .groupby(["symbol", "clock_minute"])[["volume_share_pct", "spread"]]
        .median()
        .reset_index()
    )
    daily.to_csv(private / "market_daily.csv", index=False)
    profile.to_csv(tables / "intraday_profile.csv", index=False)
    daily.groupby("symbol").agg(
        sessions=("date", "size"),
        median_quote_coverage=("valid_quote_fraction", "median"),
        median_daily_volume=("volume", "median"),
        median_spread_bps=("median_spread_bps", "median"),
        median_intraday_rv_pct=("intraday_rv_pct", "median"),
    ).to_csv(tables / "market_summary.csv")
    return daily, profile


def example(trade, paths, config, folder, name, zoom):
    f = read_frame(paths[trade.date])
    model = OpeningRangeAcceptance(OpeningRangeConfig(**config["strategy"]))
    _, details = model.generate(f)
    local = f.index.tz_convert("America/New_York")
    opened = local[0] - pd.Timedelta(seconds=1)
    high, low = details["opening_high"], details["opening_low"]
    entry, exit_ = [
        pd.Timestamp(v, unit="ns", tz="UTC").tz_convert("America/New_York")
        for v in [trade.fill_ns, trade.exit_fill_ns]
    ]
    fig, ax = plt.subplots(figsize=(10.5, 4.8))
    ax.plot(local, f.nvda_mid, color=BLUE, lw=0.9, label="Available NVDA midpoint (signal/mark)")
    ax.axvspan(
        opened,
        opened + pd.Timedelta(minutes=15),
        color=GREY,
        alpha=0.1,
        label="Opening observation window",
    )
    for value, label in [(high, "Opening high"), (low, "Opening low")]:
        ax.axhline(value, color=GREY, lw=0.9, ls="--", label=label)
    minute = model.minute_features(f).iloc[:15]
    ax.scatter(minute.index.tz_convert("America/New_York"), minute.mid, s=13, color=GREY)
    ax.scatter(
        [entry],
        [trade.price],
        s=65,
        marker="^" if trade.side > 0 else "v",
        color=GREEN,
        label=f"Entry: {int(trade.shares)} shares",
    )
    ax.scatter(
        [exit_], [trade.exit_price], s=65, marker="x", color=RED, label=f"Exit: {trade.exit_reason}"
    )
    ax.annotate(
        "First breakout",
        (
            pd.Timestamp(details["breakout_ts"]).tz_convert("America/New_York"),
            high if trade.side > 0 else low,
        ),
        xytext=(10, 30 if trade.side > 0 else -35),
        textcoords="offset points",
        arrowprops={"arrowstyle": "->", "color": GREY},
        fontsize=9,
    )
    if zoom:
        ax.set_xlim(
            opened, max(exit_ + pd.Timedelta(minutes=10), opened + pd.Timedelta(minutes=45))
        )
        values = f.loc[
            f.index <= exit_.tz_convert("UTC") + pd.Timedelta(minutes=10), "nvda_mid"
        ].dropna()
        pad = max(0.15, (values.max() - values.min()) * 0.15)
        ax.set_ylim(
            min(values.min(), trade.price, trade.exit_price) - pad,
            max(values.max(), trade.price, trade.exit_price) + pad,
        )
    else:
        ax.set_xlim(local[0], local[-1])
    direction = "Long" if trade.side > 0 else "Short"
    ax.set(
        title=f"{trade.date} | {direction} NVDA | net ${trade.net_pnl:+.2f}",
        ylabel="NVDA price (USD)",
        xlabel="New York regular-session time",
    )
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M", tz=ZoneInfo("America/New_York")))
    ax.legend(loc="best", fontsize=8, ncol=2)
    save(fig, name, folder)


def build(config_path=Path("configs/final_strategy.json"), output=Path("results/final")) -> None:
    style()
    config = json.loads(config_path.read_text())
    if json.loads((output / "reconciliation.json").read_text())["status"] != "passed":
        raise ValueError("Only reconciled results can be published")
    folder, tables, private = Path("results/figures"), output / "tables", output / "private"
    folder.mkdir(parents=True, exist_ok=True)
    d = pd.read_csv(private / "daily.csv")
    t = pd.read_csv(private / "trades.csv")
    m = pd.read_csv(tables / "performance.csv")
    primary, trades = (
        d.loc[d.scenario.eq("ioc_500ms")].sort_values("date"),
        t.loc[t.scenario.eq("ioc_500ms")].sort_values("date"),
    )
    paths = discover(config)
    examples = [trades.loc[trades.side.eq(side)].iloc[0] for side in [1, -1]]
    for trade, name, zoom in zip(
        examples, ["01_opening_range_example", "02_intraday_trade"], [True, False], strict=True
    ):
        example(trade, paths, config, folder, name, zoom)
    pd.DataFrame(examples).to_csv(private / "representative_trades.csv", index=False)
    dates = pd.to_datetime(primary.date)
    pnl = (
        trades.groupby("date")[["fill_gross_pnl", "net_pnl"]]
        .sum()
        .reindex(primary.date, fill_value=0)
    )
    fig, ax = plt.subplots(figsize=(10.5, 4.5))
    ax.plot(
        dates,
        pnl.fill_gross_pnl.cumsum(),
        label="Executed-price gross (before fees/borrow)",
        color=BLUE,
    )
    ax.plot(dates, pnl.net_pnl.cumsum(), label="Net after all modeled costs", color=GREEN)
    ax.axhline(0, color=GREY, lw=0.7)
    ax.set(
        title="Cumulative trading P&L | April–September 2026 (examined)",
        xlabel="Session date",
        ylabel="Cumulative P&L (USD)",
    )
    ax.legend()
    save(fig, "03_gross_net_pnl", folder)
    equity = 25000 + primary.net_pnl.cumsum()
    drawdown = (equity / equity.cummax().clip(lower=25000) - 1) * 100
    fig, axes = plt.subplots(
        2, 1, figsize=(10.5, 6.2), sharex=True, gridspec_kw={"height_ratios": [2, 1]}
    )
    axes[0].plot(dates, equity, color=BLUE)
    axes[0].axhline(25000, color=GREY, lw=0.8, label="No-trade baseline")
    axes[0].legend()
    axes[0].set(title="Frozen NVDA strategy | $25 risk budget | 500 ms IOC", ylabel="Equity (USD)")
    axes[1].fill_between(dates, drawdown, 0, color=RED, alpha=0.5)
    axes[1].set(ylabel="Daily-close drawdown (%)", xlabel="2026 session date; all examined history")
    for ax in axes:
        ax.axvline(pd.Timestamp("2026-08-01"), ls="--", color=GREY, lw=0.8)
    save(fig, "04_equity_drawdown", folder)
    monthly = m.loc[m.scenario.eq("ioc_500ms") & m.period.str.match(r"2026-\d\d")].copy()
    fig, ax = plt.subplots(figsize=(9.5, 4.3))
    ax.bar(monthly.period, monthly.net_pnl, color=np.where(monthly.net_pnl > 0, GREEN, RED))
    ax.axhline(0, color=GREY, lw=0.7)
    ax.set(title="Monthly net P&L | 2026", xlabel="Examined month", ylabel="Net P&L (USD)")
    save(fig, "05_monthly_pnl", folder)
    fig, ax = plt.subplots(figsize=(9.5, 4.3))
    ax.hist(trades.net_pnl, bins=15, color=BLUE, alpha=0.85, edgecolor="white")
    ax.axvline(0, color=RED, lw=1)
    ax.set(
        title="Net outcome distribution | 73 round trips | April–September 2026",
        xlabel="Net P&L per completed trade (USD)",
        ylabel="Number of trades",
    )
    save(fig, "06_trade_distribution", folder)
    by_side = trades.groupby("side").agg(net=("net_pnl", "sum"), count=("net_pnl", "size"))
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.2))
    axes[0].bar(["Short", "Long"], by_side.reindex([-1, 1]).net, color=[RED, GREEN])
    axes[0].set(ylabel="Net P&L (USD)", title="Outcome by direction")
    axes[1].bar(["Short", "Long"], by_side.reindex([-1, 1])["count"], color=[RED, GREEN])
    axes[1].set(ylabel="Completed trades", title="Trade count by direction")
    fig.suptitle("Frozen strategy attribution | April–September 2026")
    save(fig, "07_direction", folder)
    labels = [
        "Midpoint-reference\ngross",
        "Crossed\nspreads",
        "Adverse\nslippage",
        "Fees",
        "Borrow",
        "Net",
    ]
    values = [
        trades.gross_pnl.sum(),
        -trades.spread_cost.sum(),
        -trades.slippage.sum(),
        -trades.fees.sum(),
        -trades.borrow_cost.sum(),
        trades.net_pnl.sum(),
    ]
    fig, ax = plt.subplots(figsize=(10, 4.5))
    ax.bar(labels, values, color=[BLUE] + [RED] * 4 + [GREEN])
    ax.axhline(0, color=GREY, lw=0.8)
    ax.set(
        title="Gross-to-net accounting | April–September 2026",
        ylabel="USD; midpoint is a reference only",
    )
    save(fig, "08_cost_attribution", folder)
    pooled = m.loc[m.period.eq("all")].set_index("scenario")
    latency = pooled.reindex(["ioc_100ms", "ioc_500ms", "ioc_1000ms"])
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.4))
    labels = ["100", "500", "1,000"]
    axes[0].bar(labels, latency.net_pnl, color=BLUE)
    axes[0].set(xlabel="Order latency (ms)", ylabel="Net P&L (USD)", title="Arrival-state IOC")
    axes[1].bar(labels, latency.trades, color=GREY)
    axes[1].set(
        xlabel="Order latency (ms)",
        ylabel="Completed trades",
        title="Membership changes with depth",
    )
    fig.suptitle("Execution sensitivity | same frozen signal | April–September 2026")
    save(fig, "09_latency", folder)
    fig, ax = plt.subplots(figsize=(9.5, 4.4))
    width = 0.36
    x = np.arange(3)
    for shift, case, color in [(-width / 2, "ioc_500ms", BLUE), (width / 2, "double_cost", RED)]:
        data = (
            m.loc[m.scenario.eq(case)]
            .set_index("period")
            .reindex(["all", "development", "examined_validation"])
        )
        ax.bar(
            x + shift,
            data.net_pnl,
            width,
            color=color,
            label="Base costs" if case == "ioc_500ms" else "Doubled fees/minimum + slippage",
        )
    ax.set_xticks(x, ["April–September", "April–July", "August–September"])
    ax.axhline(0, color=GREY, lw=0.8)
    ax.set(ylabel="Net P&L (USD)", title="Cost robustness fails in examined validation")
    ax.legend(fontsize=9)
    save(fig, "10_doubled_costs", folder)
    fig, ax = plt.subplots(figsize=(9.5, 4.4))
    for shift, case, color in [
        (-width / 2, "baseline_500ms", GREY),
        (width / 2, "ioc_500ms", BLUE),
    ]:
        data = (
            m.loc[m.scenario.eq(case)]
            .set_index("period")
            .reindex(["all", "development", "examined_validation"])
        )
        ax.bar(
            x + shift,
            data.net_pnl,
            width,
            color=color,
            label="Simple first breakout" if case == "baseline_500ms" else "One-minute acceptance",
        )
    ax.set_xticks(x, ["April–September", "April–July", "August–September"])
    ax.axhline(0, color=GREY, lw=0.8)
    ax.set(
        ylabel="Net P&L (USD)", title="Prespecified ablation | identical $25 risk and 500 ms IOC"
    )
    ax.legend()
    save(fig, "11_baseline", folder)
    fig, ax = plt.subplots(figsize=(10, 4.8))
    stages = [
        "37 screened signal configurations",
        "14 event-replay arms (incl. 2 baselines)",
        "6 explicit risk/capacity replays",
        "1 selected descriptive final strategy",
        "0 independently confirmed strategies",
    ]
    counts = [37, 14, 6, 1, 0]
    ax.barh(stages[::-1], counts[::-1], color=[GREY, GREEN, BLUE, BLUE, BLUE])
    for y, value in enumerate(counts[::-1]):
        ax.text(value + 0.45, y, str(value), va="center")
    ax.set(
        xlim=(0, 42),
        xlabel="Recorded configurations/arms (not independent tests)",
        title="Research selection funnel | all dates previously examined",
    )
    save(fig, "12_research_funnel", folder)
    market, profile = market_eda(paths, tables, private)
    fig, axes = plt.subplots(3, 1, figsize=(10.5, 9), sharex=True)
    for symbol, color in [("NVDA", BLUE), ("CRWV", GREEN)]:
        g = market.loc[market.symbol.eq(symbol)].sort_values("date")
        dt = pd.to_datetime(g.date)
        axes[0].plot(dt, 100 * g.last_mid / g.last_mid.iloc[0], label=symbol, color=color)
        axes[1].plot(dt, g.intraday_rv_pct, label=symbol, color=color, alpha=0.8)
        axes[2].plot(dt, g.volume / 1e6, label=symbol, color=color, alpha=0.8)
    axes[0].set(
        title="Nasdaq venue market context | April–September 2026",
        ylabel="Quote index (first close=100)",
    )
    axes[1].set_ylabel("Within-session RV (%)")
    axes[2].set(ylabel="Traded volume (million shares)", xlabel="Session date")
    for ax in axes:
        ax.legend()
    save(fig, "13_market_overview", folder)
    fig, axes = plt.subplots(2, 1, figsize=(10.5, 6.2), sharex=True)
    for symbol, color in [("NVDA", BLUE), ("CRWV", GREEN)]:
        g = profile.loc[profile.symbol.eq(symbol)]
        axes[0].plot(g.clock_minute, g.volume_share_pct, color=color, label=symbol)
        axes[1].plot(g.clock_minute, g.spread, color=color, label=symbol)
    axes[0].set(
        title="Opening activity and liquidity | median session profiles",
        ylabel="Median minute volume share (%)",
    )
    axes[1].set(ylabel="Median quoted spread (bp)", xlabel="New York regular-session clock")
    for ax in axes:
        ax.axvspan(570, 585, color=GREY, alpha=0.1)
        ax.legend()
    ticks = [570, 630, 690, 750, 810, 870, 930]
    axes[1].set_xticks(ticks, [f"{x // 60:02d}:{x % 60:02d}" for x in ticks])
    save(fig, "14_opening_liquidity", folder)
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.3))
    axes[0].hist(trades.shares * trades.price, bins=12, color=BLUE, edgecolor="white")
    axes[0].set(xlabel="Entry notional (USD)", ylabel="Trades", title="Position exposure")
    axes[1].hist(trades.holding_seconds / 60, bins=12, color=GREEN, edgecolor="white")
    axes[1].set(
        xlabel="Realized holding time (minutes)", ylabel="Trades", title="Stop/target/time exits"
    )
    fig.suptitle("Exposure and holding duration | April–September 2026")
    save(fig, "15_exposure_holding", folder)
    (output / "figure_manifest.json").write_text(
        json.dumps({name + ".png": caption for name, caption in FIGURES.items()}, indent=2)
    )
    print("Generated 15 final figures and empirical EDA tables.")


if __name__ == "__main__":
    build()
