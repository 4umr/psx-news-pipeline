# Dividend swing and the 10x-dividend rule (study, 14 Dec 2026)

Umer's teacher (a swing trader) trades bank and other dividend stocks like this:
1. Prices peak before the dividend meeting; after the ex-date they fall MORE than the dividend (Rs 10 dividend, Rs 15-20 fall).
2. So sell before the ex-date and buy back on the dip, then sell again near the old peak. Take the dividend only if no dip comes.
3. Value anchor = 10x the annual dividend (MCB Rs 36 -> Rs 360, UBL Rs 32 -> Rs 320). Buy at or below it in tranches, more on
   bad news. Sell at last year's peak if the dividend was not raised and nothing changed in the business.
4. Swing the range several times a quarter. Pre-open orders placed at night.

Scripts: `research/dividend_swing/study.py` (ex-date, windows, strategies, yield buckets, rule as trades),
`study2.py` (pre-announcement run-up, portfolio, dividend traps, bank dip swings), `study3.py` (fixed market yardstick,
sell-and-rebuy at ex+20, today's list). Outputs `study.out`, `study2.out`, `study3.out`.

Data: `data/history_2010.csv.gz` (adjusted via PSX reference price: daily total return = c / ref - 1), `data/results.csv.gz`.
Cash dividend events 2011-2026 matched to announcements (no bonus in the same event), liquid (20-day median value traded
>= Rs 10m), dividend >= 1% of the price: 1,027 events, 149 stocks. Yardstick = equal-weight liquid market. Costs 0.25% a side,
dividend withholding tax 15%. Old dividends are divided by later bonus / split factors (BAFL 2026 bonus) so the trailing
dividend is per share of today.

## Verdicts

| Claim | Result | Verdict |
|---|---|---|
| Falls more than the dividend on the ex-date | Close falls 0.89x the dividend (median 0.94x); open 0.70x; only the intraday LOW is 1.45x. Banks 0.86x | FALSE at the close |
| Falls 3-4 dividends after the ex-date | Peak before to trough after = 4.4x the dividend, but the same window 60 sessions earlier (no dividend) = 3.8x | Normal volatility, not a dividend effect |
| Price runs up before the dividend | +2.2% in the 20 sessions before the announcement, but only in hindsight (events selected because a dividend came). Tradeable test (expected payers, buy 5 sessions before): -0.5% to the announcement, +0.2% to the last cum day | Not tradeable |
| Sell before, buy back after | Sell last cum day, buy back at the ex-day close -0.07%; buy back at ex+5 +0.2%; limit order 1.5 dividends lower (else ex+20) wins 80% of the time but -0.67% on average (t -3.0); sell at the announcement -1.8%; sell last cum day and rebuy at ex+20 -1.3% (banks -0.2%, before 2019 +1.3%, since 2019 -1.0%) | Costs money on average. Only exception: after a 5%+ run into the ex-date, sell the last cum day and buy back at the ex close +0.4% (t 2.3), small |
| Short swings in banks (buy 5% under the 20-day average) | +0.28% (t 1.1) vs random entries +0.09% | No edge |
| **10x dividend anchor (yield >= 10%)** | Consistent payers, next 12 months vs the market: yield < 4% -1.7%, 6-8% +3.9%, 10-12% +6.9%, 12-15% +11.3%, 15%+ +16.0% (11 of 15 years) | **TRUE: the real edge** |
| Sell at last year's peak if the dividend was not raised | At the 52-week high, not raised: -0.7% over 12 months (t -0.3). At the high WITH a raise: +8.2% (t 4.8) | Half true: do NOT sell at the high when the dividend was raised |

## The rule as money (monthly, 2012-02 to 2026-11, 20% cap a stock, cash at the policy rate, costs)

Buy consistent payers (paid in each of the last 2 years) at yield >= 10%; sell at the 52-week high without a dividend raise,
or when the yield falls to 8%.

| Portfolio | CAGR | Volatility | Worst fall | Rs 1m becomes |
|---|---|---|---|---|
| Yield >= 10% (avg 8.5 names) | 27.6% | 19.9% | -32.6% | Rs 37m |
| Yield >= 12% | 26.0% | 18.9% | -31.3% | Rs 31m |
| Banks only, yield >= 10% (avg 2.6 names) | 25.0% | 16.6% | -18.8% | Rs 27m |
| All consistent payers, no rule | 21.0% | 24.0% | -59.8% | Rs 17m |
| Liquid market, equal weight, total return | 19.5% | 27.6% | -59.8% | Rs 14m |
| KSE-100 (dividends in) | 20.0% | 20.3% | -42.2% | Rs 15m |
| T-bills | 11.3% | | | Rs 5m |

By period: 2012-18 the rule made 21.3% vs liquid market 24.5% and KSE-100 17.9%: it LAGGED the market there
(banks only 11.7%). 2019-26: 33.3% vs 15.3% / 21.8% (banks only 38.0%). The edge is mostly from the high-rate years and the
2023-25 re-rating of cheap dividend stocks. Rule as single trades: yield >= 10% +16.6% vs the market per trade (t 4.4,
9 months), entries 2011-18 +2.9%, 2019-26 +23.2%.

Why it feels like "never in loss": the rule portfolio was never more than 13 months under its old high (KSE-100 price: 76
months, May 2017 - 2023); 12-month periods with a loss 7% vs 27%. Worst 12 months -30% (KSE-100 -29%).

Dividend cuts: yields of 15%+ were cut by 20%+ within a year in 44% of cases (still +7.1% when cut, +27.4% when kept);
10-15% yields cut in 23% (-0.4% when cut, +12.9% kept). Profit covering the dividend 1.2x+ +15.3% (2011-18 +0.5%).

## Limits
- Regime: weak 2011-18. Survivorship: only stocks listed today. Overlapping 12-month windows (fewer independent tests).
- Tranches and "buy more on bad news" were NOT tested.
- The KSE-100 is a total return index, so the comparison is like for like (corrected 26 Dec 2026).

## Today (panel 7 Dec 2026, trailing 12-month cash dividend per share of today)
Yield >= 10%: NBP 19.9% (profit covers 0.92x), POL 15.0%, BAFL 13.2%, KAPCO 11.1% (not raised), INDU 10.9%, APL 10.6%,
BOP 10.3%. Just below: UBL 9.8%, HUBC 9.5%, MCB 9.3%, BAHL 9.2%, AHCL 8.9%, NCL 8.8%, FFC 8.7%, HBL 8.3%.
None at the 52-week high. Teacher's anchors: MCB 10x = 360 vs 386 (7% above), UBL 320 vs 327.7 (at the anchor).

# Part 2: what else decides the result (study4-6, 14 Dec 2026)

Scripts: `study4.py` (20+ point-in-time factors on every month-end row, the anchor test, dividend announcements, dividend
month), `study5.py` (the rule and 11 variants as money, walk-forward multi-factor score, bootstrap, where the money came
from, capacity), `study6.py` (trap types, dividend-cut exits). Bonus / split detection was tightened (announced bonus or a
split ratio only): yields changed in 1.6% of rows. EPS for profit cover is now the proper trailing 12 months (the first
cover test summed only two quarters).

## The fair yardstick changes the picture
| 2012-02 .. 2026-11 | CAGR | Volatility | Worst fall | Sharpe | 12-month periods lost | 2012-18 | 2019-26 |
|---|---|---|---|---|---|---|---|
| 10x rule (V0) | 27.7% | 20.0% | -32.6% | 0.80 | 7% | 21.6% | 33.3% |
| 30 most traded stocks, WITH dividends | 21.3% | 28.6% | -57.0% | 0.44 | 29% | 21.0% | 21.5% |
| KSE-100 (dividends in) | 20.0% | 20.3% | -42.2% | 0.48 | 27% | 17.9% | 21.8% |
| T-bills | 11.3% | 1.3% | 0 | | 0% | 8.4% | 13.9% |

Excess over the 30 most traded stocks with dividends: +3.3%/yr, 90% range -3.0 .. +13.1, P(>0) 85% (block bootstrap).
2012-18 -1.1%/yr (no edge), 2019-26 +7.1%/yr. Beat them in 8 of 15 years: behind in strong bull years (2012, 2013, 2016,
2020, 2024), well ahead in bad ones (2017 -6.8 vs -20.0, 2018 +7.7 vs -11.1, 2021 +21.4 vs -14.9, 2022 +4.1 vs -20.1).
=> SURE: about half the risk of the big stocks for the same or better return. NOT proven: a higher return than the big
stocks in every regime.

Where the money came from (60 holding spells): about a quarter dividends (10.7-12.5%/yr), most from the P/E rising after
buying cheap (+49%/yr of spells entered 2012-18, +32% 2019-26); profit growth -9% / +7.5%. The rule is buy cheap, get paid
to wait, sell on the re-rating.

## Factors inside yield 10%+ (next 12 months vs the market; most overlap-adjusted t under 2: the sample is 63 stocks)
- Dividend raised vs a year ago +14.2% vs +5.7% (both halves); a cut in the last 3 years: no difference.
- Banks +22.1% vs +7.4%; banks worked in cutting AND hiking cycles (+23 / +21), other high-yield stocks only while SBP was
  hiking (+10.1 vs +0.4 cutting). HINDSIGHT: rates up 2+ points in the next year +23.6%, cut 2+ points +5.4%.
- Trap types: finite-life power plants (KAPCO 137 months at 10%+ yield, -3.2%/yr vs the market; ALTN, KOHE, PKGP negative;
  HUBC +12, NPL +26) and cyclical chemicals at peak dividends (EPCL, DOL, NOVENTRA, ARPL: -23%, both halves).
- KSE-100 below its 10-month average: +15.1% vs +9.7% above. Market-wide cheapness (median payer yield 8%+) +14.9%.
- Profit cover 2x+ +23% (2019-26 only); under 1x NOT a trap (+10%); P/E under 5 +18% (2019-26 only).
- Statements (ROE, cash conversion, free cash flow cover, debt, P/B): no reliable separation (ROE 15-25% best but 25%+
  worst; low debt worst): not used. Momentum, 200-day trend, distance from high, volatility: no difference.
- Bigger names (Rs 100m+/day) +18% vs Rs 10-30m +7.5%.
- Anchor: yield 8% (12.5x) reached within 12 months by 33% of 10-12% yielders (median 4.3 months), 22% of 12-15%, 7% of
  15%+ (they earn through dividends, not a return to 12.5x). Worst fall inside the year: median -7 to -10%, 1 in 4
  -16 to -20% (=> buy in two halves).
- Announcements: raise 10%+ +1.8% over 60 sessions (t 2.3, median -0.3%); cut -1.6% on the day, then nothing; omission
  -2.8% on the day then +4.5% (2019-26 only); resumption +3.2%. Dividend-month premium +0.4%/month, t 0.9: none.

## Variants as money (study5/6, excess vs the 30 most traded with dividends)
V1 raised-only 27.4% (-31%); V3 yield 12%+ 26.2%; V4 15%+ 24.6% (worst -26.5%); V5 relative top fifth 25.9% (-43.7%);
V6 Rs 30m+ 23.9%; V7 sell only at 6% 26.8%; V8 banks <= 40% 26.9%; V9 + KSE-100 trend filter 22.4% (worst -24.3%);
V13 power / chemicals only when the dividend was raised 28.3% (-31.8%, 12-month losses 5%, both halves slightly better);
V14 sell on a 20% dividend cut 27.7%; walk-forward score of all 20 factors: top minus bottom fifth +4.3 pts, t 0.6;
inside 10%+ it ranked WORSE than chance (-4.5). => more formulas did not beat the one-line yield rule.
Capacity: Rs 4m portfolio builds every position in under a day at 10% of value traded, Rs 40m in ~3 days, Rs 400m ~32.

## Final rule (v2)
Consistent payers (paid in each of the last two years), Rs 10m+/day, trailing 12-month cash dividend (bonus adjusted).
Buy at yield >= 10%. Power plants and chemicals only when the dividend was raised vs a year earlier. Equal weight, max 20%
a stock, idle money in T-bills. Sell at the 52-week high only when the dividend was not raised, or at yield <= 8%.
Buy in two halves (half now, half 10% lower or after 3 months: risk control, not tested for return).
Today: NBP 19.9%, POL 15.0%, BAFL 13.2%, INDU 10.9%, APL 10.6%, BOP 10.3% (KAPCO 11.1% excluded: power, not raised).

## Still missing
Delisted companies (survivorship: failed high yielders are not in the data), declared-but-not-paid dividends (earlier
signal), dividend tax changes (bank super tax), a third regime. Next: a live paper portfolio scored for 12 months.

# Part 3: the model on the KSE-100, swing time frames, rallies and sectors (study7-10, 14 Dec 2026)

Umer: "test our model on all KSE-100 companies, different swing trades and time frames; what usually happens when a
stock goes up; sector rotation; dependable notes, everything tested". Scripts `research/dividend_swing/kse.py`
(shared builder, cache data/kse_cache.pkl, not committed), study7 (KSE-100 test), study8 (rallies), study9 (sectors),
study10 (sector filter on the model). Rally and sector notes in full: `docs/sector-rotation.md`.

## The KSE-100 yardstick (point in time, no look-ahead)
Each month-end the 100 largest companies by market value that trade Rs 1m+ a day; membership counts for the next
month (matches 82 of today's 100; avg 92.8 members a month). Excess = vs the equal-weight members (or market-value
weight), total return, 0.25% a side. Survivors only (every stock in the file is listed today): flatters everything.

## Time frame decides it (study7)
- Month-end panel, every member, excess vs the members: v2 +0.16% (5 sessions), +0.87% (21), +2.88% (63), +5.13%
  (126), **+10.40% (252, beat 57%; 2011-18 +2.1 / 2019-26 +14.3)**. Yield 15%+ payers +12.35%; yield < 6% -1.36%;
  non-payers -0.24%. v2 minus the rest: 21 sessions +0.82 (t 2.28), 63 +2.40 (t 2.18), 252 +8.66 (t 1.70, 71% of months).
- SWING TRADES from the first day a member qualifies (442 entries, 94 stocks, 28.5 a year), excess after costs:
  5 sessions **-0.79% (t -3.50, 2 of 16 years)**, 10 -0.68%, 21 +0.01%, 63 +0.23%, 126 +1.46% (median 0), **252 +5.49%
  (t 3.11, 12/15 yrs; absolute +33.6%, 72% made money)**. (Corrected 15 Dec: the yardstick now also buys at the open on
  the entry day; members open +0.24% above the previous close on average, which had made open entries look worse.) Fresh high-yield stocks keep falling for weeks (the yield
  is high because the price is falling): **this is not a 1-8 week swing trade; it is a 6-12 month hold.**
- Exits: anchor (12.5x the dividend or 252) +3.69% (median +2.26, t 2.89, ~203 sessions); fixed targets +10/15/20%
  hit 69/57/48% but earn only +0.6 to +1.1% (they sell the winners early); 15% closing stop +3.64% but median -0.5%
  and 33% stopped. Path: worst point in 126 sessions median -8% (1 in 4 -15%), best +19%.
- Entries: next open +1.46% (126); **close above the 20-day average first** (median wait 10 sessions) +2.45% (t
  2.28); 5% limit dip fills 46% (+2.81%) but the ones that never dipped did better (+3.53%); two halves ~ all-in.
- Monthly v2 portfolio inside the KSE-100 (2012-02 to 2026-11): **30.7%/yr, worst fall -33.5%, Sharpe 0.93**, halves
  30.4 / 30.9, vs members equal weight 22.4% (-55.9%) and market-value weight 20.7% (-46.3%); excess vs market-value
  +7.6%/yr (90% +3.3..+13.2, P 100%), beat it 12 of 15 years.

## Sector filter on the model (study10; sector score at the last COMPLETED month)
- Trades by the sector's past 6-month excess: ahead of the market 126d **+4.11% (t 2.59)**, 252d **+9.18% (median
  +3.90)**; behind -1.34% / +3.29% (median -2.50). Both halves same direction (2011-18 +6.9 vs -3.0;
  2019-26 +10.3 vs +8.5), 9 of 14 years. 3 months similar (8/15 yrs); 12 months flips in 2019-26 (not used).
