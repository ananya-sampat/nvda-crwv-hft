"""Check the audit's alternative arrival quote and exact accounting."""

import numpy as np
import pandas as pd

from ai_hft.backtest.continuation_audit import arrival_ioc, decompose
from ai_hft.backtest.execution import Execution


def test_ioc_never_looks_forward_or_through_invalid_quote(opened):
    ts = opened + pd.to_timedelta([0.0, 0.2, 0.6], unit="s")
    events = pd.DataFrame(
        {
            "ts_event": ts,
            "ts_recv": ts,
            "action": ["A", "R", "A"],
            "quote_valid": [True, False, True],
            "bid": [100.0, np.nan, 101.0],
            "ask": [100.1, np.nan, 101.1],
            "bid_size": 50,
            "ask_size": 50,
        }
    )
    decisions = pd.DatetimeIndex(
        [opened, opened + pd.Timedelta(seconds=1), opened + pd.Timedelta(seconds=4)]
    )
    grid = arrival_ioc(events, decisions, Execution())
    assert grid["ask"].iloc[0] == 100.1
    assert grid["quote_observed"].iloc[0] == opened
    assert grid["observed"].iloc[0] == opened + pd.Timedelta(milliseconds=100)
    assert grid["ask"].iloc[1] == 101.1
    assert pd.isna(grid["ask"].iloc[2])
    blocked = arrival_ioc(events, decisions, Execution(latency_ms=500))
    assert pd.isna(blocked["ask"].iloc[0])


def test_exact_attribution_and_nanosecond_precision():
    fields = {
        "date": "2026-08-03",
        "decision_ns": 20,
        "side": -1,
        "fill_ns": 1_785_000_000_023_000_001,
        "exit_decision_ns": 30,
        "exit_fill_ns": 40,
    }
    fast = pd.DataFrame(
        [
            {
                **fields,
                "shares": 3,
                "price": 100.0,
                "exit_price": 99.0,
                "fees": 0.3,
                "net_pnl": 2.7,
            },
            {
                **fields,
                "decision_ns": 50,
                "shares": 1,
                "price": 100.0,
                "exit_price": 99.0,
                "fees": 0.1,
                "net_pnl": 0.9,
            },
        ]
    )
    slow = pd.DataFrame(
        [{**fields, "shares": 2, "price": 101.0, "exit_price": 100.0, "fees": 0.4, "net_pnl": 1.6}]
    )
    attribution = decompose(fast, slow)
    parts = ["entry_price_effect", "exit_price_effect", "size_fee_effect", "unmatched_effect"]
    np.testing.assert_allclose(attribution[parts].fillna(0).sum(axis=1), attribution["net_delta"])
    assert attribution["fill_ns_slow"].iloc[0] == fields["fill_ns"]
