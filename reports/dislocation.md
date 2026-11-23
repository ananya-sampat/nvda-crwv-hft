# CRWV intraday liquidity dislocation study

**No candidate demonstrated credible positive net profitability.** The
120-minute replenishment reversal ranked highest among active development
variants. It earned $1.25 net on two trades in June–July and lost money in
July and at 500 ms. Frozen August–September validation completed zero
trades. There is no validation trade-level profitability estimate.

## Signal and execution

The rule measures a 15-minute CRWV midpoint move relative to earlier
volatility. The reference is the root-sum-squared one-minute returns
over a trailing 60-minute window ending before the 15-minute move,
scaled to 15 minutes and floored at 10 basis points. It evaluates every
five minutes. A signal needs a shock of at least two reference units
and a same-direction deviation from Nasdaq session VWAP of at least
one unit. VWAP uses the actual available price and volume of regular
session Nasdaq prints. No consolidated-market VWAP was supplied.

- **Replenishment reversal.** Trade against the move after prior order flow
  supported it, current three-minute OFI has reversed, and depth has recovered
  at least 15% from its recent trough. Require observed withdrawal or a
  stronger, 35% replenishment.
- **Withdrawal momentum.** Trade with the move when three-minute top-of-book
  depth is at least 15% lower or spread is at least 20% wider than its
  pre-move reference. Three-minute aggregate OFI must support the move and
  the five-minute signed flow balance must show at least three net minutes
  in the same direction.

The study crossed those two mechanisms with 30-, 60- and 120-minute
maximum holds. No broader-market control was available. NVDA was
recorded as context and was excluded from fitting and selection. At the
candidate-second level in development, its 15-minute return aligned with
2 of 22 reversal directions and 19 of 19 momentum directions. Those
small conditional counts do not isolate NVDA’s incremental predictive value.

The marketable order simulator uses the same Nasdaq quote, latency,
visible-depth limit, stale-quote rule, 1 bp slippage per leg and $0.005
per-share fee per leg as the prior studies. Risk uses a $25,000 fixed
denominator, a $10,000 exposure cap, a $10 per-trade sizing budget and a
$125 daily loss cutoff. The study fixed a 65 bp stop and 125 bp target
for these longer holds. It also exits at the maximum holding time and
enforces session liquidation, with a 90-second buffer. An order can
enter only when a full configured hold fits before that buffer. A 120-minute
hold therefore excludes entries from about 14:00 Eastern on a normal day,
even when a stop or target could exit sooner.

The initial engineering pass retained the earlier strategy’s one-second
sizing-volatility input. It generated 41 unique mechanism candidates
across development, but no isolated path completed. That sizing estimator
was missing at some valid minute-scale decisions because it requires a
continuous valid one-second path. The archived rerun changed only the
sizing reference to the root mean square of one-minute returns over the
latest 60 minutes. The engine scales that value by the square root of the
holding minutes. Costs and dollar risk limits were preserved. This correction
was made before reading August–September. No signal threshold was tuned.

## Selection discipline

April–May supplied labels for June and April–June supplied labels for
July. Each candidate path used the executable entry and existing
stop, target, timeout and exit fills, including fees and slippage.
Training required both decision and realized exit to precede the next
fold. It downweighted overlapping labels by mean inverse concurrency,
took a mean within each day, and shrank the resulting daily mean
toward zero with ten zero-return pseudo-sessions. The forecast is
expected net basis points conditional on a closed path. The entry
gate retains the original volatility-adaptive margin without charging
estimated costs twice. The double-cost scenario subtracts the
incremental round-trip fee and slippage from the forecast.

The development gate required at least 20 completed base-case trades,
positive net results in June and July, positive total net in both
execution stresses and maximum drawdown of no more than 1%. No candidate
passed. The highest-ranked active candidate, ordered by worse monthly
P&L then total P&L, was archived as a diagnostic only. Its coefficients
were fit once through July 31 and frozen before validation. The 120-minute
forecast was +16.68 net bp from just five completed training paths across
five days, with an unshrunk mean of +50.04 bp. That forecast had a thin
empirical basis.

## Development results

| Variant at 100 ms | Completed trades | June net | July net | Total net |
| --- | ---: | ---: | ---: | ---: |
| Replenishment reversal, 30 min | 3 | +$3.78 | −$3.87 | −$0.09 |
| Replenishment reversal, 60 min | 3 | +$3.78 | −$3.47 | +$0.31 |
| Replenishment reversal, 120 min | 2 | +$2.38 | −$1.13 | +$1.25 |
| Withdrawal momentum, 30/60/120 min | 0 each | $0.00 | $0.00 | $0.00 |

Withdrawal momentum abstained after nonpositive earlier-session forecasts.
The selected 120-minute reversal had a 0.0045% maximum daily drawdown,
$194.44 peak entry notional and 1.39 hours of invested time across the
43 development evaluation sessions, or 0.50% of scheduled time. Its
profit factor was 2.10 on two trades. The 500 ms stress lost $2.42 on
three trades. The double-cost case earned $1.14 on two trades. The
five-session block interval for average base-case daily net P&L was
−$0.079 to +$0.166. The one-sided joint max-statistic bootstrap across
all six candidates gave an adjusted p-value of 0.491 for this variant.
The low exposure and small sample limit what the drawdown and ratios
can establish.

## Frozen validation

August and September each supplied 21 sessions. At 100 ms, the frozen
rule produced eight signals. Two failed the decision-time liquidity
check, five failed the full-horizon session cutoff, and the remaining
entry failed the modeled arrival check. An independent replay of these
eight opportunities reconciled the same dispositions even with the
prediction filter bypassed. All three execution scenarios had zero
trades, zero P&L, zero exposure and no defined profit factor. The flat
equity curve records inactivity. It provides no estimate of an edge or
of the economics of a more frequently triggered rule.

![Development results, frozen validation and opportunity diagnostics](../results/figures/dislocation-validation.png)

The June–July estimate and the August–September executable opportunity
count are too sparse to support deployment or more threshold selection
on the same data. October–November remained excluded. Genuinely unseen
sessions remain reserved for confirmation of a future candidate.

## Reproduce

```bash
python scripts/run_dislocation.py --output results/backtests/dislocation-reproduction
python scripts/report_dislocation.py --run results/backtests/dislocation-reproduction
pytest
```

The canonical archive contains the frozen candidate, input fingerprints,
fold fits, underlying training labels, candidate and order dispositions,
exposure and uncertainty tables. The initial sizing attempt is archived
separately. Earlier experiments retain their original results.
