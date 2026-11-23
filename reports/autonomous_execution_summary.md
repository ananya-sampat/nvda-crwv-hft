# Autonomous research execution summary

Completed 37 signal configurations (35 mechanism configurations plus two drift baselines), then six capacity replays across 84 development and 42 reused validation sessions. Both stocks were screened; shortlisted configurations used event-level arrival-state IOC at 100/500/1000 ms plus doubled explicit costs and long-only diagnostics. October–November remains previously examined history; no genuine forward data were used.

The paper candidate, NVDA opening-range acceptance at $25 risk/trade, earned +$131.52 on 73 trades at 500 ms across pooled April–September, Sharpe 1.55, maximum daily-close drawdown -0.299% on $25,000. Its mean daily 95% block-bootstrap interval [-$0.44,+$2.57] spans zero. Reused validation net was +$17.66, becoming -$11.83 under doubled costs. June and August lost money. Positive selected historical P&L does not establish profitable alpha.

All 56 tests passed, 0 failures. Standalone paper replay matched a completed research trade exactly, including integer-nanosecond clocks and shares; fees, borrow and net cash reconcile. Current-search development max-statistic bootstrap compares 43 daily portfolios; minimum adjusted p=0.9780. This correction cannot remove the older/adaptive search history.

Generated: machine-readable experiment registry (57 stage records), separate source-backed legacy registry, leaderboard CSV, capacity-period metrics, source-hashed paper freeze, four diagnostic PNGs, notebook 06, report, pinned cached-data requirements and one-command checkpointed loop. Failures include an initial missing spread feature in the projected read and an uninitialized refinement context in the capacity worker; both were fixed before publishing affected per-session results, with logs retained. No synthetic fallback or new paid dataset was used.

The original project is preserved at Documents/nvda-crwv-hft. This writable continuation is Documents/Projects/nvda-crwv-hft, with read-only source-data/prior-result links. Do not write preparation outputs through those links. Final policy: **NO_TRADE for live deployment; frozen paper candidate only**. No research process is claimed to continue after this execution ends.

Reproduce/resume: `PYTHONPATH=src python scripts/run_research_loop.py --budget-seconds 1200 --workers 2`. Installation and diagnostic/forward replay instructions are in README.md. New-session forward mode rejects all dates through November 20, 2026 and reserves subsequent evaluation dates against repeated forward labeling.
