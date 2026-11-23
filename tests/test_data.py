"""Data discovery, clock normalization and data-quality coverage."""

import pandas as pd
import pytest

from ai_hft.data.databento_loader import discover
from ai_hft.data.pipeline import session_hours
from ai_hft.data.resample import one_second
from ai_hft.data.validate import clean_session, normalize


def test_discovery(tmp_path):
    nested = tmp_path / "monthly"
    nested.mkdir()
    dbn = nested / "batch.dbn.zst"
    dbn.touch()
    (nested / "symbology.json").touch()
    assert discover(tmp_path) == [dbn]


def test_event_normalization_and_duplicates(records):
    messy = pd.concat([records.iloc[::-1], records.iloc[:1]])
    events = normalize(messy.set_index("ts_recv"), "receive", 100)
    assert (events["available"] - events["ts_recv"] == pd.Timedelta(milliseconds=100)).all()
    clean, quality = clean_session(events)
    assert clean["available"].is_monotonic_increasing
    assert quality["duplicates"] == 1
    assert quality["invalid_quotes"] == 1


def test_missing_receive_clock_requires_explicit_fallback(records):
    records.loc[0, "ts_recv"] = pd.NaT
    with pytest.raises(ValueError, match="clock=exchange"):
        normalize(records, "receive", 0)
    events = normalize(records, "exchange", 100)
    assert (events["available"] - events["ts_event"] == pd.Timedelta(milliseconds=100)).all()


def test_stale_and_clear_book(records, opened):
    clean, _ = clean_session(normalize(records, "receive", 0))
    seconds = one_second(clean, opened, opened + pd.Timedelta(seconds=8), 2000)
    assert seconds["quote_valid"].tolist() == [True, True, True, False, False, True, True]
    assert seconds["volume"].tolist() == [7, 7, 0, 0, 0, 0, 0]
    assert seconds["unknown_volume"].iloc[0] == 7
    assert seconds["signed_volume"].iloc[1] == -7
    assert seconds["bid"].iloc[0] == 100
    assert seconds["bid"].iloc[1] == 102


def test_one_session_early_close():
    pytest.importorskip("exchange_calendars")
    hours = session_hours("2026-11-27", "2026-11-27")
    assert hours["2026-11-27"] == (
        pd.Timestamp("2026-11-27T14:30Z"),
        pd.Timestamp("2026-11-27T18:00Z"),
    )


def test_empty_quote_stream(records, opened):
    clean, _ = clean_session(normalize(records.iloc[0:0], "receive", 0))
    seconds = one_second(clean, opened, opened + pd.Timedelta(seconds=3), 2000)
    assert not seconds["quote_valid"].any()
    assert seconds["trade_count"].eq(0).all()


def test_range_boundaries_and_exact_arrival(records, opened):
    close = opened + pd.Timedelta(seconds=3)
    event_times = [opened - pd.Timedelta(milliseconds=1), opened, close]
    raw = records.iloc[:3].assign(
        ts_event=event_times,
        ts_recv=[opened, opened + pd.Timedelta(seconds=1), close],
        action="A",
    )
    clean, _ = clean_session(normalize(raw, "receive", 0))
    seconds = one_second(clean, opened, close, 2000)
    assert seconds.index.tolist() == [
        opened + pd.Timedelta(seconds=1),
        opened + pd.Timedelta(seconds=2),
    ]
    assert seconds["bid"].tolist() == [101.0, 101.0]