- Portfolios (same months): v2 30.7% / -33.5%; buy only in sectors ahead (6m) 31.8% / -28.2% (B minus A +0.7%/yr, P
  66%: not proven better); 3m 33.1% / -28.1%; **buy in sectors ahead AND sell when the holding's sector falls behind:
  6m 30.8%/yr, worst -14.8%, Sharpe 1.16; 3m 34.7%, worst -12.3%, Sharpe 1.27**. Neighbouring lines (-5% / 0 / +5%)
  all cut the worst fall (-10% to -29%); selling on the sector alone without the buy filter did NOT (-31 to -33%).
  The catch: it holds ~5 stocks and ~60% in stocks on average (40% of the time under half; the rest earns T-bills).
  It is a more selective, more cautious version, not a free lunch; variants were chosen after looking (many tries).
- Sector momentum alone (top 3 sectors by 3 months, members, 10% cap): 32.2%/yr but vol 32%, worst -47%, 2026 -18%.

## Decision notes (not live; owner decides)
1. Use the dividend model as a 6-12 month position, never a 1-8 week trade. 2. Exit at the anchor or after a
year; no fixed targets. 3. Enter after a close above the 20-day average. 4. Prefer picks whose sector beat the
market over the last 3-6 months; the cautious mode also exits when the sector falls behind (holds cash).

