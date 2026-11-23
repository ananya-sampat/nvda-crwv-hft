"""Synthetic tests for queue priority, partial fills and fail-closed replay."""

import pytest

from ai_hft.backtest.passive.queue import Batch, Event, Request, UnreliableBook, replay_entry


def batch(ms, *events):
    return Batch(ms * 1_000_000, events)


def initial():
    return batch(0, Event("A", "B", 100, 10, 1), Event("A", "A", 102, 30, 2))


def add_later():
    return batch(20, Event("A", "B", 100, 30, 3))


def execution(ms, oid, size):
    return batch(
        ms,
        Event("T", "A", 100, size, 0),
        Event("F", "B", 100, size, oid),
        Event("C", "B", 100, size, oid),
    )


def request():
    return Request(0, "B", 100, 8, latency_ms=10, rest_ms=50, cancel_latency_ms=10)


def test_touch_trade_print_and_cancel_are_not_fills():
    result = replay_entry(
        [
            initial(),
            add_later(),
            batch(25, Event("T", "A", 100, 12, 0)),
            batch(30, Event("C", "B", 100, 10, 1)),
            batch(75, Event("N", "N", 0, 0, 0)),
        ],
        request(),
        verified_start=True,
    )
    assert result.status == "expired"
    assert result.ahead_at_arrival == 10
    assert result.fills == ()


def test_partial_quantity_and_cancel_latency():
    result = replay_entry(
        [
            initial(),
            add_later(),
            execution(30, 1, 10),
            execution(50, 3, 3),
            execution(65, 3, 2),
            execution(71, 3, 10),
        ],
        request(),
        verified_start=True,
    )
    assert result.status == "partial"
    assert [fill.shares for fill in result.fills] == [3, 2]
    assert result.done_ns == 70_000_000


def test_post_only_rejects_if_marketable_at_arrival():
    result = replay_entry(
        [
            initial(),
            batch(
                5,
                Event("C", "B", 100, 10, 1),
                Event("A", "B", 99, 10, 4),
                Event("A", "A", 100, 10, 5),
            ),
            add_later(),
        ],
        request(),
        verified_start=True,
    )
    assert result.status == "post_only_rejected"
    assert result.fills == ()


def test_gap_and_unknown_start_fail_closed():
    with pytest.raises(UnreliableBook, match="initial"):
        replay_entry([initial()], request(), verified_start=False)
    with pytest.raises(UnreliableBook, match="Gap"):
        replay_entry(
            [initial(), batch(15, Event("N", "N", 0, 0, 0, flags=4))],
            request(),
            verified_start=True,
        )


def test_risk_cancel_allows_fills_until_cancel_is_effective():
    result = replay_entry(
        [
            initial(),
            add_later(),
            execution(21, 1, 10),
            execution(22, 3, 2),
            execution(26, 3, 2),
            execution(34, 3, 2),
            execution(36, 3, 2),
        ],
        request(),
        verified_start=True,
        marks=[(25_000_000, 100.0 / 1_000_000_000)],
    )
    assert result.risk_trigger == "stop"
    assert result.done_ns == 35_000_000
    assert [fill.shares for fill in result.fills] == [2, 2, 2]


def test_partial_inventory_uses_crossed_exit_and_both_fees(opened):
    import pandas as pd

    from ai_hft.backtest.execution import Execution
    from ai_hft.backtest.passive.trade import Passive, simulate_opportunity
    from ai_hft.strategy.risk import Risk

    clock = pd.date_range(opened, periods=10, freq="s")
    frame = pd.DataFrame(
        {
            "crwv_mid": [100.0, 100.0, *[100.4] * 8],
            "crwv_bid": 99.98,
            "crwv_ask": 100.02,
            "crwv_rv_60s": 0.001,
            "crwv_spread_bps": 4.0,
            "crwv_bid_size": 100,
            "crwv_ask_size": 100,
        },
        index=clock,
    )
    quotes = pd.DataFrame(
        {
            "bid": frame["crwv_mid"] - 0.02,
            "ask": frame["crwv_mid"] + 0.02,
            "bid_size": 100,
            "ask_size": 100,
            "arrival": clock + pd.Timedelta(milliseconds=100),
            "observed": clock + pd.Timedelta(milliseconds=120),
        },
        index=clock,
    )
    px = 99_980_000_000
    ask = 100_020_000_000
    events = [
        Batch(opened.value, (Event("A", "B", px, 10, 1), Event("A", "A", ask, 10, 2))),
        Batch(opened.value + 150_000_000, (Event("A", "B", px, 10, 3),)),
        Batch(opened.value + 200_000_000, (Event("C", "B", px, 10, 1),)),
        Batch(opened.value + 250_000_000, (Event("F", "B", px, 3, 3), Event("C", "B", px, 3, 3))),
        Batch(opened.value + 1_500_000_000, (Event("N", "N", 0, 0, 0),)),
    ]
    result = simulate_opportunity(
        frame,
        quotes,
        events,
        opened,
        1,
        verified_start=True,
        execution=Execution(),
        risk=Risk(entry_open_seconds=0, liquidation_seconds=1),
        passive=Passive(rest_ms=1000),
        horizon=3,
    )
    assert result["status"] == "completed"
    assert result["entry_status"] == "partial"
    assert result["filled"] == 3
    assert result["exit_reason"] == "target"
    assert result["exit_fill_ns"] == quotes["observed"].iloc[2].value
    assert result["net_pnl"] == pytest.approx(3 * (100.38 * 0.9999 - 99.98) - 0.03)


