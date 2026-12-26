# The trading system for real money: what is proven, what is not, and how to start (10 Dec 2026)

Umer: "make this system dependable, a proper trading system with which I'll start making real money."
This page checks every part of the system against data it was NOT designed on, then sets the rules for starting.
Scripts and outputs: `research/validation/` (results_rules.py, expectations.py) and `research/money_study/`.
Model plan for study, not personal investment advice (SECP licenses investment advisers).

## 1. What the checks found (plain version)

1. **The biggest, most reliable effect is simply owning PSX shares with a safety switch.** The KSE-100 (dividends in)
   returned 18.8% a year since 2010 against 10.8% for T-bills. A 10-month trend filter cut the worst fall
   from -48% to about -34% (all average lengths from 100 to 250 days halve it; 2008: index -57%, filter +12%).
2. **Stock picking adds a few points, not a lot, and it is regime-dependent.**
   - Momentum 8 + filter: 33.9% a year, but 2010-17 44.2%, **2018-22 only 10.6% (T-bills made 9.6%)**, 2023-26 47.3%.
     Two booms carry it. Survivorship (delisted losers missing from our price file) flatters it further.
   - Core defensive (growth + low volatility + dividends) + results slots + filter: 28.0% a year, worst fall -26%,
     worst year -12%, worst three years -4.9% a year, and **both halves close (31.2% / 25.2%)**. This is the
     steadiest combination we have tested.
3. **The results rules were re-tested on years they never saw (2011-2017). Only part held** (60 sessions, after
   costs, vs similar stocks, `research/validation/results_rules.out`):

   | Rule | 2011-17 (unseen) | 2018-22 | 2023-26 | All | Verdict |
   |---|---|---|---|---|---|
   | Results momentum (EPS +50%, up 3%) | -4.3% (n 41) / +0.5% (n 89, Rs 2m floor) | +3.0% | +6.9% | +3.8% (t 1.6) / +4.1% (t 2.7) | Weak, mostly 2023-26 |
   | Results reaction (up 5%) | +4.2% (n 38) | +6.1% | +3.2% | +4.3% (t 2.1) | Weak, positive in every period |
   | Earnings acceleration | -0.5% | +1.9% | +2.7% | +2.1% (t 1.9) | No proof |
   | **Conviction A** (Rs 2m floor) | **+19.5%** (n 8, 5 of 5 years up) | +10.0% | +18.4% | **+16.0%** (n 66, t 3.2 daily, 3.8 monthly) | Best, but a few big winners |

   Without the five best trades the edge falls to about +1% (Rs 10m floor) or +7% (Rs 2m floor), and the median
   trade is near zero or slightly negative. Check of the method: on 2018-26 the re-run reproduces
   the stored backtest (results momentum 199 cases +5.5% vs 197 / +5.9% stored; reaction 361 / +4.4% vs 353 / +4.8%;
   acceleration 194 / +2.4% vs 188 / +2.9%), so the weak 2011-17 numbers come from the data, not a different
   method. These are group edges: a handful of large winners pay for many flat
   trades. None of the plain results rules clears the bar for 100 tested ideas (t of 3.5). Conviction A reaches it
   on monthly t only. The public Saturday lesson that said "+6.2%, 9 of 9 years" was corrected: it is true for
   2018-26 only.
4. **Timing from "smart money", leverage, delivery and index P/E: no edge** (Karachi Stocks and flow studies).
   The KSE-100 recomposition preview was built and **not switched on**: the published rules did not reproduce the
   real 1 Oct 2026 list (six stocks wrong), and a preview naming the wrong stocks is worse than none. We now save
   PSX's index table daily to fit the real rule after the next notice (mid-March 2027).
5. **Live calls cannot prove an edge quickly.** About 4-8 Conviction A trades a year: 12 closed trades take about two
   years. The backtest is the evidence; the live record is a safeguard.

## 2. What to expect (Momentum 8 + filter curve, 5,000 bootstrap paths, 3 years)

