"""Prefix invariance and cross-stock clock tests."""

import pandas as pd

from ai_hft.data.align import align
from ai_hft.data.resample import one_second
from ai_hft.data.validate import clean_session, normalize


def test_prefix_invariance_across_feeds(records, opened):
    close = opened + pd.Timedelta(seconds=9)
    cutoff = opened + pd.Timedelta(seconds=2)
    slower = records.assign(
        symbol="CRWV", ts_recv=records["ts_recv"] + pd.Timedelta(milliseconds=950)
    )

    def sampled(raw, truncate):
        clean, _ = clean_session(normalize(raw, "receive", 100))
        if truncate:
            clean = clean.loc[clean["available"].le(cutoff)]
        return one_second(clean, opened, close, 2000)

    full = align(sampled(records, False), sampled(slower, False))
    prefix = align(sampled(records, True), sampled(slower, True))
    pd.testing.assert_frame_equal(full.loc[:cutoff], prefix.loc[:cutoff])
    assert full.loc[cutoff, "nvda_bid"] == 102
    assert full.loc[cutoff, "crwv_bid"] == 100
    for symbol in ("nvda", "crwv"):
        available = full[f"{symbol}_quote_available"].dropna()
        assert (available <= available.index).all()
