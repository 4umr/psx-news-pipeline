# Sell to lock in a gain, buy back cheaper? (27 Dec 2026)

Umer: "announce when to sell to lock in gains and buy again cheaply, and which one to sell when". Scripts and outputs: `research/lock_gains/`.
KSE-100 members 2012-2026, signal at the close, sold at the next open, limit order below the sale, bought back at the market if it never
fills. 0.25% a side, dividends counted, 15% tax. Yardstick: simply holding the same share.

| Situation (buy back 8% lower, else after 40 sessions) | Bought lower | Better off | Average |
|---|---|---|---|
| Any day | 54% | 59% | -0.9% |
| Back at last year's high | 50% | 55% | -1.7% (t -3.5) |
| New 1-year high | 51% | 55% | -2.1% |
| RSI over 70 | 53% | 57% | -1.7% |
| Up 20%+ in 20 sessions | 63% | 65% | -0.5% |
| Up 30%+ in 20 sessions | 68% | 70% | +0.4% (t 0.8) |
| KSE-100 up 10%+ in 20 sessions | 49% | 53% | -2.6% |

It works more often than not and still loses: the times the share runs away cost more than the many small wins.

**The exception (live in `mywatch.py`):** last quarter's profit known and below a year ago, share up 10%+ in 20 sessions, still under its 200-day
average; buy back 8% lower, or when it closes 8% above the sale, or after 40 sessions. n 505, better off 62%, +1.3% on the part sold
(t 2.1; 2012-19 +1.7%, 2020-26 +0.7%; positive in 8 of 15 years), about -7.8% when wrong. It is the best of about 40 versions tried, so expect less live. Alert says HALF.
The same with a hot share above its 200-day: +0.2% (t 0.6), not used. The buy-back at the wrong price is assumed at that close.

**Which to sell first** (next 60 sessions, beat the middle KSE-100 member; 2012-19 / 2020-26):

| Group | Made money | Beat the middle |
|---|---|---|
| Profit down, under 200-day | 44% | 42% (40 / 43) |
| Profit down, above 200-day | 56% | 51% (51 / 51) |
| Profit up, under 200-day | 48% | 51% (53 / 50) |
| Profit up, above 200-day | 57% | 53% (55 / 51) |
| 10%+ dividend rule, profit or trend weak | 68% | 61% (54 / 64) |
| 10%+ dividend rule, both good | 78% | 70% (56 / 73) |

Limits: only shares still listed today; overlapping weeks; the dividend rule was found on this same history.