| Assumption | Median 3-year result | Worst 10% | Lose money | Fall of 30%+ on the way |
|---|---|---|---|---|
| History as it was (33.9% a year) | 2.4x | 1.4x | 2% | 32% |
| Planning figure (25%) | 1.9x | 1.1x | 7% | 40% |
| Forward guess (17%: after the boom and survivorship) | 1.6x | 0.9x | 14% | 48% |
| No edge left (10%, T-bill rate) | 1.3x | 0.8x | 27% | 58% |

In real history: 3 losing years out of 17 (worst -12%), 11% of rolling 12-month windows negative, 9% of all days more
than 20% below the last peak, and the longest time below a previous peak 1.9 years. Plan for a drop of 30% at
least once in three years. The study's own forward guess is about 17% a year after tax, roughly 6-8% above inflation.

## 3. The system (decision)

| Layer | What | Evidence | Size |
|---|---|---|---|
| 0 | Emergency fund 6 months, active filer, no borrowed money | Rules, not tests | Before anything |
| 1 Base | **Core defensive 20 stocks** (Rs 500k+), else an index ETF; rebuilt every quarter | 26.2% alone, halves 31.0 / 21.9 | 60-70% of the investable amount |
| 2 Engine | **Conviction A slots** (results + 5% reaction + chart confirms + run-up <= 15%), 60 sessions, no stop (stops tested: no help) | n 66, +16%, see above | 10% of the base per slot, at most 5 open |
| 3 Switch | **10-month filter at month end** (KSE-100 vs average of 10 month-ends): below = base to T-bills / money market | Halves the worst fall in every test | Whole base |
| 4 Satellite | Momentum 8 (high risk, 8 stocks) | 33.9% but 10.6% in 2018-22 | At most 10% of the investable amount, only after Gate B |

The loss from one bad slot is capped by its size: a 10% slot that falls 30% costs 3% of the portfolio.

## 4. Starting plan with gates (so a wrong guess costs little)

| Step | When | Money in | Rule to pass |
|---|---|---|---|
| Start | now | Layer 1 only, up to **30%** of what you intend to invest, in 3 monthly tranches; filter ON | Month-end filter is "invested" (Nov: 176,739 vs 170,025) |
| Paper test | running | modelpf (Core growth / defensive), money system (Rs 1m paper), Conviction A paper log | Nothing to pass; it collects evidence |
| Gate A | 3 months and 20 real fills logged | Base to 60%, Conviction A slots at half size | Fills within 0.5% of the card price, no rule broken, no trade outside the plan |
| Gate B | 12 months | Full plan; satellite allowed | Paper system at least matches the index after costs, drawdown no worse than -30%, at least 6 closed results slots with average excess above 0 |
| Any time | | | If the base falls 25% from its peak with the filter still "invested": stop adding, review, do not sell on panic. If a data or pipeline fault lasts more than 2 trading days (watchdog message): do not act on its signals |

Rules that never change: write every trade down (date, price, reason); no tips; no averaging down; no all-in; add
money every month (the largest lever of all); stay with the filter every time or do not use it.

## 5. Costs and tax (approximate)

Round-trip costs 0.5-1.3% by size; 15% capital gains tax for a filer (non-filers pay more); ETFs and the index fund
are taxed once at the end. After tax the study's system returned about 26% against 23% for an index fund over
2010-26; the forward guess is about 17% after tax.

## 6. What is still weak, and what we will build next

- Survivorship: prices only for stocks listed today. A delisting list exists (103 liquidation or default
  delistings since 2010) but its names are not tickers; `archive-psx` has kept every symbol since 4 Dec 2026.
- Execution is unmeasured: add one-tap "took it / skipped" buttons and a fill log in the bot, so Gate A can be judged.
- Order flow (KSE-30) and the index table are being archived daily; test order flow after about 6 months (May 2027)
  and fit the index rule after the March 2027 notice.
- Re-test the whole rule set every quarter on new data; any rule whose recent years turn negative loses its slot.
- Swing cards quote the 2018-26 backtest (results momentum +5.9%); over 2011-26 it is about +4%. The weekly
  re-test only looks at 2018 onwards, so it will not show the weaker early years by itself.
