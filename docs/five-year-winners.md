# 5-year winners on PSX: can the next FFC be calculated? (tested 8 Dec 2026)

Umer: "FFC bought 5 years ago would have made ~7x, ~9.7x with dividends reinvested; how to find the next one?"
Scripts: `research/five_year/` (`study.py` builds the cohorts, `analyze.py` the factor table -> `analyze.out`,
`cards.py` the three cards). Data: data/history_2010.csv.gz, data/results.csv.gz, data/khi_fin (local, gitignored).

## Method
Cohorts on the first session of December 2010 ... 2021, outcome = total return (dividends, bonus, splits) to
December five years later. Liquid at the start (median value traded 60 sessions >= Rs 2m, listed 1+ year),
1,139 cases, 324 companies. Statements: Karachi Stocks yearly (company-only), counted from the annual result
date. Market value = raw close x statement shares x bonus/split factors since. Cohorts overlap (only 2-3
separate 5-year periods); delisted companies are missing (survivorship flatters everything); before costs/tax.

## FFC, 1 Dec 2021
Rs 101.70 -> Rs 575.90 (x5.66 price) and 10.4x with dividends reinvested = EPS x3.16 (urea prices, FFBL merger)
x P/E 6.2 -> 11.1 (x1.79) x dividends (x1.84). Score percentile 93% of 132 (P/E 6.2, yield 11%, 5-year ROE 44%).
Same window: size-weighted liquid market 4.2x, median stock 2.0x.

## Findings (best fifth vs the cohort's median stock, 5 years, geometric)
| factor | best fifth | cohorts best > worst | halves (best - worst) |
|---|---|---|---|
| quality + value + yield (rank ROE5 + E/P + D/P) | +38% | 11/12 | +14% / +100% |
| dividend yield | +34% | 10/12 | +13% / +97% |
| low volatility | +30% | 10/12 | +4% / +100% |
| cheap on earnings | +22% | 11/12 | +14% / +60% |
| 12-month momentum | -10% | 5/12 | |
| sales growth 3 years | -17% | 2/12 | |
| loss-making at the start | -17% vs median | lagged in 11/12 | |

Score fifths: typical 5-year multiple 1.92x (best) vs 1.15x (worst); lost money 15% vs 44%; halved 1% vs 14%;
36% of all 5x+ cases came from the best fifth. 10x+: 13 scored cases, 4 in the worst fifth and 4 in the best:
the single 10x is not predictable. Top 20 by score beat the size-weighted market in 12/12 cohorts, about +32% over
5 years (halves +34% / +29%); beat the equal-weight average in 7/12. Market median P/E at the start vs the median
stock's 5-year result: correlation -0.4.

## Today (7 Dec 2026)
Median P/E 9.5 (Dec 2021 9.3), size-weighted 8.6 (7.0), policy rate 12% vs 8.75%. Screen card = top 15 by the
score after sanity checks (not tested on their own): no loss in 5 years, worst-year ROE 8%+, yield under 25%
(KOHE 47% one-off as its power contract ends), max 3 per sector. Not built into the live pipeline yet.

## Do the cheapest blue chips give multi-baggers? (25 Dec 2026, `research/five_year/cheap_blue_chips.py`)
126 monthly starts Jun 2011 - Nov 2021, 36 largest KSE-100 members at the time, 5 years held, dividends included.
- 5 lowest P/E: one or more 3x stocks in 47% of baskets (5 random blue chips 46%): cheap P/E alone adds almost nothing.
- 5 highest dividend yield: 67% (two or more 44%, a 5x 37%), basket 2.19x in the middle, beat the KSE-100 87% of the time.
- By start: 2011-15 67%, 2016-18 36%, 2019-21 100% (dividend basket). The start date matters more than the choice.
- 21% of the high-dividend picks lost money over 5 years. Limits: about 2 independent 5-year periods, failed companies missing, P/E
  known for 77% of cases.