# Part 4: every model on ONE KSE-100 yardstick, every time frame, combined (study11-12, 15 Dec 2026)

Umer: "run every model on the same KSE-100 test". Before, each model was tested on its own universe (150 most traded,
mid/small caps, payers) against its own benchmark. Now: KSE-100 point-in-time proxy, total return, 0.25% a side, the
same months; walk-forward models (refitted each year on earlier years only) from 2015. Scripts study11.py (single
models, results events, portfolios), study12.py (filters and blends); outputs study11.out / study12.out.

## Which model works at which time frame (top fifth minus the other members, points of excess, overlap-adjusted t)
| Hold | Best (t >= 3, same sign both halves) | Comment |
|---|---|---|
| 1 week | results-day reaction +0.44 (t 3.3), surprise +0.31 | under the ~0.5% round-trip cost: no swing edge |
| 2 weeks | results-day reaction +0.79 (t 4.3), sector momentum +0.70 | still about the cost |
| 1 month | above own 200-day +1.24 (t 4.7, 14/16 yrs), all-in-one model +1.25 (t 4.0, 11/12), sector momentum +1.32 (t 3.5), results reaction +1.10, surprise +1.08, strong result +0.98, momentum +0.94, earnings growth +0.91 | the trend / results family |
| 3 months | earnings growth +3.13 (t 3.4), all-in-one +2.78, results reaction +2.63, above 200-day +2.43, dividend v2 +2.42 | |
| 6 months | above 200-day +5.08 (t 3.1), all-in-one +4.89, earnings growth +4.91, dividend v2 +4.84, sector +4.35 | |
| 12 months | dividend v2 +9.37 (t 1.8; 2011-18 +4.8 / 2019-26 +14.0), cheap P/E +7.94 (mostly 2019-26), above 200-day +6.54 | value / income family |
| AVOID | all-in-one bottom fifth -1.08 a month (t -3.3, 1 of 12 years positive); weak result + down 3% on the day -2.85% over 3 months (1 of 15 years) | the best avoid list |
No edge in KSE-100 stocks: low volatility (negative), 1-month reversal, F-score, cheap P/B beyond a week, own
same-month history beyond a month. Results events: buying any KSE-100 stock after its result loses -0.74% in the first
week (t -9); Conviction-like (strong + up 5% + run-up <= 15% + above 200-day) +8.6% over 3 months (n 68, t 2.5, halves
+8.2 / +8.7) = the Conviction rule also works on big caps; up 5% on the day +4.8% / 3 months, +11.2% / 12 months.

