# CRWV passive-entry replay with Nasdaq MBO

This is the order-level follow-up to the [MBP-1 feasibility study](passive_entry.md).
The original marketable-entry results remain archived. Strategy development
and validation use April through September 2026. October–November remains
previously examined history. A new confirmation requires unseen sessions.

## Feed validation

The new Databento batch contains 131 daily UTC shards of `XNAS.ITCH` MBO for
raw-symbol CRWV. Header coverage includes all 126 scheduled April–September
regular sessions. The first pilot mapped CRWV to instrument ID 20613 on
publisher 2, channel 0. The batch did not include a separate status schema.
The replay uses the session calendar, price-book validation and feed flags.
It cannot independently verify every halt or auction state.

On April 1 the full-file replay applied 782,393 adds and 789,386 cancels.
It verified 41,063 displayed execution records against same-sequence cancel
quantities, including 9,767 partial executions. The regular session had
1,603,319 records and no measured timestamp or sequence regressions,
gap flags, or resets. Of 20,345 usable one-second MBP-1 observations,
20,344 matched both reconstructed best prices and displayed sizes.
The mismatch was retained in the audit.

The SDK decoder preserves the original record order and integer prices.
The first packet may be a clear with an opening snapshot or a plain book
clear before premarket. Snapshot order additions can have different
sequences. Live `F_LAST` batches can also contain multiple sequences.
The replay validates execution/cancel pairing by order ID and venue
sequence within each such group and uses the group’s latest availability.
Symbol-filtered venue sequence gaps are expected. Regressions and gap
flags are audited. The full MBO book is built once per session and
subsequent short windows reuse the reconstructed state at arrival.
[Databento Nasdaq MBO normalization](https://databento.com/docs/datasets/xnas-itch)

## Matched experiment

Both arms use the same five-second liquidity-shock reversal direction
and the same forecast gate from the 15-minute experiment. April–May
seeds a June development fold and April–June seeds July. August and
September load the original archived walk-forward coefficients. Each
arm applies the original sizing, volatility, spread, loss, stop,
target and time constraints. Passive entry uses a fixed three-second
rest and the configured entry latency for cancellation latency.
The passive end-of-day admission check adds the finite pending-order
window. Marketable exits retain the original quote and depth model.

The passive order joins the displayed tail only when the proposed limit
is still at the same-side Nasdaq touch on arrival. It receives credit
only for observed same-price executions against later resting orders
after all initial displayed interest ahead has departed. Quote touches,
visible size reductions and unlinked prints are insufficient. The replay
tracks partial quantities, exact simulated prices, time to resolution,
fees and fill-to-mid markouts. Its assumptions include an unchanged
historical tape, displayed priority, full availability of eligible
shorts and no maker rebate. The 500 ms stress increases order and
cancel latency. Double-cost stress doubles both leg fees and marketable
slippage and uses the same corresponding forecast gate in both arms.

A hypothetical live limit can become crossed even when no observed
resting order at that limit traded. This is an ambiguous counterfactual.
The strict arm stops the session at the first such event or unresolved
exit. Affected session P&L and all-period drawdown are undefined.
A separate paired-session report compares dates on which both
portfolios can be scored, and is explicitly conditional on the exclusion.
Queue fills prior to any ambiguity can still be described.

## Results

**The passive arm did not demonstrate a credible net improvement.**
All 126 scheduled research sessions passed the file-level reconstruction
checks, yielding 238,137,074 regular-session records. Across the full files,
all 6,524,160 displayed execution records paired with their display
reductions. No regular-session gap, bad-receive, reset or timestamp or
sequence regression was recorded. On the sampled reconciliation grid
(one second on April 1, 30 seconds otherwise), 110,555 of 110,563 usable
observations matched both MBP-1 prices and sizes.

The marketable arm reproduced the original archived 42 validation sessions
in each of the three scenarios. Its full August–September totals were 50
trades and −$17.16 at 100 ms, 42 and −$38.65 at 500 ms, and 37 and −$34.90
at double costs. The strict passive total is undefined in each scenario
because of unresolved hypothetical crosses. At 100 ms the affected ten
sessions included one partially filled order with unknown remaining
quantity and one earlier completed trade on a subsequently ambiguous day.

The following rows compare **only dates resolved in the indicated
scenario**, including sessions where neither strategy traded. A row
containing fewer passive trades represents differences in fill selection
and time in market. The matched date subset is selected by realizability
of the counterfactual and can materially change the marketable result.

| Window and scenario | Resolved dates | Marketable trades | Marketable net | Passive trades | Passive net | Passive profit factor | Passive max drawdown |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| June–July, 100 ms | 37 of 43 | 11 | −$7.92 | 1 | +$0.54 | Undefined | 0.000% |
| August–September, 100 ms | 32 of 42 | 18 | +$5.10 | 3 | +$2.12 | 2.612 | 0.0053% |
| August–September, 500 ms | 33 of 42 | 17 | −$3.44 | 4 | +$3.98 | 4.031 | 0.0053% |
| August–September, double fees and slippage | 35 of 42 | 18 | −$2.45 | 1 | −$1.43 | 0.000 | 0.0057% |

On the same 32 validation dates resolved under every scenario, the
500 ms comparison was +$3.98 passive versus −$0.67 marketable. At double
costs it was −$1.43 versus −$3.56. The conditional 95% five-session block
interval for the mean paired net difference at 100 ms was −$0.86 to
+$0.29 per day. The intervals for the stress cases also included zero.
These are descriptive and sensitive to the sparse fills and excluded dates.

At 100 ms, 47 passive validation orders were submitted and 44 accepted
by the post-only rule. Five of those 44 had any identifiable fill
(11.4% of accepted orders, 10.6% of submissions). Four completed round
trips, one of which preceded a later ambiguous order on the same day.
The fifth had one identifiable share out of 11 before the queue outcome
became ambiguous. Across accepted orders, 28 of 440 requested shares
received identifiable fill credit. At 500 ms the corresponding count
was six orders with any identifiable fill out of 35 accepted. At double
costs it was two out of 31. These are observed-credit rates from the
replay, with recording stopped at the first unresolved event each day.

On the three 100 ms validation signals that produced completed trades
in both arms, passive entry prices were $90.16, $93.20 and $85.50.
They improved the side-adjusted entry price by 2.93–4.86 cents per share
after the marketable arm’s modeled entry slippage. That matched-price
subset omits missed fills and is too small to establish an execution edge.
Across all four completed 100 ms passive validation trades, mean signed
fill-to-mid markouts were −0.05 bp at one second, +4.65 bp at five seconds
and +2.31 bp at 30 seconds. The one-second median was −1.06 bp despite
including spread capture. Four observations are insufficient to estimate
adverse selection reliably.

![Matched daily P&L and passive fill markouts](../results/figures/passive-mbo-validation.png)

## Research decision

The passive mechanism earns a better price when both arms fill the same
signal, but in this sample very few orders earned identifiable fills.
Resolved-session performance did not beat the marketable arm at the
primary 100 ms setting and passive P&L turned negative under higher costs.
The favorable 500 ms result rests on four trades and does not survive as
a general comparison once unresolved days and sampling uncertainty are
considered. No passive variant was selected or tuned on these results.

The more promising next research direction is a **30–120 minute dislocation
strategy with a larger expected move per round trip**. Test whether a
CRWV move relative to a market or sector control persists or reverses
over that horizon, and compare with a flat benchmark at the same marketable
costs. This addresses both modest gross signal magnitudes and low passive
fill availability. The current results supply no evidence that the longer
horizon is already profitable. Reserve new sessions for confirmation.

## Reproduce and inspect

```bash
python scripts/run_passive_study.py --output results/backtests/passive-mbo-reproduction
python scripts/plot_passive_study.py --run results/backtests/passive-mbo-reproduction
pytest
```

The canonical `results/backtests/passive-mbo` archive includes dated
instrument headers, per-session reconstruction audits, complete order
attempt traces, actual simulated entry and exit prices, strict metrics,
matched results and the same-signal fill comparison. Use a new output
directory when changing inputs or settings. The walk-forward notebook
reads the archived results.
