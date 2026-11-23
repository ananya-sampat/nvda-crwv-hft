"""Independently check saved later-period ledgers, causality, costs and publication links."""

from __future__ import annotations

import json
import re
from datetime import UTC, datetime
from pathlib import Path

import exchange_calendars as xc
import nbformat
import numpy as np
import pandas as pd

from ai_hft.final_project import cash_ledger, read_frame, validate_frame
from ai_hft.holdout_evaluation import OUT, fingerprint, verify_freeze, verify_original
from ai_hft.strategy.opening_range import OpeningRangeAcceptance, OpeningRangeConfig


def validate():
    freeze = verify_freeze()
    verify_original()
    cfg = freeze["strategy_configuration"]
    capital = cfg["risk"]["capital"]
    cov = json.loads((OUT / "coverage.json").read_text())
    manifest = json.loads((OUT / "validation_manifest.json").read_text())
    base_record = json.loads((OUT / "base_result_record.json").read_text())
    for record in [manifest["output_sha256"], base_record["base_output_sha256"]]:
        for name, digest in record.items():
            assert fingerprint(OUT / name) == digest, name
    assert fingerprint(OUT / "frozen_configuration.json") == manifest["freeze_sha256"]
    base_time = pd.Timestamp(base_record["recorded_at_utc"])
    checkpoints = sorted((OUT / "private/checkpoints/diagnostics").glob("*.json"))
    assert len(checkpoints) == cov["available_sessions"]
    assert all(p.stat().st_mtime >= base_time.timestamp() for p in checkpoints)
    daily = pd.concat(
        [
            pd.read_csv(OUT / "daily_pnl.csv"),
            pd.read_csv(OUT / "private/diagnostics/daily_pnl.csv"),
        ],
        ignore_index=True,
    )
    trades = pd.concat(
        [pd.read_csv(OUT / "trades.csv"), pd.read_csv(OUT / "private/diagnostics/trades.csv")],
        ignore_index=True,
    )
    metrics = pd.read_csv(OUT / "execution_sensitivity.csv")
    mandatory = [
        "sessions",
        "trades",
        "net_pnl",
        "executable_gross_pnl",
        "total_modeled_costs",
        "net_return",
        "sharpe",
        "max_drawdown",
        "mean_ci_low",
        "mean_ci_high",
    ]
    assert np.isfinite(metrics[mandatory]).all().all()
    assert daily.unresolved_shares.eq(0).all()
    assert not daily.duplicated(["scenario", "date"]).any()
    expected = set(cov["eligible_sessions"])
    for label, rows in daily.groupby("scenario"):
        assert set(rows.date) == expected
        selected = trades[trades.scenario.eq(label)]
        assert selected.groupby("date").size().le(1).all()
        measured = (
            selected.groupby("date").net_pnl.sum().reindex(rows.date, fill_value=0).to_numpy()
        )
        np.testing.assert_allclose(rows.net_pnl, measured, atol=1e-8, rtol=0)
        equity = capital + np.r_[0.0, rows.net_pnl.cumsum().to_numpy()]
        dd = (equity / np.maximum.accumulate(equity) - 1).min()
        m = metrics[metrics.scenario.eq(label) & metrics.period.eq("all")].iloc[0]
        assert np.isclose(m.max_drawdown, dd)
        assert np.isclose(m.sharpe, np.sqrt(252) * rows.net_pnl.mean() / rows.net_pnl.std())
        assert np.isclose(m.net_return, rows.net_pnl.sum() / capital)
        assert np.isclose(m.executable_gross_pnl, selected.fill_gross_pnl.sum())
        cash = cash_ledger(selected, capital)
        assert cash.groupby(["scenario", "date"]).tail(1).inventory.eq(0).all()
        multiplier = 2 if label == "double_cost" else 1
        latency = {"ioc_100ms": 100, "ioc_500ms": 500, "ioc_1000ms": 1000, "double_cost": 500}[
            label
        ]
        assert (selected.fill_ns >= selected.decision_ns + latency * 1_000_000).all()
        assert (selected.exit_fill_ns >= selected.exit_decision_ns + latency * 1_000_000).all()
        np.testing.assert_allclose(
            selected.fees,
            2 * np.maximum(selected.shares * 0.008 * multiplier, 0.35 * multiplier),
            atol=1e-9,
        )
        np.testing.assert_allclose(
            selected.price,
            selected.quoted_price * (1 + selected.side * 0.0001 * multiplier),
            atol=1e-9,
        )
        np.testing.assert_allclose(
            selected.net_pnl,
            selected.side * selected.shares * (selected.exit_price - selected.price)
            - selected.fees
            - selected.borrow_cost,
            atol=1e-8,
        )
        np.testing.assert_allclose(
            selected.gross_pnl - selected.total_modeled_costs, selected.net_pnl, atol=1e-8
        )
        np.testing.assert_allclose(
            selected.fill_gross_pnl - selected.fees - selected.borrow_cost,
            selected.net_pnl,
            atol=1e-8,
        )
        assert selected.shares.between(1, cfg["risk"]["max_shares"]).all()
        for t in selected.itertuples():
            assert t.exit_fill_ns < xc.get_calendar("XNAS").session_close(t.date).value
    # Independently rebuild minute signals and the sizing arithmetic from causal cached features.
    for record in cov["sessions"]:
        if record["date"] not in expected:
            continue
        path = Path(record["feature_path"])
        assert fingerprint(path) == record["feature_sha256"]
        assert fingerprint(path.parents[1] / "manifest.json") == record["manifest_sha256"]
        frame = read_frame(path)
        validate_frame(frame, record["date"])
        strategy = OpeningRangeAcceptance(OpeningRangeConfig(**cfg["strategy"]))
        side, _ = strategy.generate(frame, cfg["risk"]["liquidation_seconds"])
        sigma = strategy.minute_features(frame).sizing_volatility
        for t in trades[trades.date.eq(record["date"])].itertuples():
            decision = pd.Timestamp(t.decision_ns, unit="ns", tz="UTC")
            assert side.loc[decision] == t.side
            row = frame.loc[decision]
            multiplier = cfg["execution"]["depth_fraction"]
            shares = np.floor(
                min(
                    cfg["risk"]["max_shares"],
                    cfg["risk"]["exposure"] / row.nvda_mid,
                    cfg["risk"]["risk_per_trade"]
                    / (
                        row.nvda_mid
                        * max(
                            cfg["risk"]["stop_bps"] / 10000,
                            sigma.loc[decision] * np.sqrt(cfg["strategy"]["horizon_seconds"] / 60),
                        )
                    ),
                    min(row.nvda_bid_size, row.nvda_ask_size) * multiplier,
                )
            )
            assert t.shares == shares
            assert row.nvda_spread_bps <= cfg["risk"]["max_spread_bps"]
    for phase in ["base", "diagnostics"]:
        checks = pd.read_csv(OUT / "private" / f"{phase}_causal_checks.csv")
        assert checks.causal.all()
        audit = pd.read_csv(OUT / "private" / f"{phase}_data_audit.csv")
        for row in audit.itertuples():
            record = next(r for r in cov["sessions"] if r["date"] == row.date)
            assert fingerprint(Path(record["event_path"])) == row.event_sha256
    notebooks = list(Path("notebooks").glob("0[1-5]_*.ipynb"))
    assert len(notebooks) == 5
    for path in notebooks:
        book = nbformat.read(path, as_version=4)
        nbformat.validate(book)
        for cell in book.cells:
            if cell.cell_type == "code":
                assert cell.execution_count is not None, path
                assert not any(o.output_type == "error" for o in cell.outputs), path
    for path in [
        Path("README.md"),
        Path("reports/FINAL_REPORT.md"),
        Path("reports/FINAL_HOLDOUT_EVALUATION.md"),
        Path("presentation/README.md"),
    ]:
        for target in re.findall(r"!?\[[^\]]*\]\(([^)]+)\)", path.read_text()):
            if "://" not in target and not target.startswith("#"):
                assert (path.parent / target.split("#")[0]).exists(), (path, target)
    verify_freeze()
    manifest["independent_checks"] = {
        "status": "passed",
        "checked_at_utc": datetime.now(UTC).isoformat(),
        "cash_inventory": "passed",
        "signals_and_sizing_reconstructed": "passed",
        "entry_prices_fees_and_pnl": "passed",
        "daily_metrics_recomputed": "passed",
        "event_and_feature_hashes": "passed",
        "base_precedes_diagnostics": "passed",
        "all_eligible_sessions_included": "passed",
        "end_of_day_flat": "passed",
        "notebooks_executed": 5,
        "links": "passed",
    }
    (OUT / "validation_manifest.json").write_text(json.dumps(manifest, indent=2))
    print(json.dumps(manifest["independent_checks"], indent=2))


if __name__ == "__main__":
    validate()
