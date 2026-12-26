# Two-engine portfolio: how it works, why this one, how to make money with it

Built 15 Dec 2026 (`pipeline/engines.py`, `pipeline/positions.py`). The research behind it is in
`docs/dividend-swing.md` parts 3-4 and `research/dividend_swing/study11.py`, `study12.py` and `study13.py`.
The numbers below come from `research/dividend_swing/study13.out` and `study12.out`.

## The rules (no judgment calls)

Half the money goes in each engine. Decisions happen only on the **last trading day of each month, after the close**.
Trades happen at the **next session's open**. On every other day there is nothing to do except read the card.

| | Income engine | Growth engine |
|---|---|---|
| What it holds | KSE-100 dividend payers bought when they are cheap against their dividend | The 10 KSE-100 stocks our prediction model ranks highest |
| Buy | Paid a cash dividend in each of the last 2 years; trailing 12-month yield **10% or more** on today's price (power plants and chemicals only when the dividend was raised); price **above its 200-day average** | Model rank 1-10 among KSE-100 members (8 inputs: latest result surprise and reaction, strong-result flag, 12-1 month momentum, 1-month reversal, 60-day volatility, distance from the 52-week high, the stock's own record in the coming month) |
| Sell | At a month-end close when the yield is **8% or less** (the price reached 12.5x the dividend: the "anchor" on the card), or the dividend stops, or it leaves the KSE-100 | At a month end when it is **no longer in the top 20** |
| Size | By dividend yield (a higher yield gets a bigger share), at most 20% of the engine per stock; whatever is not in shares sits in **T-bills** (or a money-market fund) | Equal; 10% of the engine each (5% when more than 10 are kept) |
| Typical hold | 4 months (1 in 4 calls held over 13 months) | 2 months (1 in 4 over 3 months) |

**Safety rules (26 Dec 2026, first used at the 31 Dec 2026 decision).** Tested together in
`research/why_calls_fail/three_rules.py`, Feb 2015 - Nov 2026:
1. At most **10% of the whole money in one stock**, both engines together. What is cut waits in T-bills.
2. New buys only in stocks trading **Rs 5m+ a day** (median of 45 days).
3. New income buys only when the **last quarter's profit is not below a year ago** (result at most 150 days old).

Rules 2 and 3 are checks at the purchase; a stock already held is not sold because of them.

| | A year | Worst fall | Extra a year (t) |
|---|---|---|---|
| Plan before | 25.2% | -28.6% | |
| + 10% limit | 24.9% | -28.6% | -0.3 (-1.3) |
| + Rs 5m a day | 25.7% | -27.9% | +0.6 (+0.9) |
| + profit check | 26.9% | -27.0% | +1.3 (+1.2) |
| **All three (live)** | **26.3%** | **-26.4%** | **+0.8 (+0.6)** |

The gain is not certain; the rules are there for safety.

A stock can be in both engines (APL on 15 Dec 2026). The card then shows one line with its total share, for
example "BUY APL, 10% of the money" (never more than 10%).

## Why this design and not the others (the justification)

Every model we have was run on **one yardstick**:
- the same stocks (a point-in-time KSE-100: each month the top 100 by market value among stocks trading Rs 1m+ a day)
- the same years (Feb 2015 to Nov 2026, the years the prediction model never saw)
- the same costs (0.25% a side)
- buys at the next open, compared with the index's own open (study11-13)

Portfolios, 2015-2026, inside the KSE-100:

| Portfolio | A year | Worst fall | Extra over the KSE-100 a year (90% range) | Chance the extra is above zero |
|---|---|---|---|---|
| **Two engines (the live design)** | **25.5%** | **-27.4%** | **+7.3% (+3.6 to +11.3)** | **100%** |
| Income engine alone | 24.0% | -25.0% | +5.4% (-2.3 to +11.9) | 87% |
| Growth engine alone | 26.0% | -43.1% | +9.2% (+3.9 to +16.2) | 100% |
| All-in-one model, top 10 | 25.8% | -48.2% | +9.2% (+3.8 to +16.5) | 100% |
| Sector momentum, top 10 | 24.0% | -49.1% | +9.6% (+4.2 to +16.5) | 100% |
| Dividend model, no 200-day check | 23.7% | -33.5% | +5.8% (+0.3 to +10.1) | 96% |
| Earnings growth, top 10 | 21.2% | -38.9% | +4.9% (-2.0 to +12.2) | 89% |
| Income + all-in-one + sector (three engines) | 25.4% | -33.4% | +8.1% (+5.1 to +11.8) | 100% |
| Income engine + the KSE-100 trend rule | 18.3% | -26.1% | +0.3% (-9.5 to +10.0) | 56% |
| **KSE-100** (our basket of its members; the index itself made 14.4%, -49%) | 16.3% | -46.3% | | |
| **T-bills** | 11.4% | 0% | | |