def test_mbo_adapter_preserves_group_across_chunks(monkeypatch, tmp_path):
    from types import SimpleNamespace

    import pandas as pd

    from ai_hft.backtest.passive import databento

    fields = {
        "ts_recv": 120,
        "ts_event": 100,
        "publisher_id": 2,
        "instrument_id": 42,
        "channel_id": 0,
        "sequence": 4,
        "price": 99_000_000_000,
        "size": 1,
    }
    one = pd.DataFrame([{**fields, "action": "F", "side": "B", "order_id": 9, "flags": 0}])
    two = pd.DataFrame([{**fields, "action": "C", "side": "B", "order_id": 9, "flags": 128}])
    store = SimpleNamespace(
        dataset="XNAS.ITCH",
        schema="mbo",
        stype_in="raw_symbol",
        symbols=["CRWV"],
        to_df=lambda **_: iter([one, two]),
    )
    monkeypatch.setattr(databento, "open_store", lambda _: store)
    assert list(databento.batches(tmp_path / "unused")) == [
        Batch(
            120,
            (
                Event("F", "B", fields["price"], 1, 9, sequence=4, event_ns=100, receive_ns=120),
                Event(
                    "C",
                    "B",
                    fields["price"],
                    1,
                    9,
                    flags=128,
                    sequence=4,
                    event_ns=100,
                    receive_ns=120,
                ),
            ),
        )
    ]


def test_snapshot_sequences_are_atomic_and_prearrival_book_is_captured(opened):
    import pandas as pd

    from ai_hft.backtest.passive.session import Window, scan

    px = 99_980_000_000
    ask = 100_020_000_000
    t = opened.value
    rows = [
        Batch(
            t - 2_000_000_000,
            (
                Event("R", "N", 0, 0, 0, flags=8),
                Event("A", "B", px, 10, 1, sequence=5),
                Event("A", "A", ask, 9, 2, sequence=6),
            ),
        ),
        Batch(t + 100_000_000, (Event("C", "B", px, 2, 1, sequence=7),)),
        Batch(t + 200_000_000, (Event("A", "B", px, 12, 3, sequence=8),)),
        Batch(t + 3_000_000_000, (Event("N", "N", 0, 0, 0, sequence=9),)),
    ]
    frame = pd.DataFrame(
        {
            "crwv_bid": 99.98,
            "crwv_ask": 100.02,
            "crwv_bid_size": 10,
            "crwv_ask_size": 9,
            "crwv_quote_valid": True,
        },
        index=pd.DatetimeIndex([opened]),
    )
    window = Window(t + 100_000_000, t + 400_000_000)
    audit = scan(rows, frame, [window])
    assert audit["prices_and_depth_agree"] == 1
    assert window.book.orders[1][2] == 8
    assert 3 not in window.book.orders
    assert window.batches == rows[2:]


def test_opposite_add_at_live_limit_is_ambiguous_not_filled():
    result = replay_entry(
        [
            initial(),
            add_later(),
            batch(
                22,
                Event("C", "B", 100, 10, 1),
                Event("C", "B", 100, 30, 3),
                Event("A", "B", 99, 10, 4),
                Event("A", "A", 100, 10, 5),
            ),
        ],
        request(),
        verified_start=True,
    )
    assert result.status == "ambiguous_cross"
    assert result.fills == ()
