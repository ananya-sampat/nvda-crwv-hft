"""Causality and eligibility checks for the intraday dislocation rules."""

import numpy as np
import pandas as pd

from ai_hft.strategy.dislocation import calibrate, direction, features


def test_trade_vwap_obeys_availability_and_does_not_peek(opened):
    index = pd.date_range(opened + pd.Timedelta(seconds=1), periods=7200, freq="s")
    mid = 100 + np.sin(np.arange(len(index)) / 100)
    frame = pd.DataFrame(
        {
            "crwv_mid": mid,
            "nvda_mid": mid,
            "crwv_bid_size": 40,
            "crwv_ask_size": 50,
            "crwv_spread_bps": 3.0,
            "crwv_ofi": 1.0,
        },
        index=index,
    )
    cutoff = opened + pd.Timedelta(minutes=95)
    trades = pd.DataFrame(
        {
            "action": ["T", "T"],
            "trade_price": [100.0, 200.0],
            "size": [2, 6],
            "flags": [0, 0],
            "available": [index[0], cutoff + pd.Timedelta(milliseconds=1)],
        }
    )
    full = features(frame, trades)
    prefix = features(frame.loc[:cutoff], trades.iloc[:1])
    pd.testing.assert_frame_equal(full.loc[:cutoff], prefix)
    assert full.at[cutoff, "vwap"] == 100.0
    assert full.at[cutoff + pd.Timedelta(minutes=1), "vwap"] == 175.0


def test_withdrawal_and_replenishment_have_distinct_directions(opened):
    d = pd.DataFrame(
        {
            "dislocation": 2.4,
            "vwap_gap": 1.6,
            "depth_ratio": 0.8,
            "spread_ratio": 1.3,
            "replenishment": 1.4,
            "prior_flow": 10.0,
            "current_flow": [-2.0, 2.0],
            "flow_persistence": [-3.0, 3.0],
        },
        index=pd.date_range(opened, periods=2, freq="5min"),
    )
    assert direction(d, "replenishment_reversal", d.index).dropna().tolist() == [-1.0]
    assert direction(d, "withdrawal_momentum", d.index).dropna().tolist() == [1.0]


def test_calibration_uses_only_labels_closed_before_fold(opened):
    t = opened.value
    labels = pd.DataFrame(
        {
            "status": "completed",
            "date": ["a", "a", "b", "c"],
            "decision_ns": [t - 9, t - 8, t - 7, t - 6],
            "exit_fill_ns": [t - 4, t - 3, t - 2, t],
            "net_bps": [10.0, 20.0, 24.0, 999.0],
            "uniqueness": [1.0, 0.5, 1.0, 1.0],
        }
    )
    mean, count, days = calibrate(labels, opened)
    assert (count, days) == (3, 2)
    assert np.isclose(mean, ((10 + 10) / 1.5 + 24) / 12)
