"""Check causal minute alignment, direction gates and full holding-window eligibility."""

import numpy as np
import pandas as pd

from ai_hft.strategy.continuation import features, session_eligible, signal


def test_observable_minute_features_are_prefix_invariant(opened):
    index = pd.date_range(opened + pd.Timedelta(seconds=1), periods=7200, freq="s")
    mid = 100 * np.exp(np.arange(len(index)) * 1e-6)
    frame = pd.DataFrame(
        {
            "crwv_mid": mid,
            "nvda_mid": mid,
            "crwv_bid_size": 40,
            "crwv_ask_size": 80,
            "crwv_spread_bps": 3.0,
            "crwv_buy_volume": 2,
            "crwv_sell_volume": 1,
            "crwv_volume": 4,
        },
        index=index,
    )
    cutoff = opened + pd.Timedelta(minutes=80)
    before = frame.loc[:cutoff]
    pd.testing.assert_frame_equal(features(frame).loc[:cutoff], features(before))
    assert features(before).at[cutoff, "known_fraction"] == 0.75


def test_flow_liquidity_and_nvda_are_separate_gates(opened):
    t = pd.date_range(opened, periods=3, freq="5min")
    d = pd.DataFrame(
        {
            "impulse": 0.004,
            "shock": 2.0,
            "aggressive_imbalance": 0.2,
            "aggressive_persistence": [1.0, 4.0, 4.0],
            "known_fraction": 0.5,
            "depth_ratio": [0.8, 0.8, 1.0],
            "spread_ratio": 1.0,
            "expansion": 1.3,
            "nvda_impulse": -0.004,
        },
        index=t,
    )
    assert signal(d, "price").notna().sum() == 3
    assert signal(d, "order_flow").notna().sum() == 2
    assert signal(d, "liquidity").notna().sum() == 1
    assert signal(d, "liquidity", nvda=True).notna().sum() == 0


def test_session_cutoff_matches_engine_strict_inequality(opened):
    idx = pd.date_range(opened, periods=6, freq="5min")
    cutoff = opened + pd.Timedelta(minutes=25, seconds=90)
    eligible = session_eligible(pd.Series(1.0, index=idx), cutoff, 600, 90)
    assert eligible.dropna().index.tolist() == idx[:3].tolist()
