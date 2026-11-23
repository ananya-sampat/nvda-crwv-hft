"""Fixed October–November evaluation; imports frozen strategy and simulator unchanged."""

from __future__ import annotations

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path

import exchange_calendars as xc
import numpy as np
import pandas as pd

from ai_hft.backtest.continuation_audit import arrival_ioc
from ai_hft.backtest.engine import simulate
from ai_hft.backtest.execution import Execution
from ai_hft.backtest.metrics import summary
from ai_hft.final_project import (
    EVENT_COLUMNS,
    cash_ledger,
    read_frame,
    reconcile,
    scenarios,
    validate_events,
    validate_frame,
)
from ai_hft.strategy.opening_range import OpeningRangeAcceptance, OpeningRangeConfig
from ai_hft.strategy.risk import Risk

OUT = Path("results/final_holdout")
CASES = ("ioc_500ms", "ioc_100ms", "ioc_1000ms", "double_cost")


def fingerprint(path: Path) -> str:
    return sha256(path.read_bytes()).hexdigest()


def verify_freeze(out: Path = OUT) -> dict:
    freeze = json.loads((out / "frozen_configuration.json").read_text())
    for name, expected in freeze["source_sha256"].items():
        if fingerprint(Path(name)) != expected:
            raise ValueError(f"Frozen source/config changed: {name}")
    return freeze


def verify_original(out: Path = OUT) -> dict:
    freeze = verify_freeze(out)
    cfg = freeze["strategy_configuration"]
    folder = out / "original_replay"
    trades = pd.read_csv(folder / "private/trades.csv")
    daily = pd.read_csv(folder / "private/daily.csv")
    check = reconcile(trades, daily, cfg)
    primary = trades[trades.scenario.eq("ioc_500ms")]
    assert len(primary) == 73
    assert np.isclose(primary.net_pnl.sum(), freeze["expected_original"]["net_pnl"], atol=1e-8)
    return check


def coverage(out: Path = OUT) -> tuple[dict, dict[str, Path]]:
    freeze = verify_freeze(out)
    cfg = freeze["strategy_configuration"]
    expected = (
        xc.get_calendar("XNAS")
        .sessions_in_range("2026-10-01", "2026-11-20")
        .strftime("%Y-%m-%d")
        .tolist()
    )
    root = Path(cfg["data"]["processed_root"])
    paths, records = {}, []
    for day in expected:
        files = list(root.glob(f"**/features/{day}.parquet"))
        record = {"date": day, "expected_session": True, "feature_partitions": len(files)}
        if len(files) > 1:
            raise ValueError(f"Duplicate prepared day: {day}")
        if files:
            path = files[0]
            event = path.parents[1] / "events" / day / "NVDA.parquet"
            manifest_path = path.parents[1] / "manifest.json"
            manifest = json.loads(manifest_path.read_text())
            sources = manifest["sources"]
            raw_ok = all(
                Path(s["path"]).is_file() and Path(s["path"]).stat().st_size == s["bytes"]
                for s in sources
            )
            mappings = [s.get("mappings", {}).get("NVDA", []) for s in sources]
            record.update(
                feature_path=str(path),
                event_path=str(event),
                feature_sha256=fingerprint(path),
                manifest_sha256=fingerprint(manifest_path),
                normalized_events_present=event.exists(),
                raw_sources_present_size_matches=raw_ok,
                source_metadata=[
                    {
                        k: s.get(k)
                        for k in [
                            "path",
                            "bytes",
                            "dataset",
                            "schema",
                            "start",
                            "end_exclusive",
                            "partial",
                            "not_found",
                        ]
                    }
                    for s in sources
                ],
                nvda_symbology=mappings,
            )
            mapping_ok = all(
                any(m["start_date"] <= day < m["end_date"] for m in items) for items in mappings
            )
            session_meta = manifest["sessions"][day]["coverage"]["NVDA"]
            calendar = xc.get_calendar("XNAS")
            boundary_ok = pd.Timestamp(session_meta["first_event"]) <= calendar.session_open(
                day
            ) + pd.Timedelta(seconds=2) and pd.Timestamp(
                session_meta["last_event"]
            ) >= calendar.session_close(day) - pd.Timedelta(seconds=2)
            record.update(
                nvda_day_mapping_complete=mapping_ok,
                regular_session_boundaries_present=boundary_ok,
                symbology_partial_warning=any(
                    "NVDA" in source.get("partial", []) for source in sources
                ),
            )
            # DBN `partial` describes symbol resolution, not missing market records.
            # Never suppress it: require day-effective mapping and observed session bounds.
            if (
                not event.is_file()
                or not raw_ok
                or not mapping_ok
                or not boundary_ok
                or any("NVDA" in source.get("not_found", []) for source in sources)
            ):
                raise ValueError(f"Incomplete or unverifiable licensed input {day}")
            paths[day] = path
        records.append(record)
    result = {
        "requested_start": "2026-10-01",
        "requested_end": "2026-11-20",
        "expected_sessions": len(expected),
        "available_sessions": len(paths),
        "missing_sessions": sorted(set(expected) - set(paths)),
        "eligible_sessions": list(paths),
        "sessions": records,
        "interpretation": "Strategy-frozen historical evaluation, not an independent research-program holdout.",
    }
    (out / "coverage.json").write_text(json.dumps(result, indent=2))
    if not paths:
        raise ValueError("No real eligible data; no synthetic fallback")
    return result, paths