## Portfolios inside the KSE-100 (2015-02 to 2026-11, market-value proxy 16.3%/yr, worst fall -46.3%)
| Portfolio | /yr | worst fall | Sharpe | excess 90% range |
|---|---|---|---|---|
| A dividend model v2 | 23.7% | -33.5% | 0.62 | +0.3..+10.1 |
| **B dividend v2, only stocks above their 200-day** | 24.0% | **-25.0%** | 0.72 | -2.3..+11.9 |
| E all-in-one model top 10 | 25.8% | -48.2% | 0.58 | +3.8..+16.5 |
| H sector momentum top 10 | 24.0% | -49.1% | 0.48 | +4.2..+16.5 |
| G earnings growth top 10 | 21.2% | -38.9% | 0.46 | -2.0..+12.2 |
| **BE half B + half all-in-one** | **25.5%** | **-29.7%** | **0.68** | **+3.5..+11.6** |
| BH half B + half sector momentum | 24.9% | -32.0% | 0.59 | +4.2..+10.9 |
| BEH thirds | 25.4% | -33.4% | 0.61 | +5.1..+11.8 |
2012-2026 (without the walk-forward models): A 30.0% / -33.5%; B 30.0% / -25.0% (Sharpe 1.03); BH 34.0% / -32.0%,
13 of 15 years ahead, excess +11.1%/yr (90% +6.9..+16.9). Income and growth sleeves are uncorrelated (monthly excess
correlation dividend vs all-in-one 0.05, vs sector -0.11): blending halves the uncertainty of the excess.
- MARKET TREND RULE (KSE-100 below its 10-month average -> T-bills) inside the KSE-100: cut the dividend model's worst
  fall only to -26% while costing ~6%/yr (2015+: 23.7% -> 17.1%; it missed the 2020 rebound) and did not cut the
  growth models' falls (-48 -> -46%). Different from the mid/small-cap Core 20 test, where it halved the falls. For a
  KSE-100 portfolio the stock's own 200-day filter (B) does the protecting at no cost.

