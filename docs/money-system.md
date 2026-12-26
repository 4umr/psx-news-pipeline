# The Money System: how to actually grow money on PSX (study of 6 Dec 2026)

Umer asked: "deeper study, all sources and past data, I want to make actual money, design how to make money
actually". This is the result: every idea we have tested, put together as ONE system and run as real money
from January 2010 to 4 December 2026, with costs, idle cash earning T-bill interest, liquidity limits, a trend
filter, tax and three sizes of capital. Scripts: `research/money_study/` (m_core.py, m_results.py, m_combo.py,
m_robust.py, now.py).

> Corrected 26 Dec 2026: the KSE-100 is a total return index. The first version added dividends to it a second time (24.3% a year);
> the index really made 18.8%. The bigger gap to our systems is not a bigger proven edge: the stock lists leave out failed companies.

## 1. The answer in one paragraph

Most of the money on PSX comes from simply OWNING good shares for years: the KSE-100 (dividends in) returned
18.8% a year since 2010 against 10.8% for T-bills. Our tested edges add a few points on top: a better list of
20 stocks (+9%/yr, flattered: see limits), results signals (+2.6%/yr) and, most importantly, a trend filter that steps out of
the market in long falls (the worst fall shrinks from -49% to -33%; in 2008 the index lost 57% while the
filter made +12%). Together: about 30.7% a year before tax and ~26% after, against ~18% for an index fund,
with smaller falls. Expect less in the future: 2023-2025 was a once-in-a-decade rerating.

## 2. What was run (Rs 10m unless stated, 2010-01-04 to 2026-12-04)

| System | % a year | Worst fall | Worst year | Worst 3 years (a year) | Rs 1m became |
|---|---|---|---|---|---|
| T-bills only | 10.8 | 0 | +5.7 | +5.9 | 5.7m |
| KSE-100, dividends in (index fund) | 18.8 | -48.5 | -15.3 | -17.8 | 18.4m |
| Equal-weight liquid stocks | 16.3 | -61.5 | -23.7 | -22.5 | 12.8m |
| Core growth alone (20 stocks) | 28.0 | -45.4 | -13.6 | -12.9 | 63.9m |
| Results signals only, cash in T-bills | 17.1 | -18.1 | +1.1 | +1.3 | 14.4m |
| Core growth + results signals | 30.6 | -49.1 | -13.3 | -14.9 | 89.7m |
| Core growth + trend filter | 28.2 | -36.4 | -20.3 | +3.0 | 65.7m |
| **Core growth + results + trend filter** | **30.7** | **-33.2** | -16.9 | -0.2 | 91.6m |
| Core defensive + results + trend filter | 28.0 | -26.2 | -12.0 | -4.9 | 63.8m |
| KSE index fund + trend filter | 20.8 | -34.2 | -22.0 | -4.6 | 24.0m |
| 60% system, 40% T-bills | 22.9 | -27.8 | -5.6 | -5.6 | 32.1m |

