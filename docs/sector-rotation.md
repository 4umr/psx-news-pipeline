# How big rises happen and how sectors rotate on PSX (study8, study9, study10; 14 Dec 2026)

KSE-100 point-in-time proxy 2011-2026 (`research/dividend_swing/kse.py`), total returns, survivors only. Every
number below is from `research/dividend_swing/study8.out`, `study9.out`, `study10.out`. "t" = overlap-adjusted.
Hindsight sections (what a rise looked like at its low) describe; only "point in time" sections can be traded.

## 1. The usual shape of a big rise (study8 A)
- 2,944 rises of 30%+ from a 6-month low within 126 sessions in 202 stocks (~190 a year; 2026 only 9 so far).
- Gain low to peak: median **71%** (1 in 4 > 113%, 1 in 10 > 170%). Low to peak: median **123 sessions** (~6
  months); the first +30% took a median 98 sessions. Rises are slow, not one-week spikes.
- Dips inside: median deepest pullback **-17%**; 79% had a 10%+ dip on the way up. 2,563 of 2,944 ended with a 15%
  fall from the peak. => a 10-15% stop throws most big winners out.
- At the low (hindsight lift vs ordinary days, same in both halves): 25%+ below the 52-week high 2.16x, down 20%+
  over 6 months 2.74x, loss-making 1.63x, P/E < 6 1.31x, weak last result 1.30x; **heavy volume 0.68x (rises start
  quietly)**; banks 0.72x, tech 1.32x. Rises start from beaten-down, ignored, cheap stocks...

## 2. ...but buying beaten-down stocks does not work (point in time, study8 B)
- First day 25%+ below the 52-week high (1,080): 126 sessions **-0.59%, median -5.5%**, 6/16 years. Most falls keep
  falling; the low is only known afterwards.
- First day up 20% from the 6-month low (1,343): +0.93% (median -4.9%) = no edge. Another +10% followed 72%, +20%
  55%, but 32% fell back to the low. Split: **steady payer, yield 8%+: +4.81% (median +3.9%, t 2.52)**; non-payer
  -0.37% (median -6.8%); after a weak result -2.73%. Volume made no difference.
- **First new 52-week high in 3 months (1,278): +2.32% in 21 sessions (t 5.50, 14/16 years), +3.09% in 126 (t 3.56)**;
  both halves positive, but the median is negative (-0.2% / -1.8%) and only 49% beat: a few big runs carry it. Not
  yet tested as a portfolio with costs (next step before any use).
- Dividend anchor hits (study8 C): in the 90 days before a stock reached 12.5x its dividend, SBP had cut 30% vs 16% of
  misses and hiked 20% vs 46%; KSE-100 up 10%+ 94% vs 82%. Results and dividend raises were the same. Re-rating comes
  from rate cuts and market rallies, not company news.
- Month a rise starts: Mar 1.79x, Oct 1.47x, Aug 1.42x; Feb 0.56x, Jul 0.48x (they cluster at market-wide lows;
  descriptive). KSE-100 months (research/patterns/seasonal_calendar.out): Jan +2.5%, Apr +3.5%, Nov +3.6%, Aug -1.6%.

## 3. Sector rotation (study9)
- MOMENTUM IS REAL: top 3 minus bottom 3 sectors ranked by the **past 3 months: next month +1.63 points (t 3.56, 61%
  of months, 14/16 years, halves +2.18 / +1.13)**, next 3 months +2.88 (t 2.47). 6 months +1.17 / +3.29, 12 months
  +1.33 / +3.43. Past 1 month: weak (+0.47, t 1.07). No reversal at any horizon.
- BUT IT IS SHORT: year-to-year rank correlation +0.07; last year's best sector was top 3 the next year in 5 of 14;
  a sector stays top 3 (6-month) for a median **2 months**. 2017 best (steel) was last in 2018; 2024 best (pharma)
  12th of 14 in 2025. Ride a sector for months, not years.
- Lead-lag: 240 pairs, none passes the multiple-testing bar (t 3.70; best Cement -> Tech next month t 3.09). The
  market's month does not predict any sector next month. => "money moves from A to B" stories are not reliable.
- SBP CYCLE (monthly excess while cutting / hiking): cement +1.72% (t 2.5) while cutting; chemicals -1.76% (t -3.1)
  cutting; fertilizer +1.66% (t 2.3) hiking; tech -1.59% (t -2.6) and insurance -1.59% (t -2.0) hiking. 12 months
  after the FIRST cut (2011-07, 2014-11, 2020-03, 2024-06): cement +26.5% (3/3), refinery +24.1% (3/4); chemicals
  -24.5% (0/4), E&P -17.5%, power -15.3%, food -12.7%. After the first hike (2013-09, 2018-01, 2021-09): chemicals
  +37% (3/3), pharma +30.9%, E&P +9%, banks +7.2%; cement -13.7% (0/3), refinery -16.5%, tech -17.1%. 3-4 cycles:
  direction is consistent, size is not reliable. (eventstats: after cuts later in a run, autos +11.4%, cement +5.2%.)
- Market recoveries (KSE-100 back above its 10-month average after 3+ months below; 6 episodes): next 6 months tech
  +12.5% (4/6), cement +12.4% (4/6); insurance -12.4% (0/4), E&P -9.3% (1/6), fertilizer -7.8%. Up/down-trend alone:
  no sector differs reliably.
- Cheap sectors (highest median yield of payers): top 3 vs bottom 3 next 12 months +7.3 (t 1.11; 2011-18 +0.8,
  2019-26 +12.9) = a regime, not a rule.
- NCCPL investor flows by sector (foreigners, funds, individuals, banks, insurers, companies, brokers; 2019-26):
  **no sector signal** (all |t| < 1.7, signs flip between halves). Following "smart money" by sector does not work.
- Sector x calendar month: 6 of 183 cells pass t >= 2 in both halves (chance gives 2-9): autos April +3.9% (12/14
  yrs), fertilizer June +3.8%, textile March -4.6%, power April -3.2%, tech April -2.8%, food November -2.2%.
  Unproven; information only.

## 4. What to use (decision notes, nothing live yet)
| Use | Evidence |
|---|---|
| Rank sectors by the last 3-6 months' excess; favour the top 3, avoid the bottom 3 | t 3.56, 14/16 yrs |
| Dividend model picks only in sectors ahead of the market (6m) | +9.0% vs +3.4% a year after entry, both halves |
| Rate cuts: cement/refinery up, chemicals/E&P/power lag; hikes the reverse | 3-4 cycles, same direction |
| New 52-week high (first in 3 months) | +2.3% in a month, t 5.5; median negative; portfolio test pending |
| Do NOT: buy a stock because it fell 25%, follow investor flows by sector, trust lead-lag stories, hold last year's best sector | tested, no edge or negative |
