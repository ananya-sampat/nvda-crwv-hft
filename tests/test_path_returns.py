"""Tests for interval purging and overlap weights."""

import numpy as np
import pandas as pd

from ai_hft.strategy.path_returns import eligible_training, uniqueness


def test_shared_label_intervals_reduce_weight():
    result = uniqueness(np.arange(5), np.array([0, 1, 4]), np.array([2, 3, 4]))
    np.testing.assert_allclose(result, [2 / 3, 2 / 3, 1.0])


def test_purge_requires_both_decision_and_fill_strictly_before_cutoff(opened):
    cutoff = opened.value
    table = pd.DataFrame(
        {
            "status": ["completed", "completed", "completed", "arrival_rejected"],
            "decision_ns": [cutoff - 10, cutoff - 10, cutoff, cutoff - 10],
            "exit_fill_ns": pd.array([cutoff - 1, cutoff, cutoff + 1, None], dtype="Int64"),
        }
    )
    assert eligible_training(table, opened).index.tolist() == [0]
