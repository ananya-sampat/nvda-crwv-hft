# CRWV intraday continuation

See the [follow-up execution audit](continuation_audit.md) for matched trades and fill-policy sensitivity.

**The order-flow continuation rule traded at meaningful frequency, but did
not demonstrate robust net profitability.** The frozen 60-minute CRWV rule
completed 73 August–September trades and lost $9.01 at 100 ms. A prespecified
NVDA direction filter improved the base case to +$37.83 on 56 trades. The
filtered rule still lost money in August and at 500 ms, and its own daily
net P&L interval included zero. No strategy advanced to confirmation.

## Rules and chronology

The signal uses the ten-minute log change in CRWV midpoint. A qualifying
move is at least 15 bp and 1.25 times the reference volatility. The
reference uses the previous 30 one-minute returns ending before the
ten-minute signal interval, scales to ten minutes and floors the
denominator at 10 bp. Minute buckets are right-closed and use available
observations. The study tests three fixed rules every five minutes.

- **Price momentum** follows the qualifying CRWV move.
- **Order-flow continuation** also requires a direction-aligned imbalance
  of at least 10% of classified aggressive five-minute share volume and
  a directional balance of at least three across five one-minute flow
  signs. At least 25% of the total reported shares must have an identified
  aggressor. This uses Nasdaq-reported prints, with unknown sides excluded
  from the directional denominator.
- **Liquidity-withdrawal continuation** additionally requires a 15% rise
  in recent versus prior one-minute volatility and either a 15% reduction
  in top-of-book displayed depth or a 15% spread increase versus the
  earlier reference window.

Cross the three rules with 10-, 30- and 60-minute maximum holds in the
84 April–July development sessions. The gross move budget used for
admission is one quarter of the observed ten-minute impulse in basis points,
a fixed heuristic. It must exceed the existing estimated round-trip cost
and the adaptive safety margin. It is not a fitted conditional expectation.
The NVDA diagnostic applies agreement with the same ten-minute NVDA
direction to the frozen local rule. It removes signals without changing
the core CRWV rule or trading a second leg.

The engine crosses the Nasdaq quote after order latency, caps fills at
25% of visible depth, and applies $0.005 per share and 1 bp of slippage
on each leg. Timing stress uses 500 ms instead of 100 ms. Cost stress
doubles both fees and slippage, with the displayed spread unchanged.
Stock borrow and short-sale eligibility are assumed. There is no
consolidated quote or actual routing simulation.

One position is allowed. Per-trade sizing uses the root mean square of
recent one-minute log returns and the existing $10 risk budget, with a
$10,000 exposure cap on $25,000 capital and a $125 realized daily loss
stop. Exits use the 65 bp stop, 125 bp target, maximum hold or session
liquidation. The signal calendar excludes decisions whose complete
holding interval would overrun the 90-second liquidation buffer. For
a normal 60-minute hold the last scheduled decision is 14:55 Eastern.
Loss thresholds trigger orders and can be exceeded by a later fill.

The development gate required at least 30 trades, all four months
positive, both stressed outcomes positive, no unresolved sessions and
daily maximum drawdown under 1%. No candidate passed. The active
non-price rule with the best worst month, then total net P&L, was
frozen as a diagnostic before reading August–September. Only that
rule's horizon, its matching price benchmark and the predeclared NVDA
overlay were evaluated in validation. No parameters were fitted or
changed with validation outcomes. October–November remained excluded.
Newly arriving sessions remain reserved for independent confirmation.

## Development results at 100 ms

| Rule | 10 min trades / net | 30 min trades / net | 60 min trades / net |
| --- | ---: | ---: | ---: |
| Price momentum | 355 / −$335.32 | 302 / −$144.59 | 250 / −$55.02 |
| Order flow | 172 / −$231.69 | 154 / −$121.29 | 131 / −$41.88 |
| Liquidity withdrawal | 37 / −$65.69 | 33 / −$65.33 | 27 / −$32.04 |

The 60-minute order-flow variant had the strongest worst month among
active continuation rules, although its full-period net was negative.
The added withdrawal and expansion gate reduced activity and did not
produce a profitable horizon. The joint five-day block max-statistic
check across the nine development variants yielded a one-sided adjusted
p-value of 0.992 for the selected rule.

