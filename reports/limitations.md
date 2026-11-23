# Final-project limitations

- The strategy was selected after extensive adaptive research. All historical periods are examined; none is a pristine final holdout. Positive historical profit does not establish alpha.
- Only 73 primary trades across 126 sessions are available. The 95% block-bootstrap interval for mean daily P&L includes zero. June and August lose money; examined August–September loses money under doubled explicit costs.
- Nasdaq venue MBP-1 is not consolidated NBBO. The arrival-state IOC approximation has no order acknowledgement, routing, queue, market impact or matching-engine reconstruction. Quoted depth is not guaranteed executable depth. Slippage, fees and short borrow are modeled assumptions; locate availability is assumed.
- Signals use minute-end midpoint samples, not true intraminute OHLC extrema. The $25 nominal risk budget is not a guaranteed loss cap; gaps, spread and latency can increase realized losses. Maximum drawdown is measured at daily closes and understates intraday risk.
- Both signal and execution clocks are causal under the captured records, but receive timestamps are not the investor's actual production connection latency. Reused historical cost and latency scenarios are sensitivity checks, not independent confirmations.
- Licensed raw data, detailed private ledgers and caches cannot be distributed here. Users must obtain their own license. Derived charts also require review under the applicable agreement before public redistribution.
- In this execution sandbox Jupyter kernel socket binding is denied. All five notebooks were executed in isolated IPython processes with real outputs and nbformat validation. Standard notebook kernels remain available outside this restriction.

The complete discussion and numerical uncertainty are in [FINAL_REPORT.md](FINAL_REPORT.md). Historical limitations are preserved in `archive/pre_final_documentation/`.