Capital size: Rs 1m 30.3%, Rs 10m 30.6%, Rs 50m 28.9%, Rs 200m 28.2% (the results signals stop fitting:
a position may be at most 10% of the stock's daily value traded).

Rules used: buy at the next open (skip if locked at the upper limit), tier costs (0.5-1.3% a round trip),
0.4% a side to move money between the base and a signal, position <= 10% of 20-day value traded, idle cash at
the SBP policy rate in force each day. Core growth = 20 liquid stocks (top 120 by value traded), best mix of
earnings growth, 12-1 month momentum and low volatility, at most 2 per sector, no loss-makers, rebuilt every
3 months, 0.4% a side. Results signal = EPS +50% (or back to profit) + up 3% on the results day + chart
confirms (stage 2 uptrend or relative strength top 30%), held 60 sessions, Conviction Stack grade A first.

## 3. Stress tests

Trend filter (Core growth + results; the filter moves the base to T-bills while the KSE-100 is below its
average):

| Average | % a year | Worst fall | Worst year | Switches |
|---|---|---|---|---|
| 100-day | 31.2 | -18.3 | -8.6 | 8 a year |
| 150-day | 29.4 | -31.1 | -20.9 | 7 a year |
| 200-day | 30.7 | -33.2 | -16.9 | 6 a year |
| 250-day | 28.7 | -34.8 | -13.3 | 5 a year |
| **10-month, checked at month end** | 29.7 | -32.6 | **-5.6** | **25 in 17 years** |

Every length roughly halves the worst fall; the return stays about the same. The 10-month rule needs the
fewest decisions (fewer costs and taxes), so it is the one chosen. 100-day looks best but trades 8 times a year
(likely luck).

Start year (to Dec 2026): from 2010 30.7% vs index 18.8; 2012 33.0 vs 20.1; 2014 27.4 vs 16.1; 2016 26.2 vs
16.5; 2018 27.9 vs 17.7; 2020 35.4 vs 23.3; 2022 44.0 vs 31.8. Ahead from every start.

The 2008 crash (KSE-100 only, data from 2008): buy and hold 14.4%/yr, worst fall -69%, 2008 -57%; with the
200-day filter 16.5%/yr, worst fall -35%, 2008 +12%.

Tax (approximate: 15% capital gains tax on each year's gain for the active systems, the index fund taxed once
at the end, T-bill profit 15%): T-bills 9.2%, index fund 17.7%, Core growth 23.9%, system 26.3%. Tax eats
about half of the stock-picking edge; the trend filter's protection stays.

## 4. Honest limits

- **Survivorship:** our price file has only companies listed today. Delisted losers are missing, which flatters
  every stock list (Core growth, signals, equal weight). The KSE-100 itself is real. Assume the stock-picking
  edge is about half of what the table shows.
- **The 2023-2025 boom** (index +64%, +94%, +57%) is inside every number. It will not repeat on schedule. A fair
  forward guess for PSX shares is the 10-year PIB (~12.9%) + 5 points = ~18% a year, plus 2-4 points from the
  system, ~17% after tax. Inflation is ~10%, so the real gain is ~6-8% a year.
- The trend filter loses in choppy markets: 2026 so far -17% with the filter vs +1% without (it sold near lows
  and bought back higher). It pays in big falls only. It must be followed every time, or it is worthless.
- The system was below the index in 8 of 17 calendar years. Beating the market every year is not possible.

## 5. The design: the PAKISTAN INVESTORS Money System

**Layer 0: before investing**
- Keep 6 months of expenses in a bank / money market fund. Never invest borrowed money or money needed
  within 3 years.
- Be an active tax filer (non-filers pay higher tax on gains and dividends).
- Under Rs 500k: buy an index ETF (NBPGETF / UBLPETF; Shariah: MZNPETF) instead of 20 stocks.

**Layer 1: the base (most of the money): Core growth, 20 stocks**
- Equal amounts, at most 2 per sector, rebuilt at the end of every quarter (last trading day of Mar / Jun /
  Sep / Dec; buy at the next open), exactly as tested.
- Lower risk: Core defensive (growth + low volatility + dividends): worst fall -26% instead of -33%.

**Layer 2: the engine: results signals take 10% slots**
- When a strong result comes with a 3%+ rise and the chart confirms (the pipeline's "rule met" note and
  Conviction Stack cards), sell 10% of the base equally and buy the stock at the next open. Hold 60 sessions,
  then put the money back into the base. Grade A first. At most 10 slots.
- Never: a stock after a lower-limit close, a volume burst after a bad result, a stage 4 downtrend.

**Layer 3: the safety switch: 10-month trend filter**
- On the last trading day of each month: KSE-100 close vs its average of the last 10 month-end closes.
  Above: stay invested. Below: move the base into T-bills / a money market fund until a month-end close is
  back above. About one or two switches a year.
- Today: Nov close 176,739 vs 10-month average 170,025: INVESTED (only 4% above: a further ~4% fall by
  month end would switch it).

**Layer 4: rules that protect the plan**
- Write every trade down (date, price, reason). Compare with the index every quarter.
- No tips, no averaging down on falling stocks, no all-in on one idea.
- Add money every month (the biggest lever of all).

**Automated (moneysys.py, from 7 Dec 2026):** the evening swing scan runs this as a Rs 1m paper portfolio
and sends the bot chat the month-end check, the quarterly rebuild list and every slot opened / closed.

**Time needed:** daily 0 minutes (the bot sends signals), month end 10 minutes (filter), quarter 1 hour
(rebuild).

## 6. What it could mean (Rs 1m now + Rs 50k a month)

| Return after tax | 5 years | 10 years | 15 years |
|---|---|---|---|
| 9.2% (T-bills) | 5.3m | 12.0m | 22.4m |
| 15% (cautious) | 6.3m | 17.0m | 38.6m |
| 20% (fair) | 7.3m | 23.1m | 62.5m |
| 26% (2010-2026 history) | 8.8m | 33.4m | 111.8m |

The monthly saving matters as much as the return. There will be years of -15% to -30% on the way.

## 7. Today's Core growth list (scores of 4 Dec 2026)

MTL, POL, ATRL, APL, OGDC, KAPCO, BAFL, EFERT, FCEPL, MEBL, NICL, ILP, ENGROH, PRL, ASL, GHNI, NCL, ZUMA, WAFI,
FFC. (Information only. ZUMA and PRL are very volatile; the live paper test of this list started 4 Dec 2026 in
modelpf.py.)

## 8. High-risk version: fewer stocks, more return (tested 6 Dec 2026)

Umer: "I can take high risk, less diversity, maximum money". Scripts `research/money_study/m_conc.py`,
`m_conc2.py`, table `concentration.csv`. Same rules as above (top 120 liquid stocks, quarterly rebuild,
0.4% a side, dividends in, 2010-2026), only the number of stocks and the scoring change.

| Portfolio (10-month filter on, no sector cap) | % a year | After tax | Worst fall |
|---|---|---|---|
| Core growth 20 (the base above, for comparison) | 28.0 | ~24 | -45 (no filter) |
| Momentum, 10 stocks | 33.2 | 28.4 | -34.6 |
| **Momentum, 8 stocks** | **33.9** | **29.2** | **-34.1** |
| Momentum, 5 stocks | 35.5 | 30.7 | -39.2 |
| Growth + momentum, 3 stocks | 37.5 | 32.0 | -42.3 (worst year -27%) |

- Momentum = the 12-month return without the last month. Concentration only pays with momentum; the
  growth + low-volatility mix did NOT improve with fewer stocks (3 stocks 24.8%).
- WITHOUT the trend filter the concentrated momentum lists fell -64% to -74%. The filter is not optional here.
- Sector cap of 2 lowered momentum returns: no cap.
- Calendar years (momentum 8 vs KSE-100 price): 2012 +131 vs +49, 2014 +106 vs +27, 2017 +7 vs -15,
  2020 -1 vs +7, 2024 +142 vs +84, 2025 +29 vs +51, 2026 -12 vs +3. It lags in large-cap rallies and choppy years.
- Halves (momentum 5): 2010-17 42.1%, 2018-26 29.7%: the edge is shrinking.
- Survivorship hurts concentrated lists most (a delisted winner-then-loser is missing). Assume ~25% a year
  before tax for planning, with falls of 35-45% along the way.

**Chosen: Momentum 8 + 10-month filter.** 5 or 3 stocks add 2-4 points for much bigger luck risk.
Rules: every quarter end buy the 8 liquid stocks with the best 12-1 month return (no loss-makers, skip
obvious data errors such as a recapitalised bank showing +987%), equal amounts; month-end filter below its
10-month average -> all to T-bills / money market until back above. Optional: results-signal slots (Layer 2).

Today's list (4 Dec 2026 data, information only): ZUMA, ASTM, PRL, MACFL, JVDC, NCPL, PASL, FCEPL
(next: MDTL, CNERGY, ATRL). Most are small, 50-95% annual volatility stocks: expect daily swings of 5-10%.

Model plan for study, not personal investment advice (SECP licenses investment advisers).