## Frozen validation

| Rule | 100 ms trades | August net | September net | 100 ms total | Profit factor | Max drawdown | 500 ms net | Double-cost net |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Price momentum, 60 min | 122 | −$3.42 | −$11.92 | −$15.35 | 0.940 | 0.249% | −$70.65 | −$2.05 |
| Order flow, 60 min | 73 | −$29.37 | +$20.36 | −$9.01 | 0.947 | 0.187% | −$40.86 | +$9.85 |
| Order flow with NVDA agreement | 56 | −$3.78 | +$41.61 | +$37.83 | 1.299 | 0.130% | −$30.31 | +$38.59 |

All portfolios liquidated. Time in market was 26.1% for price,
15.1% for order flow and 11.6% with NVDA at 100 ms. For the core rule,
$24.32 gross was consumed by $19.63 of spread, $8.77 of slippage and
$4.93 of fees. The core rule's descriptive five-session block interval
for mean daily net was −$2.30 to +$1.34. Relative to price momentum it
improved net by $6.33, with a paired daily interval of −$1.38 to +$1.99.

The late entry gate removed 58 of 283 core signals before they reached
the simulator. The remaining 225 candidates resulted in 12 cost
rejections, 60 decision-time liquidity rejections, 39 arrival rejections,
41 decisions blocked by an open position and 73 completed trades. No
candidate reached the simulator's risk cutoff. This resolves the prior
late-signal problem without relaxing the cost or liquidity assumptions.

The NVDA overlay improved net by $46.84 against the core rule over the
42 sessions at 100 ms. Its descriptive paired daily interval was +$0.06
to +$2.07, but both month-specific intervals crossed zero. The overlay's
own mean daily net interval was −$1.10 to +$2.03. At 500 ms its paired
improvement fell to $10.54, with an interval of −$1.76 to +$1.76 per day.
The pattern is consistent with NVDA agreement filtering weaker signals
at the base latency. It does not establish a durable after-cost edge.

The double-cost gate admits a different set of trades. With the base-case
entries and exits held fixed and only fees and booked slippage doubled,
the core rule fell to **−$22.71**, the NVDA overlay fell to **+$26.04** and
the price baseline fell to **−$38.54**. This isolates arithmetic cost
sensitivity from changes in the set of trades and the simulated path.

## When signals moved in the intended direction

The fixed-horizon midpoint diagnostic takes the first eligible
nonoverlapping windows within each rule, horizon and session, then
averages paths within each day. It remains separate from actual fills,
stops and trading costs. The table uses the chosen local 60-minute rule.
Expansion is a ratio of recent to prior volatility of at least 1.15.
Contraction is below one.

| Window | Expansion signed move | Contraction signed move |
| --- | ---: | ---: |
| April–July | −2.1 bp | +4.3 bp |
| August–September | +12.7 bp | −13.3 bp |

All four descriptive volatility intervals crossed zero. At 60 minutes
the August signed move was −13.6 bp and September was +2.8 bp.
Validation signals before 11:30 Eastern averaged +13.8 bp, those from
11:30 to 14:00 averaged −3.1 bp, and those from 14:00 through the final
eligible decision averaged −32.9 bp. The late subset had 21 paths.
These are subgroup diagnostics in already-explored data. No
time-of-day or regime rule was selected from their outcomes.

![Frozen validation P&L, stress results, and volatility diagnostics](../results/figures/continuation-validation.png)

The result supplies a concrete NVDA confirmation signal to investigate
under independent timing and data, but its weaker latency results,
negative August, and uncertain overall net do not meet the profitability
criterion. The prior studies and their outcomes remain archived.

## Reproduce

```bash
python scripts/run_continuation.py --output results/backtests/continuation-reproduction
python scripts/report_continuation.py --run results/backtests/continuation-reproduction
pytest
```

The archive records the frozen rules, input fingerprints, exact settings,
fills, daily P&L and dispositions, nonoverlapping midpoint diagnostics,
paired net differences and unchanged-fill cost sensitivities.