def replay_session(task: tuple) -> dict:
    day, path_text, cfg, labels, checkpoint = task
    path = Path(path_text)
    frame = read_frame(path)
    audit = validate_frame(frame, day)
    eventpath = path.parents[1] / "events" / day / "NVDA.parquet"
    events = pd.read_parquet(eventpath, columns=EVENT_COLUMNS)
    audit.update(validate_events(events))
    audit["feature_sha256"] = fingerprint(path)
    audit["event_sha256"] = fingerprint(eventpath)
    strategy = OpeningRangeAcceptance(OpeningRangeConfig(**cfg["strategy"]))
    risk = Risk(**cfg["risk"])
    side, signal = strategy.generate(frame, risk.liquidation_seconds)
    target = strategy.execution_frame(frame)
    executions = scenarios(cfg)
    quote_cache = {}
    rows, trades, checks, orders = [], [], [], []
    for label in labels:
        ex = executions[label]
        if ex.latency_ms not in quote_cache:
            quote_cache[ex.latency_ms] = arrival_ioc(
                events,
                frame.index,
                replace(Execution(**cfg["execution"]), latency_ms=ex.latency_ms),
            )
        quotes = quote_cache[ex.latency_ms]
        trace = []
        closed, info = simulate(
            target,
            quotes,
            side,
            day,
            cfg["strategy"]["horizon_seconds"],
            ex,
            risk,
            signal_exits=False,
            direction_only=True,
            trace=trace,
        )
        if info["unresolved_shares"]:
            raise ValueError(f"Unresolved inventory {day}/{label}; affected results invalid")
        for t in closed:
            t.pop("expected_edge_bps", None)
            t["scenario"] = label
            t["fill_gross_pnl"] = t["side"] * t["shares"] * (t["exit_price"] - t["price"])
            t["total_modeled_costs"] = (
                t["spread_cost"] + t["slippage"] + t["fees"] + t["borrow_cost"]
            )
            for leg, decision in [("entry", t["decision_ns"]), ("exit", t["exit_decision_ns"])]:
                row = quotes.loc[pd.Timestamp(decision, unit="ns", tz="UTC")]
                assert row.quote_observed <= row.arrival
                assert row.arrival - row.ts_event <= pd.Timedelta(milliseconds=ex.max_age_ms)
                checks.append({"date": day, "scenario": label, "leg": leg, "causal": True})
            assert t["fill_ns"] >= t["decision_ns"] + ex.latency_ms * 1_000_000
            assert t["exit_fill_ns"] >= t["exit_decision_ns"] + ex.latency_ms * 1_000_000
            assert t["exit_fill_ns"] < frame.index[-1].value + 1_000_000_000
            assert t["shares"] <= risk.max_shares
            assert np.isclose(t["gross_pnl"] - t["total_modeled_costs"], t["net_pnl"], atol=1e-8)
            trades.append(t)
        rows.append({**info, "scenario": label, "signals": int(side.notna().sum())})
        orders.extend({**r, "date": day, "scenario": label} for r in trace)
    result = {
        "daily": rows,
        "trades": trades,
        "audit": {**audit, **signal},
        "checks": checks,
        "orders": orders,
        "replay_source_sha256": fingerprint(Path(__file__)),
    }
    Path(checkpoint).write_text(
        json.dumps(
            result,
            default=lambda value: value.item() if isinstance(value, np.generic) else str(value),
        )
    )
    return result


