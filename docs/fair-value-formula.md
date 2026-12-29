# Our own fair value formula, tested (27 Dec 2026)
**WITHDRAWN 30 Dec 2026:** every number on this page came from a panel whose yearly profit and book moved with the share price. Use `docs/fair-value-model.md`. Kept as a record only.
Scripts and output: `research/fair_value/` (test, like_ours, five, health). KSE-100 members (proxy) month by month 2012 to April 2026, point in time, dividends counted.
**Fair value = average of A and B**, required return r = policy rate (held between 9 and 16%) + 5 points.
- A (profit): book value + 10 years of profit above r, the return on equity fading in a straight line to r. One-off quarters at their normal level.
- B (dividends): last 12 months' dividend growing 5 years at (normal ROE x profit kept), at most 8%, then 5% a year for ever.
**What happened next (12 months; then 36 months a year, share of cases that lost money over 36 months):**
- 25%+ below value (635 cases, 46 companies): 81% made money, middle +36%; +28% a year, 14% lost. 2012-18 74% / +14% / 22%; 2019-25 84% / +35% / 10%.
- 0 to 25% below: 66%, +16%; +13%, 34%. More than 30% above: 55%, +5%; +4%, 42%.
- Dividend yield 10%+ in both years AND 25%+ below: 83%, +42%; +32%, 14% (338 cases, 29 companies). Same yield, 0 to 25% below: 70%, +16%; +13%, 37%.
So a small discount says little; only a deep one has paid. Rank link with the next 12 months: 0.07 in 2012-18 (t 1.3), 0.17 in 2019-25 (t 2.8).
**Health score** (up to 11 plain checks): the weakest lost money over 3 years far more often in 2019-25 (49% against 20%), no difference in 2012-18: a warning, not a signal.
Limits: only companies still listed today, overlapping months, two market cycles; the combination was fixed after seeing the single formulas on both halves.
## Which cheap shares recovered, and the scan of 27 Dec 2026
- After a share was 25%+ below value (`recover.py`): the price reached that day's value within 12 / 24 / 36 months in 27 / 48 / 59% of cases. With the latest profit up on a year ago AND the price above its 200-day average: 93% made money in 12 months,
  3% lost money over 36 months, 74% closed the gap in 36 months (101 cases, 22 companies). Fell over the last 12 months: 73% made money, middle +22%.
- Scan of 126 companies (24 Dec prices; `verify.py` on the 14 cheapest): 25%+ below on 12-month profit = NML, ATRL, NRL, PRL. NBP 24% below only because its Rs 35 dividend is above its profit. CNERGY, GADT, KAPCO, NCPL, NPL fall out once one-off quarters or dividends are corrected.
- The refineries stand on boom profit (margins about $30 a barrel in July to September, about $6 in December): on a 5-year normal profit only ATRL stays cheap (about 19%). None passes value, profit direction and trend together.
- Weak point of the formula: value A lets a low return drift UP to the required return, so asset-rich companies that earn little and pay little (NML: 5-year return about 6%) look cheaper than they are.
## Which method for which kind of company (29 Dec 2026, `research/fair_value/by_sector.py`)
11 methods, 9,790 monthly cases, 138 companies, 2012 to April 2026. "Link" = rank link of value/price with the next 12 months, 2011-18 then 2019-25.
- Fertilizer (5 companies): dividends at ONE long-run rate, link +0.37 / +0.20; 15%+ cheap made money in 91% of cases, 15%+ dear in 47%. The formula above: +0.10 / -0.16, so it is the wrong tool here: it fades returns that have stayed high for 15 years.
- Power: the formula above (+0.33 / +0.35) or long-rate dividends (+0.36 / +0.43). Fuel sellers and cement: profit that fades (+0.41 / +0.45, +0.24 / +0.30).
- Oil and gas producers, textile: weak in 2019-25. Food, pharma, tech, autos: every cash-flow method gives far less than the price (0.3 to 0.6 of it); do not quote a rupee value from them.
- Banks (`banks.py`, 15 banks, 2012 on): dividends at one long-run rate again ranked best (+0.30, +0.07, +0.42 for up to 2018, 2019-21, 2022 on; 15%+ cheap made money in 82% of cases, 15%+ dear in 56%), but it sits
  below the price of banks that keep much of their profit. Book value x (ROE - 6%) / 10%: +0.30, only 2022 on (book values go back 5 years) and a level far above the price. Neither gives a sure rupee value.
- Data fault found: for some groups the results feed mixes parent-only and whole-group profit per share (one tech and one fertilizer company checked against their filings' news reports). Check group figures before quoting a value.
- The rupee level moves a lot with the inputs: one point on the rate is about 10%. Few companies per sector, overlapping months, best of 11 methods picked after seeing the results: treat as a guide. The live cards still use the formula above.

## The right price to buy (29 Dec 2026, `research/fair_value/buy_price.py`)
Fair value is the most a share is worth paying; the right price to buy leaves room for being wrong.

| Kind of company | Method | Buy at | Made money in 12 months at or below it |
|---|---|---|---|
| Fertilizer | dividends | 85% of value | 98% of 141 cases |
| Banks | dividends | 85% | 85% of 364 |
| Oil and gas producers | dividends, 3% growth | 85% | 100% of 44 (2 companies) |
| Power | profit and dividends | 70% | 87% of 170 |
| Fuel sellers | profit fades | 70% | 83% of 174 |
| Cement | profit fades | 70% | 84% of 146 (61% in 2012-18) |

All together: 87% of 1,039 cases, middle +48%, 4% lost 20% or more. Between the buy price and value 67%, above value 60%, above 1.5 times value 47%.
2012-18: 83%, 2019-26: 88%. One case per company and year: 84% of 168. **Bought in 2018: only 5% made money.** The sector table and the margins were
chosen after seeing the results, months overlap, and only companies still listed are in the test.