## Decision notes (nothing live; owner decides)
1. No KSE-100 swing trades under a month: costs eat the edge. 2. A two-engine portfolio: half income (dividend model,
only stocks above their 200-day), half growth (all-in-one model top 10, or sector momentum top 10), reviewed monthly.
3. Never hold the all-in-one bottom fifth. 4. Results trades on big caps: the Conviction-like rule, 3 months.
Limits: survivors only; many variants tried (the blends are simple halves of tested sleeves, nothing fitted); the
2023-25 rally dominates absolute returns; 2026 so far the growth sleeves are negative (-4% / -13%).
Picks at the end of Nov 2026: dividend v2 above 200-day APL, BAFL (other v2: BIPL, BOP, HMB, INDU, NBP, POL are below
it); all-in-one top 10 OGDC, FCEPL, EFERT, PAKT, PNSC, FFC, POL, PPL, GHNI, AICL; bottom fifth includes SYS, TRG, LCI,
SEARL, SNGP, PKGS, EPCL, SAZEW, PSEL, PTC.


## Part 5: the teacher's method as real money (study16, 15 Dec 2026)
Rs 500,000, 1 Dec 2023 to 15 Dec 2026, all money in one strategy, whole shares, 0.25% a side, 15% dividend tax, 15% CGT.
Teacher's rules = steady payer at yield >= 10% (10x dividend), sell at last year's peak without a raise, at yield 8% or a
dividend stop; swing = sell at the close before the ex-date, buy back on the ex-date (limit k x dividend below, else close).
(First run credited the dividend to shares bought back ON the ex-date: a bug that made the swing look +31% better; fixed.)

