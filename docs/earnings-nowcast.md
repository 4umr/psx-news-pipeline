# Earnings Nowcast: research results and plan (6 Dec 2026)

Umer's request: "dig deeper into the earnings nowcast, make it more than this, better, fail proof, more inputs,
strong sources and data."

## Why this matters

On PSX our strongest tested edge is the **results turn**: strong results + a strong reaction + a confirming chart
(Conviction Stack: +14.6% vs similar stocks over 3 months, 74 cases, 2010-2026). Part of the move happens before
and on the results day: good-result stocks drift +2.7% in the 10 sessions before, and buying at the reaction close
earned +8.1% vs +5.7% from the next open. So whoever knows earlier, and better, wins.

## What we tested today (scratch `nowcast/`, walk-forward: every year predicted only from earlier years)

Data: 17,691 results 2011-2026 where both quarters are known (scstrade results history), PSX prices 2010-2026,
commodity prices (World Bank Pink Sheet monthly; Yahoo: Brent, heating oil, gasoline, cotton, sugar, steel HRC,
coal, gas, wheat, gold, USD/PKR), SBP policy rate history, sector peers that had already reported.
Target: a **strong** result (quarterly EPS +50% on a year earlier, or back to profit). A loss after a loss counts
as not strong. A first run counted only the companies that turned to profit and showed a fake 83% hit rate, so it
was corrected.

| Inputs (known 7 days before the result) | Accuracy (AUC) | Top fifth strong | Bottom fifth strong |
|---|---|---|---|
| Company's own results record | 0.69 to 0.71 | 52-55% | 13-15% |
| + sector peers already out this season | 0.70 to 0.71 | 53-56% | 13-14% |
| + price before the result | 0.70 to 0.72 | 54-56% | 12-13% |
| + commodities, rupee, policy rate (sector drivers) | 0.70 to 0.72 | 54-56% | 11-13% |
| all, without the company's own record | 0.58 | | |

All results on average: 30% strong. The odds are well calibrated: of results the model gave about 57%, 57% were
strong.

**Trading on the prediction (liquid stocks, buy 5 sessions before the result, after costs, vs similar stocks):**

| Model fifth | Strong % | To the reaction close | To 60 sessions after |
|---|---|---|---|
| lowest | 11% | -0.95% (0 of 12 years +) | -0.70% |
| highest | 60% | -0.40% (2 of 12 years +) | -0.27% |

A model aimed straight at the reaction (the surprise) did slightly better: bottom fifth -1.5% to the reaction
close, 0 of 10 years positive; top fifth -0.25% (both after costs, so about -0.8% and +0.5% before costs).

Even knowing the result in advance (strong or not) moves the 5-session reaction by only about 3 points on
average. What moves the price is the **size of the surprise against what the market expected**, not the result
itself.

## What it means

1. Public data (the company's record, commodity prices, the rupee, the policy rate, peers' headline results) is
   already in the price. A nowcast built only from it is **information, not an edge**. It is live now as
   "odds of a strong result" in the morning results-due list, logged and scored.
2. The edge sits in three places:
   - **Speed after the result.** Conviction Stack (live), and the first-minute results alert (planned).
   - **Information the market digests slowly.** Company-level volumes and margins that come out between the
     quarter end and the board meeting.
   - **Knowing the market's expectation.** Without it no one can measure a surprise.

## Nowcast v2: the dataset nobody else has

| Layer | What | Source | Status |
|---|---|---|---|
| A. Quarterly financials | sales, gross profit, other income, finance cost, profit, for ~150 liquid companies, 2013-2026 | PSX quarterly report PDFs (financials.psx.com.pk, `sources/reports.py`), read by Gemini, checked against filed EPS (3%) | to build: about 6,000 PDFs, free quota, about 6 weeks at 150 a day |
| B. Monthly volumes by company | car / tractor / bike units (PAMA), cement despatches, OMC sales, urea offtake, power generation | PAMA PDFs (2024+ found by address), news archive (from 4 Dec 2026), broker monthly notes | autos pilot first |
| C. Prices and costs in rupees | cement and urea prices, gas and power tariffs, coal, Brent, cotton, steel, rupee | PSX price-change filings, OGRA / NEPRA (watched), Pink Sheet (needs the current link: the one tried stops at Dec 2024), Yahoo | partly in place |
| D. Market expectations | broker result previews (Topline, AHL, JS, AKD) = consensus EPS per company and quarter; the price drift before results as the market's own vote | ksealert research list (blocked from GitHub, works from home or a server), news previews (`expectations.py`, thin) | needs the server or a laptop task |
| E. Events in the quarter | price increases, plant shutdowns, gas curtailment, insider buying | PSX filings (logged since Oct 2026), news | collecting |