def daily_bootstrap(
    values: np.ndarray, block: int = 5, seed: int = 20261123, count: int = 10000
) -> dict:
    values = np.asarray(values, dtype=float)
    if len(values) < block or not np.isfinite(values).all():
        raise ValueError("Insufficient/nonfinite data for prescribed block bootstrap")
    rng = np.random.default_rng(seed)
    starts = rng.integers(
        0, len(values) - block + 1, size=(count, int(np.ceil(len(values) / block)))
    )
    indices = (starts[..., None] + np.arange(block)).reshape(count, -1)[:, : len(values)]
    means = values[indices].mean(axis=1)
    lo, hi = np.quantile(means, [0.025, 0.975])
    return {
        "block_sessions": block,
        "replicates": count,
        "mean_daily_pnl": float(values.mean()),
        "mean_ci_low": float(lo),
        "mean_ci_high": float(hi),
        "total_ci_low": float(lo * len(values)),
        "total_ci_high": float(hi * len(values)),
    }


def performance(daily: pd.DataFrame, trades: pd.DataFrame, capital: float) -> pd.DataFrame:
    rows = []
    for case, group in daily.groupby("scenario"):
        for period, days in [("all", group), *list(group.groupby(group.date.str[:7]))]:
            selected = trades[trades.scenario.eq(case) & trades.date.isin(days.date)]
            row = summary(days.sort_values("date"), selected, capital)
            row.update(
                scenario=case,
                period=period,
                executable_gross_pnl=float(selected.fill_gross_pnl.sum()),
                total_modeled_costs=float(selected.total_modeled_costs.sum()),
                borrow_cost=float(selected.borrow_cost.sum()),
                fees_and_borrow=float((selected.fees + selected.borrow_cost).sum()),
                no_trade_sessions=int(len(days) - selected.date.nunique()),
                average_pnl_per_trade=float(selected.net_pnl.mean()) if len(selected) else 0.0,
                daily_pnl_volatility=float(days.net_pnl.std()),
                annualized_fixed_capital_volatility=float(
                    days.net_pnl.std() / capital * np.sqrt(252)
                ),
                trade_sessions_fraction=float(selected.date.nunique() / len(days)),
            )
            row.update(daily_bootstrap(days.sort_values("date").net_pnl.to_numpy()))
            rows.append(row)
    return pd.DataFrame(rows)