| Variant | After all tax | A year | Worst fall | Trades |
|---|---|---|---|---|
| Teacher's rules, hold through the dividend (no swing) | **15.47 lac** | 45.0% | -16.7% | 648 |
| Teacher's rules + swing, buy back 1.45x dip | 15.23 lac | 44.3% | -16.9% | 912 |
| Teacher's rules + swing, 1.0x dip | 14.90 lac | 43.2% | -16.7% | 912 |
| Our Income engine (200-day, yield weights) | 14.19 lac | 41.0% | -14.5% | 571 |
| Our Income engine + swing | 13.68 lac | 39.3% | -14.5% | 814 |
| Two engines (live, 5% band) | 14.80 lac | 42.9% | -22.0% | 408 |
| KSE-100 price | 13.79 lac | | | |

The swing again costs money (more trades, the dip fills 36% of the time at 1.45x, buy-back averages 1.0x the dividend:
no gain vs keeping it). The teacher's BUY/SELL rules beat our Income engine in 2024-26 (no 200-day check: in a strong
rally the check kept money idle); over 2012-26 the 200-day check raised return and cut the worst fall (part 3/4).
"Recovering a 10 lac loss in 3 months": KSE-100 median 3-month return 3.8% (2008-26), top tenth of windows +19.7%;
after a 35% fall the next 3 months +8.9% median, +20% or more only 26% of the time. Fast recoveries happen in the
rebound after a crash, or with bigger capital / margin, not from the swing itself.

