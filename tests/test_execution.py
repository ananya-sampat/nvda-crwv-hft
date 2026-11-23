"""Order arrival, accounting, and unavailable market tests."""

import numpy as np
import pandas as pd
import pytest

from ai_hft.backtest.engine import simulate
from ai_hft.backtest.execution import Execution, quote_grid
from ai_hft.backtest.portfolio import Portfolio
from ai_hft.strategy.risk import Risk


def test_first_quote_after_latency_and_no_lookthrough_invalid(records, opened):
    times = opened + pd.to_timedelta([1.050, 1.150, 1.200], unit="s")
    quotes = records.iloc[:3].assign(
        ts_event=times,
        ts_recv=times,
        action=["A", "R", "M"],
        quote_valid=[True, False, True],
        bid=[100, 101, 102],
        ask=[100.1, 101.1, 102.1],
        bid_size=80,
        ask_size=80,
    )
    decision = pd.DatetimeIndex([opened + pd.Timedelta(seconds=1)]).as_unit("ns")
    close = opened + pd.Timedelta(seconds=2)
    optimistic = quote_grid(quotes, decision, close, Execution(latency_ms=0))
    realistic = quote_grid(quotes, decision, close, Execution(latency_ms=100))
    assert optimistic["ask"].iloc[0] == 100.1
    assert realistic["observed"].iloc[0] == times[1]
    assert pd.isna(realistic["ask"].iloc[0])


def test_signed_portfolio_accounting():
    account = Portfolio(10_000)
    account.fill(-10, 100.0, 0.50)
    assert account.inventory == -10
    assert account.cash == 10_999.50
    account.fill(10, 99.0, 0.50)
    assert account.inventory == 0
    assert account.cash == 10_009.0


@pytest.mark.parametrize("side", [1, -1])
def test_round_trip_crosses_quote_and_books_all_costs(opened, side):
    frame, quotes, edge = market(opened, side)
    execution = Execution(fee_per_share=0.01, slippage_bps=1.0)
    risk = Risk(entry_open_seconds=0, liquidation_seconds=1)
    trades, daily = simulate(frame, quotes, edge, "2026-04-01", 2, execution, risk)
    assert daily["unresolved_shares"] == 0
    assert len(trades) == 1
    trade = trades[0]
    entry = 100.02 if side > 0 else 99.98
    exit_price = 99.98 if side > 0 else 100.02
    assert trade["price"] == pytest.approx(entry * (1 + side / 10_000))
    assert trade["exit_price"] == pytest.approx(exit_price * (1 - side / 10_000))
    assert trade["holding_seconds"] >= 2
    assert trade["net_pnl"] == pytest.approx(
        trade["gross_pnl"] - trade["spread_cost"] - trade["fees"] - trade["slippage"],
    )
    assert daily["net_pnl"] == pytest.approx(trade["net_pnl"])


def market(opened, side):
    seconds = pd.date_range(opened, periods=10, freq="s", unit="ns")
    frame = pd.DataFrame(
        {
            "crwv_mid": 100.0,
            "crwv_spread_bps": 4.0,
            "crwv_rv_60s": 0.001,
            "crwv_volatility_percentile": 0.5,
            "crwv_bid_size": 100,
            "crwv_ask_size": 100,
            "nvda_ret_1s": 0.0,
        },
        index=seconds,
    )
    quotes = pd.DataFrame(
        {
            "arrival": seconds + pd.Timedelta(milliseconds=100),
            "observed": seconds + pd.Timedelta(milliseconds=125),
            "bid": 99.98,
            "ask": 100.02,
            "bid_size": 100.0,
            "ask_size": 100.0,
        },
        index=seconds,
    )
    edge = pd.Series(np.nan, index=seconds)
    edge.iloc[0] = 25.0 * side
    return frame, quotes, edge


def test_liquidation_failure_is_not_imputed(opened):
    frame, quotes, edge = market(opened, 1)
    quotes.iloc[1:, quotes.columns.get_indexer(["bid", "ask"])] = np.nan
    trades, daily = simulate(
        frame,
        quotes,
        edge,
        "2026-04-01",
        2,
        Execution(),
        Risk(entry_open_seconds=0, liquidation_seconds=1),
    )
    assert trades == []
    assert daily["unresolved_shares"] > 0
    assert np.isnan(daily["net_pnl"])


