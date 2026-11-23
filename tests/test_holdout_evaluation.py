"""Tests for evaluation isolation and dependence-aware uncertainty; no licensed records."""

import json
from hashlib import sha256
from pathlib import Path

import numpy as np
import pytest

from ai_hft.holdout_evaluation import daily_bootstrap, verify_freeze


def test_daily_bootstrap_is_deterministic_and_does_not_drop_idle_sessions():
    values = np.array([0.0, 1.0, -2.0, 0.0, 3.0, 0.0, -1.0, 2.0, 0.0, 0.0])
    a = daily_bootstrap(values)
    assert a == daily_bootstrap(values)
    assert a["mean_daily_pnl"] == values.mean()
    assert a["total_ci_low"] == a["mean_ci_low"] * len(values)
    assert a["total_ci_high"] == a["mean_ci_high"] * len(values)


def test_bootstrap_constant_path():
    result = daily_bootstrap(np.full(15, 2.0))
    assert result["mean_ci_low"] == result["mean_ci_high"] == 2.0


@pytest.mark.parametrize("values", [np.ones(4), np.array([0, 0, np.nan, 0, 0])])
def test_bootstrap_rejects_insufficient_or_nonfinite_data(values):
    with pytest.raises(ValueError):
        daily_bootstrap(values)


def test_freeze_detects_any_implementation_change(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    implementation = Path("implementation.py")
    implementation.write_text("frozen implementation")
    record = {
        "source_sha256": {str(implementation): sha256(implementation.read_bytes()).hexdigest()}
    }
    (tmp_path / "frozen_configuration.json").write_text(json.dumps(record))
    assert verify_freeze(tmp_path) == record
    implementation.write_text("changed implementation")
    with pytest.raises(ValueError, match="Frozen source/config changed"):
        verify_freeze(tmp_path)


@pytest.mark.parametrize("mapping_complete", [True, False])
def test_partial_symbology_flag_requires_actual_day_mapping_and_boundaries(
    tmp_path, mapping_complete
):
    from ai_hft.holdout_evaluation import coverage

    day = "2026-11-02"
    root = tmp_path / "prepared"
    session = root / f"run-{day}-{day}"
    (session / "features").mkdir(parents=True)
    (session / "features" / f"{day}.parquet").write_bytes(b"feature fingerprint fixture")
    event = session / "events" / day / "NVDA.parquet"
    event.parent.mkdir(parents=True)
    event.write_bytes(b"event")
    raw = tmp_path / "source.dbn"
    raw.write_bytes(b"licensed-data-free metadata fixture")
    mapping = (
        [{"start_date": day, "end_date": "2026-11-03", "symbol": "11667"}]
        if mapping_complete
        else []
    )
    manifest = {
        "sources": [
            {
                "path": str(raw),
                "bytes": raw.stat().st_size,
                "mappings": {"NVDA": mapping},
                "partial": ["NVDA"],
                "not_found": [],
            }
        ],
        "sessions": {
            day: {
                "coverage": {
                    "NVDA": {
                        "first_event": "2026-11-02 14:30:00.001+00:00",
                        "last_event": "2026-11-02 20:59:59.999+00:00",
                    }
                }
            }
        },
    }
    (session / "manifest.json").write_text(json.dumps(manifest))
    output = tmp_path / "out"
    output.mkdir()
    (output / "frozen_configuration.json").write_text(
        json.dumps(
            {"source_sha256": {}, "strategy_configuration": {"data": {"processed_root": str(root)}}}
        )
    )
    if mapping_complete:
        audit, paths = coverage(output)
        assert list(paths) == [day]
        record = next(r for r in audit["sessions"] if r["date"] == day)
        assert record["symbology_partial_warning"] and record["nvda_day_mapping_complete"]
    else:
        with pytest.raises(ValueError, match="Incomplete or unverifiable"):
            coverage(output)
