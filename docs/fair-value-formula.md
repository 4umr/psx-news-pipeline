# Our own fair value formula, tested (27 Dec 2026)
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