How to read it:
1. **Return alone does not pick the winner.** Growth, all-in-one and sector momentum earn a bit more, but each fell
   43-49% at its worst, as deep as the index. Few people hold through a fall like that, so in practice a -48% system
   is sold at the bottom.
2. **The two engines barely move together.** The income engine's extra return and the growth engine's had a
   correlation of 0.05. One usually works when the other does not:
   - 2015, 2019, 2021: income carried
   - 2016, 2020: growth carried

   Together they keep most of the return of the best single engine (25.5% vs 26.0%). They cut the worst fall from
   -43% to -27%, and the year-to-year spread from 26.9% to 20.5%.
3. **It is the most reliable extra return with a shallow fall.** Its extra over the index was above zero in every
   bootstrap sample (90% range +3.6 to +11.3 points a year). The income engine alone did that only 87% of the time.
   Of everything with a worst fall under 30%, nothing had a surer edge.
4. **The 200-day check is what makes the income engine safe.** Without it, high-yield stocks that kept falling cut
   the worst fall from -25% to -33.5% for the same return.
5. **The KSE-100 trend rule is NOT used here.** Inside the KSE-100 it cost about 6 points a year (24.0% to 18.3%),
   because the income engine already steps aside one stock at a time.
6. **The growth engine uses the live prediction model**, not the 15-input all-in-one model. The result is the same
   (26.0% vs 25.8%), and it needs no company statements, so there are fewer things that can break.

What Rs 10 lac would have become, Feb 2015 to Nov 2026, before tax:

| | Value |
|---|---|
| Two engines | **Rs 1.48 crore** |
| KSE-100 | Rs 59 lac |
| T-bills | Rs 36 lac |

Calendar years (two engines | KSE-100):

| Year | Two engines | KSE-100 | | Year | Two engines | KSE-100 |
|---|---|---|---|---|---|---|
| 2015 | +7.8% | -2.9% | | 2021 | +4.1% | +6.6% |
| 2016 | +49.5% | +49.5% | | 2022 | -2.6% | -9.6% |
| 2017 | -1.2% | -13.0% | | 2023 | +79.0% | +54.9% |
| 2018 | +13.2% | -8.1% | | 2024 | +96.3% | +107.3% |
| 2019 | +7.9% | +6.5% | | 2025 | +80.5% | +45.9% |
| 2020 | +14.1% | +4.3% | | 2026 (to Nov) | +3.5% | +2.1% |

Worst fall: -27.4% (Jan-Mar 2020, COVID), back at the old high by Nov 2020. The KSE-100 fell -46.3% (May 2017 to Aug
2019) and needed until Nov 2023 to recover.

## What following it is like (so nothing surprises you)

- **Income calls (2012-2026, 140 closed):**
  - 71% made money and the median gain was +12.4%
  - the average was +55.7%, because a few were held for years
  - the worst was -40%; only 3% lost more than 20%
- **Growth calls (2015-2026, 662 closed):**
  - **only 54% made money** and the median was +1.1%
  - the average was +7.8%, carried by big winners (best +711%)
  - this engine works only if you take **every** call: skipping the dull ones throws away the winners
- **What you see on the card:**
  - most days, no trades
  - about 5 changes a month, almost all in the growth engine
  - income stocks often look unloved when bought, which is why the yield is high
- **Bad stretches are normal:**
  - flat or negative years: 2015 (growth), 2017, 2021 and 2022
  - a straight-up rally led by banks and big caps can leave it behind (2024: +96% vs +107%)

## How to make money with it (the routine)

1. **Split the money.** Example with Rs 40 lac: each card says what share of the WHOLE portfolio each stock gets.
   The first card (15 Dec 2026) put APL at 15% (Rs 6 lac), nine growth stocks at 5% each (Rs 2 lac each) and 40%
   (Rs 16 lac) in T-bills or a money-market fund (an Islamic one if you need Shariah compliance).
2. **Start on the first card. Do not wait for a dip.** The tested entry is the next open. Waiting for a pullback
   missed the best stocks in every test we ran.
3. **Buy at the open** (the first minutes of 09:32-09:45), as tested. Tap **Bought** under the card or send
   `/bought FFC 100 @ 560`, so the bot can remind you to sell.
4. **Each evening, read the card.** It repeats every open call with:
   - the date it was made and the entry price
   - the gain since entry (dividends counted) and the KSE-100 over the same days
   - what would sell it and on which date that is checked

   If it calls a stock it called before, it says how the last call ended. Most days there is nothing to do.
