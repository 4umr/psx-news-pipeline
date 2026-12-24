# Value swing calls (25 Dec 2026)
Question: which swing calls on PSX make money with little risk? 16 setups x 10 ways to sell (160 combinations), each run as a real
account: 8 slots, next open, 0.5% a side, dividends in, idle cash in T-bills, KSE-100 members (point-in-time proxy) trading Rs 5m+ a day.
The way to sell was chosen on 2012-2019 only and then read on 2020-2026. Scripts and output: `research/swing_finder/`.

**The call:** price at 10x the yearly dividend or less (paid two years running; power and chemicals only after a raise) + last quarter's
profit not below a year ago + price above its 200-day average. Sell after a close at +15%, at -15%, or after 120 sessions.

| | 2012-2019 | 2020-2026 |
|---|---|---|
| Calls that made money | 77% | 76% |
| Average call | +9.7% | +10.8% |
| Account a year (KSE-100 with dividends) | 14.8% (17.5%) | 33.5% (24.3%) |
| Worst fall (KSE-100) | -4% (-50%) | -11% (-40%) |

- 195 calls in all, average +10.4%, +9.4% without the best 10; never more than 3 losses in a row; target reached in a median 42 sessions.
- Random liquid KSE-100 stocks with the same target and stop: 59% made money, +3.7% a call, worst fall -64%.
- Held up with: one session late, 1% a side, 5 or 12 slots, random order, yield 8-12%, targets 10-25%, stops 10-20%.
- What did not work: buying strong results with tight stops (38% made money), sharp dips in an up-trend (worst fall -38%), 52-week highs
  (50%), the same rules without the dividend (worst fall -39%).
- Weak years: 2015 (40% made money), 2020 (56%), 2022 (56%). In 2012-2016 and 2024-25 the index did better than the account.

**Limits.** The dividend rule was itself found on this same history (Dec 2026), so 2020-2026 is not fully unseen. Failed companies are
missing from the price file. 75 of the 195 calls were banks. Only live calls from 28 Dec 2026 on are a clean test.

Live: `pipeline/swingcall.py`, evening swing scan, bot chat only; alerts through `callwatch.py`; record in `lab --record`.
Menu `swing --calls` = only these calls.
