# Playbook: how to use the system to make money (12 Dec 2026)

Everything below is from tests on PSX history 2011-2026 (scripts in `research/system/`, `research/edge/`), after
costs. Every number is an average from the past, not a promise. The stocks in the tests are those still listed
today, which flatters the results a little.

## 1. The core (most of the money): Core 20

| | Per year | Worst fall | Worst 12 months | Losing years |
|---|---|---|---|---|
| **Core 20 + trend filter** | **26.0%** | **-26%** | -17% | 2 of 11 |
| Core 20 without the filter | 17.6% | -63% | -43% | 4 of 11 |
| KSE-100 (dividends in) | 14.2% | -56% | -40% | 5 of 11 |
| T-bills | 11.8% | 0% | +6% | 0 of 11 |

2016-2026, on years the model never saw (walk-forward). Halves: 2016-20 16.5%, 2021-26 34.0% a year. At double
costs (0.8% a side) 22.4%. The KSE-100 figure already includes dividends (it is a total return index).

Rules (`pipeline/core20.py`, bot chat on the last trading day of every month):
1. The prediction model's 20 highest-scored stocks among the 150 most traded, at most 3 from one sector.
2. Equal amounts. Rebuild once a month at the next open after the month-end message.
3. Trend filter: if the KSE-100's month-end close is below the average of its last 10 month-end closes, sell
   everything and hold T-bills (or a money-market fund) until a month-end close is back above it.

What the filter does: it held T-bills for 6 months of 2017, 7 of 2018, 10 of 2019 and all of 2022 (KSE-100 -15%,
-8%, -17%, -9% in those years), which is where the worst losses came from; it was fully invested in 2024-25. It costs in quick V-shaped recoveries (2020: -4.8% vs KSE +7.4%).

## 2. The opportunity slots (short and medium term): results calls

Best tested setup (`research/system/asym_setups.py`, 147 cases): a strong result (EPS up 50%+ on a year earlier
or back to profit), the stock up 5%+ on its reaction day, not up more than 15% in the 10 sessions before, the
stock above its own 200-day average AND the KSE-100 above its 200-day average.

| Hold 60 sessions, buy the next open | Result |
|---|---|
| Average | +21.3% |
| Median | +10.4% |
| Made money | 67% |
| Lost 10% or more | 16% |
| Average win / average loss | 3.4x |
| vs similar stocks | +10.1% (t 3.0), both halves (+11.0 / +10.0) |

The same results calls with the KSE-100 below its 200-day: +1.0% vs similar stocks, 34% lost 10%+. Hence the
market gate on Conviction calls (`A-market` = logged, not sent).

Exits tested on this setup (`asym_stops.py`):

| Exit | Average | Worst trade | Worst tenth |
|---|---|---|---|
| Hold 60 sessions | +19.9% | -38% | -16% |
| **Exit when the KSE-100 closes under its 200-day** | **+19.8%** | **-25%** | **-13%** |
| Stop at -10% | +13.5% | -18% | -14% |
| Trailing stop 15% | +15.8% | -24% | -18% |

Fixed and trailing stops cut the winners (whipsaw); the market-trend exit keeps the average and trims the
worst losses. This is the "small downside, good upside" rule. 20-session holds did not work (+0.9% vs similar):
the edge needs about 3 months.

Sizing: about 10% of the money per slot, never one big bet: the average comes from the bigger winners.

## 3. What to avoid (the warnings, best live record)

- Weak or loss results: -2.0% vs similar stocks over 60 sessions (t -3.8, 12 of 16 years negative).
- Sell-zone alerts (live: -14.8% at 5 sessions, 78% right), lower-circuit closes (-5.4%, 72% right).
- The model's Avoid 20 (bottom tenth): beat the market only 36-38% of the time.
- A stock falling on its own (25%+ below its high while the market is fine): -7.1% a year vs others.

## 4. What does NOT work (do not trade it)

- Buying a market-wide sell-off just because it fell (`market_selloff.py`): 12 months later about the same as any
  day (+18-21% vs +20%); in 2008 the first 10-25% fall was followed by another -58% to -65%.
- Chart patterns alone, breakouts, signal-channel levels (target 41% / stop 53%), following foreigners, fixed stops.
- Buying dips in quality stocks (-10.3% a year vs others).

## 5. Putting it together

- 70-80% in Core 20 (the filter decides invested or T-bills).
- 20-30% for results slots: Conviction A calls (market gate on), held about 3 months, market-trend exit.
- Emergency money outside the market; add money every month; tax: register as a filer (CGT).
- Start small (docs/trading-system.md gates): the live paper record has to confirm the tests before full size.
