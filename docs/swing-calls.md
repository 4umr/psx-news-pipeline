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

## Rs 2 lac as real money, 15 Dec 2023 to 15 Dec 2026 (25 Dec 2026, `research/swing_finder/real_money.py`)
Whole shares, 0.5% a side, 15% tax on dividends, gains and T-bill interest, 8 slots.
- Rs 200,000 -> **Rs 523,833** (37.9% a year), worst fall 11%. KSE-100 with dividends Rs 567,136 before tax, about 512,000 after
  15% tax on the gain, worst fall 22%. T-bills after tax Rs 286,117.
- By year: 2024 +94.5% (KSE-100 +107.3%), 2025 +27.9% (+45.9%), 2026 to 15 Dec +8.0% (-1.9%).
- 65 calls closed, 55 made money (85%, above the 76% of the full test), average +12.7%; 48 targets, 8 stops, 9 time exits.
  Stops averaged -16%; NPL lost 31% (gap below the stop). 4 calls open at the end.
- These three years were a boom. Every 3-year stretch since 2012 (144 starts): middle Rs 2.77 lac, worst 2.36, best 7.79, none lost
  money; starts 2012-2018 only 2.61 (T-bills 2.46, KSE-100 2.71). It beat the KSE-100 in about half of the stretches.
- 5 slots 5.42 lac / -14%, 4 slots 4.65 / -20%, 1% a side 4.86, one day late 5.46, idle cash at 0% 4.75.