## Part 6: the teacher's dividend CYCLE (study18, 15 Dec 2026)
Buy after the ex-date drop, sell when the price is back at the pre-dividend close, hold if stuck. 862 cash ex-dates of
liquid KSE-100 payers 2012-26 (split-adjusted). TRUE: the ex-date close falls 1.00x the dividend (median); the price got
back to the pre-dividend close 96% of the time (banks 98%), median 8 sessions (banks 9), before the next ex-date 87%;
trades: avg +2.9% (banks +3.7%), worst tenth +0.2% = why it "never loses". BUT holding the same stock over the same
days earned more (+3.7%, banks +4.7%), the 4% that never got back lost ~30% (held 500 sessions), and capital rotated
through cycles (study18b, 2-8 slots, policy rate when idle) compounded only 8-19%/yr vs 22.8% for the KSE-100 members
held with dividends and 32% for the Income engine (study17). Best variant: banks, buy 5 sessions after the ex-date,
19.4%/yr (money idle half the time: ~16 bank ex-dates a year). => useful as ENTRY timing and a "value it returns to"
line, not as the money-maker.

## A shared "dividend cycle" write-up checked (27 Dec 2026, `research/cycle_claim/`)
2,088 cash ex-dates 2011-2026 in shares trading Rs 2m+ a day; 15% dividend tax, 15% CGT, 0.2% a side.
- **Ex-date drop / dividend** (market-adjusted median): payout under 2% 0.85, 2-4% 0.92, 4-7% 1.02, 7-10% 1.02, 10%+ 1.03. One payout a year 0.98, three or more 0.96: the size matters a little, the number of payouts does not.
- **Buy 10 sessions after an ex-date, sell before the next:** one payout a year of 7%+ : +17.0% avg, 65% won, only 49% beat T-bills, +0.6% vs the KSE-100 (n 89); holding through +17.6%. No edge over holding.
- **Holder in profit, sell the day before and buy back 5 sessions later, all taxes and costs:** payout under 4% -0.7%, 7%+ +0.5% (t 1.9), **10%+ +1.5%, 63% won (n 103, 2011-19 +2.0%, n 20; 2020-26 +1.3%)**; after 10 sessions +0.6% (t 1.1), so the buy-back must be quick. Best of three waiting times: treat as a candidate. Live since 27 Dec 2026 as a private alert on the owner's own holdings (`myportfolio.ex_check`, `swing_back`).
