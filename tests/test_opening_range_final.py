"""Frozen-rule equivalence and no-look-ahead tests; synthetic fixtures only."""

from __future__ import annotations

from dataclasses import replace

import numpy as np
import pandas as pd
import pytest

from ai_hft import autonomous, autonomous_refinement
from ai_hft.strategy.opening_range import OpeningRangeAcceptance, OpeningRangeConfig


@pytest.fixture
def quotes():
    from test_autonomous import market_frame

    frame = market_frame.__wrapped__()
    elapsed = np.arange(1, len(frame) + 1)
    mid = np.where(elapsed <= 900, 180 + 0.0005 * elapsed, 181 + 0.0002 * (elapsed - 900))
    frame["nvda_mid"] = mid
    frame["nvda_bid"] = mid - 0.01
    frame["nvda_ask"] = mid + 0.01
    frame["nvda_spread_bps"] = 200 / mid
    return frame


def test_native_is_independent_of_legacy_context(quotes):
    strategy = OpeningRangeAcceptance()
    autonomous_refinement._CONTEXT.clear()
    side, _ = strategy.generate(quotes)
    assert side.notna().sum() <= 1


def test_native_matches_frozen_legacy_direction_and_volatility(quotes):
    spec = next(
        s for s in autonomous_refinement.specifications() if s["id"] == "NVDA_orb15_acceptance"
    )
    autonomous_refinement._CONTEXT[("2026-04-01", "NVDA")] = {}
    expected = autonomous_refinement.refined_signals(quotes, spec)
    model = OpeningRangeAcceptance()
    actual, _ = model.generate(quotes)
    pd.testing.assert_series_equal(actual, expected)
    pd.testing.assert_series_equal(
        model.minute_features(quotes).sizing_volatility,
        autonomous.features(quotes, "NVDA").rv,
        check_names=False,
    )


def test_baseline_matches_archived_simple_rule(quotes):
    model = OpeningRangeAcceptance(replace(OpeningRangeConfig(), acceptance_minutes=0))
    actual, _ = model.generate(quotes)
    spec = next(s for s in autonomous.specifications() if s["id"] == "NVDA_opening_breakout_15")
    pd.testing.assert_series_equal(actual, autonomous.signals(quotes, spec))


def test_future_price_change_cannot_modify_past_signal(quotes):
    cut = pd.Timestamp("2026-04-01T15:00:00Z")
    changed = quotes.copy()
    changed.loc[changed.index > cut, "nvda_mid"] *= 2
    model = OpeningRangeAcceptance()
    a, _ = model.generate(quotes)
    b, _ = model.generate(changed)
    pd.testing.assert_series_equal(a.loc[:cut], b.loc[:cut])


def test_opening_range_is_exact_minute_endpoint_definition(quotes):
    model = OpeningRangeAcceptance()
    original, details = model.generate(quotes)
    changed = quotes.copy()
    changed.iloc[3, changed.columns.get_loc("nvda_mid")] *= 1.2
    other, adjusted = model.generate(changed)
    assert details["opening_high"] == adjusted["opening_high"]
    assert details["opening_low"] == adjusted["opening_low"]
    pd.testing.assert_series_equal(original, other)


def test_missing_opening_anchor_abstains(quotes):
    changed = quotes.copy()
    changed.loc[pd.Timestamp("2026-04-01T13:31:00Z"), "nvda_mid"] = np.nan
    side, diagnostic = OpeningRangeAcceptance().generate(changed)
    assert side.isna().all()
    assert diagnostic["status"] == "incomplete_opening_range"


def test_no_later_retry_after_failed_acceptance(quotes):
    model = OpeningRangeAcceptance()
    _, info = model.generate(quotes)
    assert "decision_ts" in info
    changed = quotes.copy()
    t = pd.Timestamp(info["decision_ts"])
    changed.loc[t, "nvda_mid"] = (info["opening_high"] + info["opening_low"]) / 2
    side, diagnostic = model.generate(changed)
    assert side.notna().sum() == 0
    assert diagnostic["status"] == "acceptance_failed"


def test_configuration_rejects_invalid_windows():
    with pytest.raises(ValueError):
        OpeningRangeConfig(acceptance_minutes=-1)
    with pytest.raises(ValueError):
        OpeningRangeConfig(range_minutes=0)