def test_reversal_closes_before_new_inventory(opened):
    frame, quotes, edge = market(opened, 1)
    edge.iloc[1:3] = -25.0
    trades, daily = simulate(
        frame,
        quotes,
        edge,
        "2026-04-01",
        2,
        Execution(),
        Risk(entry_open_seconds=0, liquidation_seconds=1),
    )
    assert [trade["side"] for trade in trades] == [1, -1]
    assert trades[0]["exit_reason"] == "signal_reversal"
    assert trades[0]["exit_fill_ns"] < trades[1]["fill_ns"]
    assert daily["unresolved_shares"] == 0


def test_orders_are_rejected_after_close(records, opened):
    close = opened + pd.Timedelta(seconds=3)
    quotes = records.iloc[:1].assign(
        ts_event=[close],
        ts_recv=[close],
        quote_valid=True,
        bid=100.0,
        ask=100.1,
        bid_size=100,
        ask_size=100,
    )
    decisions = pd.DatetimeIndex([close - pd.Timedelta(milliseconds=200)]).as_unit("ns")
    grid = quote_grid(quotes, decisions, close, Execution(latency_ms=100))
    assert grid["observed"].isna().all()


def test_entry_funnel_reconciles_candidates(opened):
    frame, quotes, edge = market(opened, 1)
    edge.iloc[1] = 1.0
    edge.iloc[2] = 25.0
    edge.iloc[3] = 25.0
    edge.iloc[9] = 25.0
    frame.iloc[2, frame.columns.get_loc("crwv_spread_bps")] = 9.0
    proposals = edge.notna()
    proposals.iloc[4] = True
    _, audit = simulate(
        frame,
        quotes,
        edge,
        "2026-04-01",
        2,
        Execution(),
        Risk(entry_open_seconds=0, liquidation_seconds=1),
        candidate=proposals,
    )
    assert audit["candidates"] == 6
    assert audit["forecast_rejected"] == audit["cost_rejected"] == 1
    assert audit["liquidity_rejected"] == audit["risk_rejected"] == 1
    assert audit["position_rejected"] == audit["entries"] == audit["completed_trades"] == 1


@pytest.mark.parametrize("price_move,reason", [(-0.30, "stop"), (0.40, "target"), (0.0, "time")])
def test_path_label_matches_executable_exit(opened, price_move, reason):
    from ai_hft.strategy.path_returns import outcomes

    frame, quotes, edge = market(opened, 1)
    frame.loc[frame.index[1] :, "crwv_mid"] += price_move
    quotes.loc[quotes.index[1] :, ["bid", "ask"]] += price_move
    cost = Execution(fee_per_share=0.01, slippage_bps=1.0)
    risk = Risk(entry_open_seconds=0, liquidation_seconds=1)
    labels = outcomes(frame, quotes, np.sign(edge), "2026-04-01", cost, risk, horizon=2)
    label = labels.iloc[0]
    assert label["status"] == "completed"
    assert label["exit_reason"] == reason
    i = 3 if reason == "time" else 1
    assert label["exit_fill_ns"] == quotes["observed"].iloc[i].value
    entry_price = 100.02 * 1.0001
    exit_price = (99.98 + price_move) * 0.9999
    assert label["net_bps"] == pytest.approx(
        10_000 * (exit_price - entry_price - 0.02) / entry_price
    )


def test_net_forecast_does_not_charge_estimated_cost_twice(opened):
    frame, quotes, edge = market(opened, 1)
    edge.iloc[0] = 2.0
    execution = Execution()
    risk = Risk(entry_open_seconds=0, liquidation_seconds=1)
    gross_trades, _ = simulate(
        frame, quotes, edge, "2026-04-01", 2, execution, risk, signal_exits=False
    )
    net_trades, _ = simulate(
        frame, quotes, edge, "2026-04-01", 2, execution, risk, signal_exits=False, net_edge=True
    )
    assert not gross_trades
    assert len(net_trades) == 1
    assert net_trades[0]["net_pnl"] < 0