**Model.** Per sector, bottom-up: volume x margin (cement: despatches x price minus coal and power; fertilizer:
offtake x urea price minus gas; OMC and refineries: volumes plus inventory gains from Brent and rupee moves inside
the quarter; E&P: production x Brent x rupee; banks: policy-rate path vs deposit repricing; autos: units x price
minus kit cost in rupees). This is blended with the statistical odds and gives a predicted EPS with a range.
**Surprise = our EPS minus consensus** (or minus the market's implied view where no broker covers the stock).

**Decision gate before anything is shown as a call.** Walk-forward only. The top surprise fifth must beat similar
stocks by more than 1% after costs, from 5 sessions before to the reaction close, in both halves of the history and
in at least 2 of 3 pilot sectors. If not, it stays information, as today.

**Fail-proofing.**
- Every input number is checked against a second source: filed EPS, PSX's own file, PAMA totals.
- A forecast is refused when its inputs are stale or missing.
- Every prediction is logged and scored after the result.
- A monthly calibration check pauses the feature when the live odds drift from the tested ones.
- The record is public in the monthly scorecard.

## Phases

| Phase | Work | Done when |
|---|---|---|
| 0 (done 6 Dec) | Results odds in the morning results-due list, logged and scored (`nowcast.py`) | live |
| 1 (done 6 Dec, see below) | Autos pilot: PAMA monthly units by company, quarter units for INDU, HCAR, SAZEW, MTL, AGTL, ATLH vs results and price | live as information |
| 2 | Quarterly financials database (Layer A), crawl on the laptop or the Oracle server | 95% of extracted profits match filed EPS |
| 3 | Broker preview harvesting (Layer D) from a host ksealert accepts | consensus for 40+ companies a season |
| 4 | Sector margin models (cement, fertilizer, OMC / refinery, E&P, banks), surprise test, decision gate | gate passed or honestly failed |
| 5 | Live: nowcast line before each board meeting, surprise flag at the result, feeding the Conviction Stack | after the gate |

## Phase 1 result: autos pilot (6 Dec 2026)

Data: 44 PAMA monthly files found by address (2022-2026; 5 unreadable), parsed with the live reader
(`sources/official.parse_autos`; two layout fixes found on the way: a cumulative printed on a line of its own in
2024-25 files, and an 'Awaited' month left blank on the Sale row). Scratch: `nowcast/pama_find.py`,
`pama_parse.py`, `autos_test.py`. A '-' month for a maker that sold 100+ a year earlier = not reported (Sazgar
Aug 2026), not zero.

| Test (69 results, 6 makers, ~16 quarters) | Result |
|---|---|
| Quarter units vs a year earlier and quarter EPS vs a year earlier | rank correlation 0.67 |
| Units up: EPS up | 84% |
| Units down: EPS down | 77% |
| Strong result (big_up / turnaround) when units up 30%+ / down / all | 55% / 19% / 38% |
| From PAMA's quarter-end file (~13th) to the results day, vs liquid stocks, units up | +4.3% (42, median +2.4, 69% beat, 11 of 13 quarters) |
| Same, units down | -2.1% (26, median -2.8, 35% beat, 9 of 14 quarters negative) |
| Results day itself | about 0 (the move happens before the results) |
| 60 sessions from PAMA's file | both groups about -5.5% (autos lagged 2022-26): the gain does not last |

Not monotonic (units up 0-30%: +8.4%, 9 cases; up 30%+: +3.2%, 33), before costs, one sector, ~4 years.
=> information only, not a call. Live (`official.py`): every new PAMA file stores each listed maker's quarter
units (`official.autos.units`, completed quarters in `units_hist` for a later live score) and sends the owner a
private "Auto units this quarter" note with the tested record; the morning results-due list (`season.due`) shows
"PAMA units Jul-Sep 2026: x vs y a year earlier (+z%)" for a maker whose results meeting falls within 80 days of
a completed quarter. Self-test `auto_units_tests`.
