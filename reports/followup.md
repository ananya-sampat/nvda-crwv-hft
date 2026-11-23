# Follow-up study of CRWV execution and signal quality

**No candidate earned positive net validation P&L with meaningful activity.**
The strongest active result was the 15-minute CRWV liquidity-shock reversal.
It made $9.67 at the simulated fill midpoints and lost $17.16 after modeled
costs across 50 trades. August and September were both negative after costs.
October–November is the archived, already-examined evaluation of the original
strategy. The follow-up used April–July development and August–September
walk-forward validation only.

## Where the original candidates stopped

The replay loaded the original fold weights and execution settings. It
reproduced all 588 recipe-session daily P&Ls, order-rejection counts and
closing inventories at 100 ms. Each candidate-second is counted once at its
first disposition within a recipe. Several recipes can count the same second.

| Disposition | Candidate decisions |
| --- | ---: |
| Candidate signals | 556,316 |
| Forecast abstained | 270,786 |
| Cost and safety-margin rejection | 285,522 |
| Decision-time liquidity rejection | 1 |
| Risk and session limits | 5 |
| Existing position or pending order | 0 |
| Entry order rejected at modeled arrival | 1 |
| Entry filled and round trip completed | 1 |

The rule calibration abstains when its fitted slope is zero. Ridge abstains
when its forecast direction disagrees with the candidate signal. Of the
285,530 decisions with a directional forecast, 285,507 failed to clear
estimated costs alone, another 15 failed the safety margin, and eight passed
both. Position and pending-order rules blocked zero candidates downstream. The unchanged execution replay indicates that
sizing and order handling were secondary causes of sparse activity. The
per-recipe and daily counts are available in the audit CSVs.

The trade gate estimates a round-trip spread plus fees and modeled slippage,
then requires a volatility-dependent margin. The median estimated round-trip
cost in the first study was 7.76 basis points before that margin. Comparing
midpoint forecasts to this hurdle is economically necessary. One design
mismatch remains. Training predicts the midpoint at a fixed horizon, while
the simulator can exit earlier. A high fixed-horizon forecast can coexist
with an adverse path or insufficient liquidity at actual exit.

![Original candidate attrition](../results/figures/followup-entry-funnel.png)

## Local order flow and NVDA

I compared three standardized Ridge forecast specifications on identical
complete rows sampled every 15 seconds. The models used CRWV depth imbalance
and order flow, NVDA return shock and order-flow persistence, or both blocks.
Each model used the same training dates and predicted the CRWV midpoint
return. The table reports out-of-sample R² against a zero-return forecast.

| Fold | Horizon | Paired rows | CRWV flow | NVDA | Combined |
| --- | ---: | ---: | ---: | ---: | ---: |
| August | 60 s | 7,361 | −0.000170 | 0.000179 | −0.000005 |
| August | 600 s | 6,667 | −0.000185 | 0.000017 | −0.000361 |
| September | 60 s | 11,533 | 0.000128 | −0.000351 | −0.000260 |
| September | 600 s | 10,804 | 0.001578 | −0.000258 | −0.000069 |

Local flow was more informative in September, especially at 600 seconds.
The advantage did not persist in August. Adding NVDA failed to improve on
the stronger individual block in each comparison. That result is specific
to these features and horizons. In the separate trading comparison, local
signals found executable entries while the NVDA momentum comparator
produced no fills at any tested horizon.

## Longer-horizon strategy comparison

The nine variants crossed three prespecified mechanisms with 5-, 10- and
15-minute forecast horizons. Liquidity reversal required a CRWV price shock,
opposing displayed imbalance and a confirming one-second OFI reversal.
Volatility momentum required high trailing CRWV volatility, a 30-second
move and inventory-side confirmation from depth and five-second OFI. NVDA
momentum used an NVDA price shock and CRWV depth confirmation. Expected
directional returns were calibrated by side and signal-strength bucket,
with equal session weights and twenty zero-return pseudo-sessions.
The August fit used April–July. The September fit also used August.

Execution retained the original spreads, fees, slippage, freshness,
displayed participation and entry risk. The horizon variants used time,
stop, target and session exits. The original signal-reversal and sub-cost
exits were disabled for this explicitly different mechanism. The maximum
holding horizon was not the realized duration. At 15 minutes, the reversal
averaged 335 seconds and 48 of 50 trades exited via stop or target.

| Active recipe | Trades, 100 ms | Aug net | Sep net | Total net | Max drawdown | 500 ms net | Double fees and slippage net |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| CRWV liquidity reversal, 10 min | 37 | −$6.39 | −$15.60 | −$21.99 | −0.133% | −$41.82 | −$31.68 |
| CRWV liquidity reversal, 15 min | 50 | −$3.15 | −$14.01 | −$17.16 | −0.116% | −$38.65 | −$34.90 |
| CRWV volatility momentum, 10 min | 70 | −$20.96 | −$2.67 | −$23.63 | −0.119% | −$24.25 | −$13.60 |

The other six recipes completed no base-case trades. The 15-minute reversal
had the smallest base-case loss among active recipes and positive gross P&L
in both months. Its $26.83 in execution costs outweighed its gross gains.
Its descriptive 95% block-bootstrap interval for mean daily net P&L was
−$1.31 to $0.42. The volatility momentum candidate traded more often and
lost less under execution stress, but also lost in both months. The
double-cost case changes the set of admitted orders, which can reduce
losses by reducing activity. No candidate is selected for deployment.

![Longer-horizon validation and cost sensitivity](../results/figures/followup-validation.png)

## Next experiment

Test the **15-minute CRWV liquidity reversal with an execution-aligned
training target**. For each eligible training event, replay the existing
arrival clock, displayed-depth cap, fixed stop, target, and timeout. Train
a single shrinkage estimate of net dollars per share using the simulated
path, including fees and slippage. Keep entry direction, execution
assumptions, and chronological splits fixed. Report entry-fill probability
separately from conditional net return. Compare with the current midpoint
calibration on identical candidate events.

This experiment addresses the specific mismatch observed here. Most trades
exited before the 15-minute midpoint label matured. A model selected with
this already-used August–September sample would still need new, untouched
sessions for confirmatory evaluation.

## Reproduce

Run from the repository root with the existing prepared data and original
validation archive. The follow-up runner preserves the first study’s files
and expects a fresh output directory.

```bash
python scripts/audit_candidates.py
python scripts/run_followup.py
python scripts/compare_signal_information.py
pytest
```

The walk-forward notebook renders the diagnostics and charts from the
archived CSVs. The original freeze fingerprint refers to the original
source tree. The added simulator instrumentation is recorded separately.