5. **At each month end**, the decision card arrives that evening (about 17:40). The next morning:
   - at 09:05, "Today's plan" lists the buys and sells, with "(you hold it)" on any stock you saved
   - sell first, then buy, at the open
   - if you still hold a stock the model sold, the bot reminds you at 11:00 and every morning until you send
     `/sold SYM @ price`
6. **Keep the halves near 50/50.** Reinvest dividends at the next month end, which the paper record does too. Put
   new money in at a month end in the card's proportions.
7. **Do not override the rules:**
   - no stop-losses (tested: they cut returns)
   - no early profit-taking (income sells at the anchor, growth when it leaves the top 20)
   - never buy from the Avoid list
   - the edge is in following every rule every month
8. **Be a tax filer and watch the costs:**
   - the test charged 0.25% a side; brokerage plus CDC, SECP and PSX fees and the tax on commission are in that range
   - capital gains and dividend tax are lower for filers
   - check your broker's current rates
9. **Expect less than the back-test.** The test only uses stocks listed today (companies that failed are missing),
   and 2023-25 was an exceptional re-rating. A sensible plan is about **17-22% a year after tax**, with a fall of
   25-30% at some point and about 1 year in 3 behind the index. On Rs 40 lac that is about Rs 88 lac to Rs 1.08
   crore in 5 years, not guaranteed.

## When to stop or review (decided now, not in a panic)

- **Fall from the peak beyond -35%** (the tested worst was -27%): stop adding money and review the rules and data.
  It is outside anything tested.
- **Every December:** compare the paper record (`lab --record`, the card's first tile) with the KSE-100 and T-bills.
  One weak year is normal (2021, 2024). Two years in a row more than 10 points behind the index means the edge may be
  gone. Review then, using the per-engine records.
- **A rule stops working:** for example, PSX changes how dividends or the index work. Pause until the code is
  checked.

## How the system follows it

- **Evening, after the close** (`swing.yml`, `engines.run`):
  - processes each new session: trades the pending decision at the open on paper (0.25% a side), adds T-bill interest
    on cash, values both halves at the close
  - on a month-end session, decides and stores the calls
  - sends one card and one detailed message to the bot chat, with **Bought / Sold** buttons
  - the open calls go into the encrypted calls file (branch `calls`)
- **News loop:**
  - `callwatch.plan` at 09:05 lists the engine buys and sells at the open and your positions to sell
  - `positions.reminders` sends a sell reminder as soon as a SELL call appears for a stock you hold, and "you still
    hold it" from 11:00 on the day the model sold, and on later mornings
- **Commands:** `/bought SYM [qty] [@ price]`, `/sold SYM [@ price]`, `/positions`. Positions are private: sealed in
  the public state (state.PRIVATE `my_pos`, `my_pos_closed`, `pos_alerts`).
- **Record:**
  - every call is stored with entry and exit opens, the KSE-100 from the same opens, and the return with dividends
  - `record.py` shows the paper record and closed calls by engine
- **Menu `swing --engines`:** this card and the calls file again, without re-running the rest of the scan.

## Limits (said plainly)

- The test's KSE-100 is a proxy: the top 100 by market value. The live engine uses PSX's real member list.
- Dividends are read from PSX's reference price and matched to announced dividends. A dividend paid together with a
  bonus issue is counted as a bonus (the same as the test).
- The live prediction model ranks its inputs among KSE-100 members, as the test did. Its weights are the fixed live
  ones, not refitted every year.
- 12 years and two strong runs (2016, 2023-25) are the whole sample. The paper record needs years before it proves
  anything on its own.

## Improvements tested (study14, 15 Dec 2026)

Each change tested against the live Income engine, KSE-100 proxy, 2012-02 to 2026-11, after costs
(`research/dividend_swing/study14.py`, `.out`):

| Change | Income engine a year | Worst fall | vs live engine | Verdict |
|---|---|---|---|---|
| Live engine (equal weights) | 30.0% | -25.0% | | |
| **Weight by dividend yield** | **30.6%** | **-21.0%** | +0.4%/yr, both halves better, 9 of 15 years, P 75% | **Applied** |
| Buy only in sectors ahead (3 / 6 months) | 29.0 / 28.1% | -19.5 / -12.6% | -1.0 / -1.8%/yr | Not applied: less return (the 200-day check already does this job) |
| + sell when the sector falls behind | 28.9 / 28.0% | -12.9 / -12.5% | -1.4 / -2.1%/yr (2012-18 -4.7 / -6.2) | Not applied: halves the worst fall but holds ~4 stocks and ~50% cash |
| Teacher's ex-date dip as the ENTRY (limit 0.8-1.45x the dividend below, on the ex-date) | | | -0.7 to -3.8% a call vs buying at the open | Rejected: waiting costs more than the dip saves |

Two engines with the yield weights: 25.8% a year, worst fall -25.5% (live design on the same data 25.6%, -27.5%).

## Real-money test: Rs 5 lac, 1 Dec 2023 to 15 Dec 2026 (study15)

Same monthly decisions as the live system, bought at the next open in WHOLE shares, 0.25% a side, 15% tax on
dividends, 15% capital gains tax on each year's net realised gain (`research/dividend_swing/study15.py`, `.out`).

| Run | Rs 5 lac became | A year | Worst fall |
|---|---|---|---|
| Ideal (fractions, no tax) | 17.57 lac | 51.2% | -21.8% |
| **Realistic** | **15.41 lac** (15.25 lac after selling everything and paying tax) | **44.8%** | **-22.1%** |
| Costs 0.5% a side / 1% a side | 14.66 / 13.33 lac | 42.5 / 38.1% | -22 / -23% |
| Trades one session late | 15.03 lac | 43.7% | -22.0% |
| Broker allows only 100-share blocks | 11.67 lac | 32.2% | -17.2% |
| Non-filer (30% / 30% tax) | 13.42 lac | 38.4% | -26.9% |
| Trim / top-up only when off by 5% (408 trades, not 1,124) | 15.08 lac | 43.8% | -22.0% |
| KSE-100 index (dividends in) | 13.79 lac | | -22.6% |
| Our basket of its members, no costs or tax | 15.95 lac | | -22.3% |
| T-bills, before tax | 7.69 lac | | |

Years: 2024 +86.3% (index +84.3%), 2025 +67.4% (+51.2%), 2026 to 15 Dec -4.2% (-2.2%). Later starts (Jun 2024, Dec 2024,
Jun 2025, Dec 2025) beat the KSE-100 index by +7, +14, +11 and +4 points. Costs Rs 58k, dividend tax Rs 40k, capital
gains tax Rs 124k over the 3 years. 1,124 trades (about 31 a month, mostly small top-ups at each 50 / 50 re-balance).

Blind spots to keep testing: these 3 years were a large-cap boom (hard for any stock picker; the ideal edge over the
member basket was eaten by costs and tax); stocks that left the market are missing; the proxy is not the exact
KSE-100 list; the live prediction weights were fitted on data including these years (this test uses walk-forward
scores); dividends are counted on the ex-date, paid weeks later; big orders at the open can move small stocks.

**Applied 15 Dec 2026:** the 5% trim band (`two_engine.trim_band` 0.05). A stock you already hold is topped up or trimmed
at a month end only when it is 5% of the whole portfolio away from its size on the card; new buys and full sells
always happen. About 11 trades a month instead of 31, for about -1% a year in the test (within noise).

## Against mutual funds and ETFs (15 Dec 2026, `research/dividend_swing/vs_funds.py`)

Fund returns from Karachi Stocks' fund table (MUFAP-style, NAV on 11 Dec 2026, after fund fees, before the investor's tax):
52 equity funds, index funds and stock ETFs (pension VPS funds left out). The system over the same windows with whole
shares, 0.25% a side, the 5% trim band, before the investor's tax (starts 1-2 Dec, the funds' windows start ~11 Dec).

