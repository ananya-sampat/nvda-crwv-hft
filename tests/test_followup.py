"""Training-only calibration for the follow-up mechanisms."""

import pandas as pd
import pytest

from ai_hft.strategy.followup import fit_buckets


def test_calibration_weights_sessions_and_shrinks_toward_zero():
    sessions = [
        (pd.Series([1, 1, 1]), pd.Series([2, 2, 2]), pd.Series([9.0, 9.0, 9.0])),
        (pd.Series([1]), pd.Series([2]), pd.Series([13.0])),
    ]
    fitted = fit_buckets(sessions)
    assert fitted.expected_bps[(1, 2)] == pytest.approx(1)
    assert pd.isna(fitted.predict(pd.Series([-1]), pd.Series([2])).iloc[0])
