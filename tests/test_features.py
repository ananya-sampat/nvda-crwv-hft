"""Price and order-flow arithmetic."""

import pandas as pd
import pytest

from ai_hft.data.align import align
from ai_hft.data.resample import one_second
from ai_hft.data.validate import clean_session, normalize


def test_spread_flow_and_missing_returns(records, opened):
    clean, _ = clean_session(normalize(records, "receive", 0))
    observed = one_second(clean, opened, opened + pd.Timedelta(seconds=8), 2_000)
    aligned = align(observed, observed)
    assert aligned["nvda_spread"].iloc[0] == pytest.approx(0.1)
    assert aligned["nvda_ofi"].iloc[1] == 130
    assert aligned["nvda_ret_1s"].iloc[2] == 0
    assert pd.isna(aligned["nvda_ret_1s"].iloc[5])
    assert pd.isna(aligned["nvda_ret_5s"].iloc[5])