| Window | System | Equity funds median | System beat | Best fund |
|---|---|---|---|---|
| 1 year | +7.2% | 0.0% (several funds show 0) | 48 of 52 | HBL Investment Fund B +16.2% |
| 2 years | +77.0% | +33.2% | 50 of 52 | NBP Financial Sector +90.0% |
| 3 years | +240.7% | +114.5% | 51 of 52 | Alfalah GHP Dedicated Equity +373.1% |

ETFs, 3 years: UBL Enterprise +206.9%, NIT Gateway +183.1%, NBP Growth +165.8%, JS Momentum +150.0%, Meezan KSE index
fund +115.1%. After all the investor's taxes the system made +196.7% over 3 years (fund figures are before them).
Limits: today's fund list only (closed funds missing), backtest vs real funds' live record, 10-day window offset.

## Income engine switched to the teacher's rules (study17, 15 Dec 2026, owner's decision)
Buy at 10x the dividend (yield 10%+, paid both years, power / chemicals only after a raise), sell at last year's peak
(within 2% of the 250-session high) when the dividend was not raised, at yield 8% or a dividend stop; the 200-day
check is dropped; yield weights kept; the ex-date swing is NOT used (study16: it loses money).
2012-26 Income engine alone: teacher + trap + yield weights 32.2%/yr, worst -28.3%, 12-month losses 7% of the time;
old rule (200-day) 30.6%, worst -21.0%, 4%. Extra +1.7%/yr (90% range -2.4..+4.7, P 71%), 2012-18 +0.6, 2019-26 +2.7.
Trade-off accepted: more return, deeper Income falls (the Growth half is uncorrelated, 0.05).
