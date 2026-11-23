"""Chronology and reproducible selection boundaries."""

import numpy as np
import pytest

from ai_hft.models.baseline import CalibratedRule
from ai_hft.research import execute_window


def test_duplicate_or_future_training_rejected_before_data_read(tmp_path):
    missing = tmp_path / "does-not-exist.parquet"
    with pytest.raises(ValueError, match="training session"):
        execute_window({"2026-10-01": missing}, {"2026-09-30": missing}, [], {})


def test_rule_cannot_invert_predeclared_economic_direction():
    score = np.array([1.0, 2.0, -1.0])
    model = CalibratedRule.fit(score, -score)
    assert model.multiplier == 0


def test_ridge_parameters_are_portable():
    from dataclasses import asdict

    from ai_hft.models.linear import RidgeForecast, fit

    x = np.array([[0.0, np.nan], [1.0, 1.0], [2.0, 0.0]])
    y = np.array([-2.0, 1.0, 1.0])
    fitted = fit(x, y)
    assert np.isfinite(fitted.predict(x)).all()
    np.testing.assert_array_equal(fitted.predict(x), RidgeForecast(**asdict(fitted)).predict(x))
