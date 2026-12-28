# Market phases on the PSX: what was tested (28 Dec 2026)

Scripts and outputs: `research/market_compass/`. KSE-100 (total return) daily since May 2002, PKRV T-bill yields since 2006.
One wrong row in the source (Sunday 7 Jan 2024, 78,824) is dropped. Used by `pipeline/marketcompass.py` and `pipeline/learn.py`.

## The four phases
Two published facts: KSE-100 against its 200-day average; 3-month T-bill yield against 124 sessions earlier (0.5 point = a move).

| Phase | KSE-100, next 6 months (middle) | Higher on | Gold in Rs | T-bills | Our swing calls won |
|---|---|---|---|---|---|
| Yields falling | +21% | 89% of days | +9% | +5% | 89% of 80 |
| Steady yields, up-trend | +7% | 65% | +6% | +5% | 84% of 62 |
| Mixed | +7% | 68% | +10% | +6% | 85% of 33 |
| Down-trend, yields rising | -4% | 31% | +17% | +7% | 69% of 36 |

- Cases since 2006, counted six months apart: yields falling 19 of 19 up (87-100% with other ways of counting); down-trend with rising
  yields beat T-bills in 4 of 12, and 7 of the 12 still ended higher. The weak phase is mainly three stretches: 2008-09, 2018-19, 2021-23.
- Corrected 28 Dec 2026: the first count (3 of 11) missed 12 Sept 2006, exactly half a point up, through a rounding slip. No return changed.
- Same picture with seven other settings and in both halves. Yields moved in time by chance (400 tries): the weak phase as weak in 3.2%, the strong one in none.
- As a rule looked at once a month (T-bills only in the weak phase, 0.5% a switch, before tax): 21.8% a year against 14.7%, worst
  fall -41% against -69%, 12 switches. 2006-12 +23.7 / 8.4, 2013-19 +15.7 / 13.4, 2020-26 +26.3 / 22.3. Much of the gain is 2008.
- Checked every day instead of once a month: 20.1%, 67 switches.
- Swing calls: leaving out the weak phase lowered the account from 21.8% to 20.8% a year. Calls are not stopped.
- Limits: few separate cases, one country, settings chosen after looking at several rules. Odds, not a forecast.

## Along the way (`together.py`, `study_card.py` = the four-page card)
- January 2006 to December 2026: Rs 1 lakh became 17.1 in the KSE-100 (14.5% a year), 9.8 in T-bills (11.5%). Calendar years won: 10 each.
- Stretches with a 2-point move in the 3-month yield: rising, T-bills won 4 of 5; falling, shares won 3 of 4 (not in late 2008).
- Same six months, shares against the change in yields: correlation -0.41.

## What did not work
- Support and resistance of the index: at an old low 49% went up 4% first (71 cases), after any similar dip 51%. Old highs 62% against 63%.
- Waiting for a 10% dip instead of investing monthly: 197.5 against 198.7 lakh on 25.2 lakh paid in.
- The 200-day average alone: 16.4% a year against 14.5% since 2006 but 129 switches, and behind in 2020-26 (18.3 against 22.3).

## Holding periods (bought at a month start)
Lost money: 1 year 24%, 3 years 20%, 5 years 6%, 7 and 10 years 0%. Beat T-bills over 10 years: 83%.
