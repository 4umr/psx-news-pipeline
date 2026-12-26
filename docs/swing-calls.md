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
| Account a year (KSE-100, dividends in) | 14.8% (17.4%) | 33.5% (22.8%) |
| Worst fall (KSE-100) | -4% (-46%) | -11% (-37%) |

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
- Rs 200,000 -> **Rs 523,833** (37.9% a year), worst fall 11%. KSE-100 (dividends in) Rs 514,633 before tax, about 467,000 after
  15% tax on the gain, worst fall 23%. T-bills after tax Rs 286,117.
- By year: 2024 +94.5% (KSE-100 +84.3%), 2025 +27.9% (+51.2%), 2026 to 15 Dec +8.0% (-2.2%).
- 65 calls closed, 55 made money (85%, above the 76% of the full test), average +12.7%; 48 targets, 8 stops, 9 time exits.
  Stops averaged -16%; NPL lost 31% (gap below the stop). 4 calls open at the end.
- These three years were a boom. Every 3-year stretch since 2012 (144 starts): middle Rs 2.77 lac, worst 2.36, best 7.79, none lost
  money; starts 2012-2018 only 2.61 (T-bills 2.46, KSE-100 2.53). It beat the KSE-100 in 60% of the stretches.
- 5 slots 5.42 lac / -14%, 4 slots 4.65 / -20%, 1% a side 4.86, one day late 5.46, idle cash at 0% 4.75.

## The public version (26 Dec 2026, `research/public_calls/`)
Umer: "design a system for calls, stress test it on short windows in the past 5 to 10 years, then start giving me those cards".
Every call judged on its own, the way a community follows it. Data to 15 Dec 2026; 0.5% a side; dividends in.

**Rule as called:** the three checks above; buy at the next open but not above the close + 2%; target and exit fixed in rupees from the
call-day close (+15% / -15% on a close); 120 sessions; at most 8 open and 3 in one sector.

| | Calls | Made money | Average | Average loser | KSE-100 (dividends in), same days |
|---|---|---|---|---|---|
| Last 10 years | 152 | 75% | +10.1% | -12% | +6.8% |
| Last 5 years | 120 | 74% | +10.5% | -12% | +8.1% |
| Dec 2016 - Dec 2021 | 32 | 78% | +8.5% | -13% | +1.7% |

- **Short holds do not work** (`short.py`, 16 setups x 10 exits): this call is up only 49% of the time after 5 or 10 sessions and 52% after 20;
  65% after 60. Averaged over all setups, 5 to 20 sessions lost against the KSE-100 in the weaker half. No day-trade or one-week call is offered.
- **Late followers** (`stress.py`, `design.py`): one to four sessions late about the same (76%); paying 2% more than the open 71%, 5% more 61% -> buying limit.
- **Placebo:** random KSE-100 stocks above their 200-day average called on the same days: 62%, +5.4% (best of 30 tries 67%, +6.6%).
- **Bad times:** 2022 calls 50% / +2.6%, 2020 56% / +0.4%, 2015 40% / -1.1%. Up to 4 losers in a row; worst call -23%. Very few calls in 2017-2019.
- **Against the KSE-100** the extra per call is about +3.3% (t 1.8 when measured with the member basket): not proven. The proven part is the smaller risk: account of 8 slots, 10 years,
  25.5% a year, worst fall -11% (KSE-100, dividends in, 13.9%, -49%); any 12 months: lost money 2% of the time (KSE-100 40%).
- **Quiet months:** 1.3 calls a month; 45% of months none (27% since 2022).
- Selling half at +25-30% earned more in 2021-26 but not in 2016-21; exit at -10% cut winners to 61%: not used.
- **Sell calls on their own do not work** (`sell.py`, `avoid.py`): profit down 30%+ and price below the 200-day average lagged the average
  KSE-100 stock by 2.2% over 60 sessions (t -3.4, both halves), but half of them still rose -> a stay-away list, never "sell short".
- Limits as above (dividend rule found on this history, failed companies missing). Live calls from 28 Dec 2026 are the real test.

Cards (`pipeline/callcards.py`, bot chat, he shares them): BUY per call, SELL per call, Friday scoreboard with every call, Friday stay-away list.

## One target for every stock, or its own? (26 Dec 2026, `research/public_calls/own_targets.py`)
Same 241 calls since 2012, only the exit changed (tested, not live):
- Same +15% / -15% / 120 sessions (live): 76% won, +10.9% a call, +2.0% over the KSE-100, worst tenth -15%.
- Target and exit scaled to the stock's own 60-session swing (7.5% to 30%): 77%, +12.6%, +2.8%, worst tenth -12%. 2012-19 +9.2% against +9.4%: the gain is all after 2020.
- Last year's high as the target: 78%, +9.2%. Price at an 8% yield: 73%, +18.6%, but half the calls run the full 120 sessions.
- 120 sessions is the limit, not the plan: half of the calls end within 56 sessions, the middle half between 26 and 97.

## Targets at the old high, and swings between events (26 Dec 2026, `research/public_calls/event_swings.py`)
- A +15% target at or above the highest close since 2010 is not harder to reach: 68% hit (79 calls), 64% when about at it (25), 60% when the old high is further away (137).
- Lower targets: +10% hit by 72% (middle 29 sessions, +7.4% a call), +15% by 63% (42 sessions, +10.9%).
- Ex-date to ex-date: +11.8% in 97 sessions, only +0.8% over the KSE-100 (nothing since 2019). Last 20 sessions before an ex-date: 49% won.
- Result to result, any member: -0.5% against the KSE-100. After a 3%+ rise on the result: 60% won, +8.9% in 66 sessions, +2.9% over it (both halves, t 2.5). Buying 10 sessions before a result: 43% won, -0.7%.

## Full method study (26 Dec 2026, `research/full_method/`) - new exits live
Company checks (profit not falling, 5-year ROE 15%+, no loss year, P/E under 8), the teacher's checks (10x dividend, pays every year, 8-35% below last
year's peak, recent ex-date, dividend raised) and eight chart checks, on every KSE-100 member. 3,556 versions chosen on 2012-19, read on 2020-26.
- More checks passed = better, in both halves; company and dividend checks carry it, the chart adds little.
- As called (daily, limit +2%, 8 open, 3 a sector), last 10 years: old rule +15/-15 75% won, +10.1%. Full method as a gate 82%, +8.2%, and LESS money a
  year (19.2% against 22.1%): not used as a gate. **Old picks with the target just under the nearest old high (5.5-14.5%) and the exit 20% down: 84%, +9.1%,
  21.8% a year, worst fall -10%** (2012-19 81% against 76%; 2020-26 84% against 74%). Live since 26 Dec 2026.
- Grade A = the call also passes the full checklist: 106 calls, 88%, +10.6%. A label on the card, not a gate.
- Random members above their 200-day average with the same exits: 65%, +2.1%. A nearer target alone raises the win rate, so judge it against this.
- Weak years: 2022 63%, 2026 67%. An exit costs about 1.7 wins. The 2020-26 half was looked at more than once; judge it on live calls.
- Trap found on the way: `roe5` in the model2 panel is in percent (15, not .15).
