"""New research safeguards: deterministic synthetic fixtures only."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from ai_hft import autonomous as base
from ai_hft import autonomous_refinement as refinements
from ai_hft import autonomous_sessions as session_rules
from ai_hft.backtest.engine import simulate
from ai_hft.backtest.execution import Execution
from ai_hft.compat import strict_zip
from ai_hft.strategy.risk import Risk


@pytest.fixture
def market_frame():
    idx = pd.date_range("2026-04-01T13:30:01Z", "2026-04-01T19:59:59Z", freq="s")
    f = pd.DataFrame(index=idx)
    t = np.arange(len(idx))
    rng = np.random.default_rng(20)
    for key, price in [("nvda", 180.0), ("crwv", 80.0)]:
        mid = price * np.exp(
            0.0000004 * t + 0.0005 * np.sin(t / 180) + rng.normal(0, 0.00001, len(idx))
        )
        f[key + "_mid"] = mid
        f[key + "_bid"] = mid - 0.01
        f[key + "_ask"] = mid + 0.01
        f[key + "_bid_size"] = 100
        f[key + "_ask_size"] = 100
        f[key + "_quote_valid"] = True
        f[key + "_quote_age_ms"] = 100.0
        f[key + "_volume"] = 100
        f[key + "_buy_volume"] = 65
        f[key + "_sell_volume"] = 35
        f[key + "_volatility_percentile"] = 0.5
        f[key + "_ret_1s"] = np.r_[np.nan, np.diff(np.log(mid))]
        f[key + "_spread_bps"] = 200 / mid
    return f


def test_all_rule_families_do_not_look_ahead(market_frame):
    f = market_frame
    cut = pd.Timestamp("2026-04-01T15:00Z")
    changed = f.copy()
    for col in changed:
        if col.endswith(("_mid", "_volume")):
            changed.loc[changed.index > cut, col] *= 10
    refinements._CONTEXT = {
        ("2026-04-01", s): {"relative_volume": 2.0, "pressure": 0.4, "known_fraction": 1.0}
        for s in ["NVDA", "CRWV"]
    }
    for specs, fn in [
        (base.specifications(), base.signals),
        (refinements.specifications(), refinements.refined_signals),
        (session_rules.specifications(), session_rules.session_signals),
    ]:
        for spec in specs:
            a = fn(f, spec)
            b = fn(changed, spec)
            pd.testing.assert_series_equal(a.loc[:cut], b.loc[:cut])
            assert a.notna().sum() <= 1


def test_target_adapter_relabels_without_crossing_instruments(market_frame):
    f = base.target_frame(market_frame, "NVDA")
    pd.testing.assert_series_equal(f.crwv_mid, market_frame.nvda_mid, check_names=False)
    pd.testing.assert_series_equal(f.nvda_mid, market_frame.crwv_mid, check_names=False)


def test_screen_crosses_spread_and_obeys_fixed_arrival(market_frame):
    f = base.target_frame(market_frame, "NVDA")
    q = base.sampled_ioc(f, base.BASE)
    assert q["ask"].iloc[0] == f.crwv_ask.iloc[1]
    assert q["bid"].iloc[0] == f.crwv_bid.iloc[1]
    assert q["observed"].iloc[0] == f.index[0] + pd.Timedelta(seconds=1)
    assert q["ask"].iloc[-1] != q["ask"].iloc[-1]
    assert (q.ask - q.bid).dropna().gt(0).all()


def test_stale_screen_quote_is_rejected(market_frame):
    f = base.target_frame(market_frame, "NVDA")
    f.iloc[1, f.columns.get_loc("crwv_quote_age_ms")] = 3000
    q = base.sampled_ioc(f, base.BASE)
    assert pd.isna(q.ask.iloc[0])


def test_minimum_fee_borrow_and_cash_reconcile(opened):
    from test_execution import market

    f, q, edge = market(opened, -1)
    ex = Execution(minimum_order_fee=0.35, fee_per_share=0.001, short_borrow_annual=0.10)
    trades, d = simulate(
        f, q, edge, "2026-04-01", 2, ex, Risk(entry_open_seconds=0, liquidation_seconds=1)
    )
    row = trades[0]
    assert row["fees"] == pytest.approx(0.70)
    assert row["borrow_cost"] > 0
    assert row["net_pnl"] == pytest.approx(
        row["gross_pnl"] - row["spread_cost"] - row["slippage"] - row["fees"] - row["borrow_cost"]
    )
    assert d["net_pnl"] == pytest.approx(row["net_pnl"])


def test_direction_only_is_not_fake_forecast(opened):
    from test_execution import market

    f, q, _ = market(opened, 1)
    side = pd.Series(np.nan, index=f.index)
    side.iloc[0] = 1
    trades, _ = simulate(
        f,
        q,
        side,
        "2026-04-01",
        2,
        Execution(),
        Risk(entry_open_seconds=0, liquidation_seconds=1),
        signal_exits=False,
        direction_only=True,
    )
    assert len(trades) == 1


def test_strict_zip_compatibility():
    assert list(strict_zip([1, 2], [3, 4], strict=True)) == [(1, 3), (2, 4)]
    with pytest.raises(ValueError):
        list(strict_zip([1], [2, 3], strict=True))


def test_no_synthetic_data_fallback(tmp_path):
    assert base.dataset(tmp_path, "2026-04-01", "2026-07-31") == {}


def test_forward_guard_rejects_reused_periods():
    import runpy

    module = runpy.run_path("scripts/run_paper_candidate.py")
    with pytest.raises(ValueError):
        module["allowed"]("2026-09-01", "2026-11-20")
    module["allowed"]("2026-11-23", "2026-11-20")
    module["allowed"]("2026-09-01", "2026-11-20", True)
