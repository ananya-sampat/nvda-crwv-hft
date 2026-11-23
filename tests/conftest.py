"""Deterministic MBP-1-shaped records for software tests only."""

import pandas as pd
import pytest


@pytest.fixture
def opened() -> pd.Timestamp:
    return pd.Timestamp("2026-04-01T13:30:00Z")


@pytest.fixture
def records(opened: pd.Timestamp) -> pd.DataFrame:
    rows = []
    for i, (seconds, action, side) in enumerate(
        [
            (0.1, "A", "B"),
            (0.7, "T", "N"),
            (1.01, "M", "B"),
            (1.5, "T", "A"),
            (3.8, "R", "N"),
            (5, "A", "A"),
        ]
    ):
        event_time = opened + pd.Timedelta(seconds=seconds)
        rows.append(
            {
                "symbol": "NVDA",
                "publisher_id": 2,
                "instrument_id": 101,
                "ts_event": event_time,
                "ts_recv": event_time + pd.Timedelta(milliseconds=10),
                "sequence": i,
                "action": action,
                "side": side,
                "depth": 0,
                "flags": 128,
                "price": 100.0,
                "size": 7,
                "bid_px_00": 100.0 + i,
                "ask_px_00": 100.1 + i,
                "bid_sz_00": 50,
                "ask_sz_00": 80,
            }
        )
    return pd.DataFrame(rows)
