# The stored fair value model (version 1.0, locked 30 December 2026)
Live code: `pipeline/rightprice.py`; rules and test record: `pipeline/fairmodel.json`; tests: `research/fair_value/` (panel, model, model_luck, one_model, zones, parity, save_model).

## The rule, the same for every share
1. **Earning power** = book value a share + 10 years of usual profit above the 16% a year a share must earn, fading to 16%. Usual profit = the average of the last 4 quarters and the 5-year return on book value.
2. **Dividends** = the last 12 months' dividend (never more than the profit), growing 5 years at usual return x profit kept (at most 8% a year), then 6% a year, at the same 16%.
3. **Fair value** = half of each. Fertilizer companies: dividends alone, the only rule that passed there.
4. **Right price to buy** = 85% of fair value or less. **Accumulation zone** = 70% to 85%, bought in steps. **Deep zone** = below 70%.

## Why the value does not jump around
Neither the share price nor the policy rate is in the rule. The value of a company changes only when it reports new profit, dividend or book value, and the answer says what changed.
Every value given is kept (`fair_log`, sealed): same company figures = same value. The rules change only with a new test and a new version number.

## Record: price as a share of fair value, next 12 months (sectors graded A or B)
| Price | Made money | 2012-18 / 2019-26 | Middle return | Lost 20%+ |
|---|---|---|---|---|
| Below 70%: deep zone | 84% of 1,052 | 89% / 84% | +52% | 8% |
| 70% to 85%: accumulation zone | 78% of 601 | 78% / 78% | +31% | 5% |
| 85% to 100%: fair, no margin | 74% of 595 | 76% / 72% | +27% | 8% |
| 100% to 150% | 72% of 1,532 | 75% / 70% | +18% | 12% |
| Above 150% | 56% of 3,411 | 58% / 52% | +5% | 23% |

Any share in these sectors: 67% of 7,191, middle +18%. One case per company and year (all sectors): 78% of 344.
Bought at 85% or less in 2017: 50% made money, **in 2018: 24%**, in 2021: 46%. A cheap share still falls when the whole market falls.
Luck check: companies' values were swapped at random 500 times; cheap shares beat dear ones by as much as in the real test in none of them.
Value Watch (25%+ below): 84% of 1,244; with every check passed 93% of 290 (34 companies).

## Sector grades
A = passed in 2012-18 and again in 2019-26. B = right direction in both, but few cheap cases, so less certain. C = failed or too few cases: only a guide number, no buy price, nothing on cards.
"Usual price" = what the market has normally paid as a part of our value.

| Sector | Grade | Method | Usual price | Bought at 85% or less, made money in a year |
|---|---|---|---|---|
| Banks | A | half profit, half dividends | 0.94 | 82% of 611 (16 companies) |
| Power | A | half profit, half dividends | 0.87 | 78% of 314 (8 companies) |
| Fertilizer | A | dividends | 1.02 | 99% of 91 (4 companies) |
| Refineries | A | half profit, half dividends | 1.22 | 83% of 84 (4 companies) |
| Oil and gas producers | B | half profit, half dividends | 1.58 | 85% of 137 (4 companies) |
| Textile | B | half profit, half dividends | 1.54 | 81% of 91 (6 companies) |
| Other | B | half profit, half dividends | 1.96 | 84% of 87 (5 companies) |
| Fuel and gas sellers | B | half profit, half dividends | 1.64 | 78% of 81 (4 companies) |
| Factories (steel, glass, paper, cables) | B | half profit, half dividends | 1.86 | 62% of 66 (10 companies) |
| Investment and insurance | B | half profit, half dividends | 1.79 | 80% of 56 (3 companies) |
| Cars | B | half profit, half dividends | 2.12 | 97% of 35 (8 companies) |
| Chemicals | C | half profit, half dividends | 1.75 | 57% of 75 (5 companies) |
| Cement | C | half profit, half dividends | 1.89 | 74% of 50 (9 companies) |
| Technology | C | half profit, half dividends | 2.09 | 100% of 12 (2 companies) |
| Food | C | half profit, half dividends | 5.25 | too few cases |
| Pharma | C | half profit, half dividends | 3.75 | too few cases |

## Buying in steps (289 separate entries)
All at once at the first month below 85%: made money 81%, average +48%, worst tenth -16%. A third each at 85%, 77.5% and 70% of value: 82%, +42%, worst tenth -13%; all three steps were
reached in 77% of cases. Steps do not raise the return; they soften a bad entry. After the first buy the price fell another 7% in the middle case and 19% or more in one of four.

## Real-money test (30 December 2026, `research/fair_value/money_test*.py`; the rule was not changed)
Bought at 85% of value or less, sold above 100%, next-day prices, 0.5% cost each way, dividends in, at most 10% in one share, the rest in the KSE-100. January 2012 to 15 December 2026, before tax.
- 25.3% a year against 19.5% for the KSE-100 (2012-18: 21.7 / 19.3; 2019-26: 28.7 / 19.7). Ahead in 11 of 15 years. Worst fall -45% against -40%: it does not protect in a crash.
- One month late 25.7%, without the three best shares 23.4%, cost 1% each way 24.2%. Lowest P/E or P/B, same number of shares: 14.7% and 16.2% (without the 10% limit; the model that way 24.2%).
- Buying every share with a 10%+ yield did as well (27.0%). With both 26.0%; high yield but not cheap on our value 21.2%; cheap on our value but yield below 8% 21.6%.
- As a price target it is weak: from 70-85% of value the price touched the value within 1 / 2 / 3 years in 49 / 63 / 67% of cases. Above 150% of value: 53% made money in a year, 39% beat the KSE-100.
- First signals since December 2025: 10 of 16 up, average +3% against about +2% for the KSE-100. Only shares still listed; the rule was chosen on the same years.

- **"Yield 10%+" on the cards (his yes, 30 December):** last 12 months' dividend is 10% or more of the price, before tax. It changes no value and filters nothing. Paid out more than earned (172 cases): 86% made money, but a middle
  return of +34% against +52% when profit covered it, so the caution stays next to the mark (`money_test4.py`).

## The alert (`pipeline/zonewatch.py`)
A card when a share comes into its zone. The exact rule, bought at the next day's close: 190 entries, 75% made money in a year (76% in 2011-18, 74% in 2019-25), middle +28%, 13% lost 20% or more,
the price fell 8% more first in the middle case. In 2017 and 2018 only 2 of 13 made money. The 5% limit for one company is a safety rule, not a tested number.

## Limits
- Only companies still listed today are in the test, which flatters every number. Months overlap. The half-and-half rule was picked from six after seeing them all, the grades after seeing the sectors.
- One sector alone proves little: with random values, some method "passes" in most sectors. The evidence is the whole market together.
- Book values in the test are the parent company's in some groups; the live figures are the group's. FFC, HUBC, PSO and Lucky differ most.
- Value says what a share is worth paying, not when it rises: check news and trend first.

## The fault that was corrected (30 December 2026)
The older tests (27 and 29 December) kept one yearly P/E and P/B for 12 months, so "profit" and "book" moved with the share price. Their numbers (87% of 1,039, 86% of 938, 88% of 95, the 11-method sector table)
are withdrawn. The panel now uses each quarter's reported profit and each year's reported book value, known only from the day of the result.