def aggregate(out: Path, phase: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    cfg = verify_freeze(out)["strategy_configuration"]
    bundles = [
        json.loads(p.read_text())
        for p in sorted((out / "private/checkpoints" / phase).glob("*.json"))
    ]
    daily = pd.DataFrame([row for b in bundles for row in b["daily"]]).sort_values(
        ["scenario", "date"]
    )
    trades = pd.DataFrame([row for b in bundles for row in b["trades"]]).sort_values(
        ["scenario", "date"]
    )
    check = reconcile(trades, daily, {**cfg, "skip_archive": True})
    cash = cash_ledger(trades, cfg["risk"]["capital"])
    prefix = out if phase == "base" else out / "private/diagnostics"
    prefix.mkdir(exist_ok=True)
    daily["net_equity"] = cfg["risk"]["capital"] + daily.groupby("scenario").net_pnl.cumsum()
    daily.to_csv(prefix / "daily_pnl.csv", index=False)
    trades.to_csv(prefix / "trades.csv", index=False)
    performance(daily, trades, cfg["risk"]["capital"]).to_csv(prefix / "metrics.csv", index=False)
    cash.to_csv(out / "private" / f"{phase}_cash_inventory.csv", index=False)
    pd.DataFrame([b["audit"] for b in bundles]).to_csv(
        out / "private" / f"{phase}_data_audit.csv", index=False
    )
    pd.DataFrame([r for b in bundles for r in b["checks"]]).to_csv(
        out / "private" / f"{phase}_causal_checks.csv", index=False
    )
    pd.DataFrame([r for b in bundles for r in b["orders"]]).to_csv(
        out / "private" / f"{phase}_orders.csv", index=False
    )
    (out / "private" / f"{phase}_accounting.json").write_text(json.dumps(check, indent=2))
    return daily, trades


def run(out: Path, phase: str, workers: int) -> None:
    original = verify_original(out)
    freeze = verify_freeze(out)
    cfg = freeze["strategy_configuration"]
    cov, paths = coverage(out)
    if phase == "diagnostics":
        if not (out / "base_result_record.json").exists():
            raise ValueError("Record base evaluation before diagnostics")
        record = json.loads((out / "base_result_record.json").read_text())
        for name, digest in record["base_output_sha256"].items():
            assert fingerprint(out / name) == digest, "Base results changed before diagnostics"
    labels = ["ioc_500ms"] if phase == "base" else ["ioc_100ms", "ioc_1000ms", "double_cost"]
    checkpoint = out / "private/checkpoints" / phase
    checkpoint.mkdir(parents=True, exist_ok=True)
    tasks = []
    for day, path in paths.items():
        destination = checkpoint / f"{day}.json"
        if destination.exists():
            prior = json.loads(destination.read_text())
            assert prior["replay_source_sha256"] == fingerprint(Path(__file__)), (
                "Checkpoint source changed"
            )
            assert prior["audit"]["feature_sha256"] == fingerprint(path), "Checkpoint data changed"
            assert prior["audit"]["event_sha256"] == fingerprint(
                path.parents[1] / "events" / day / "NVDA.parquet"
            )
        else:
            tasks.append((day, str(path), cfg, labels, str(destination)))
    with ProcessPoolExecutor(max_workers=min(workers, 2)) as pool:
        for result in pool.map(replay_session, tasks, chunksize=1):
            print(f"{phase}: {result['audit']['date']} completed", flush=True)
    daily, trades = aggregate(out, phase)
    assert daily.groupby("scenario").date.nunique().eq(cov["available_sessions"]).all()
    verify_freeze(out)
    if phase == "base":
        record = {
            "recorded_at_utc": datetime.now(UTC).isoformat(),
            "phase": "base_before_diagnostics",
            "base_output_sha256": {
                n: fingerprint(out / n) for n in ["daily_pnl.csv", "trades.csv", "metrics.csv"]
            },
            "original_replay_reconciliation": original,
            "strategy_code_unchanged": True,
        }
        (out / "base_result_record.json").write_text(json.dumps(record, indent=2))
    else:
        base_d = pd.read_csv(out / "daily_pnl.csv")
        base_t = pd.read_csv(out / "trades.csv")
        all_d = pd.concat([base_d, daily], ignore_index=True)
        all_t = pd.concat([base_t, trades], ignore_index=True)
        sensitivity = performance(all_d, all_t, cfg["risk"]["capital"])
        sensitivity.to_csv(out / "execution_sensitivity.csv", index=False)
    print(f"{phase}: all sessions completed; accounting and frozen hashes passed.", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase", choices=["base", "diagnostics"], required=True)
    parser.add_argument("--output", type=Path, default=OUT)
    parser.add_argument("--workers", type=int, default=2)
    args = parser.parse_args()
    run(args.output, args.phase, args.workers)


if __name__ == "__main__":
    main()
