# Distressed asset-heavy companies (tested and built 8 Dec 2026)

Umer: "businesses with distressed asset-heavy balance sheets, like Agha Steel; list a few every day; make sure the
calculations are accurate". Scripts: `research/distress/` (`dlfin.py` = Karachi Stocks yearly statements of every
stock -> `data/khi_fin/`, `study.py`, `study.out`). Live: `pipeline/distress.py`, card `underdogcard.distress_card`,
run inside the evening Lab (`lab.run`, after the radar), config `lab.distress`.

## Definitions
- Asset-heavy: fixed assets >= 50% of total assets (latest annual statements).
- Distress signs (one point each): loss for the year; EBIT below finance cost; interest-bearing borrowings >= equity
  (or equity <= 0); current assets below current liabilities. Distressed = asset-heavy + 2 or more signs.
- Book value is shown with and without the revaluation surplus. AGHA FY26: Rs 25.72 a share (P/B 0.24x) but Rs 2.79
  (P/B 2.2x) without the Rs 16.5 bn surplus: the "cheap on book" story is mostly a valuer's write-up.

## Test (point in time, 2011-2026)
Statements of year Y count from the annual results date (data/results.csv.gz), else 1 May of Y+1. First session of
each quarter (non-overlapping 60-session windows), liquid Rs 2m+, non-financial; next open; vs same-size liquid
stocks; before costs. 3,382 company-years, 247 companies.

| group | n | 3 months | 1 year | notes |
|---|---|---|---|---|
| all liquid non-financial | 6,771 | +0.0% | -0.1% | yardstick |
| asset-heavy, healthy | 743 | +0.7% | +3.0% | |
| DISTRESSED asset-heavy | 792 (68 cos) | -0.9% | -6.3% (median -18%, 31% beat, 5/15 yrs) | value trap more often than a bargain |
| negative equity | 62 (9 cos) | -6.1% | -20.4% (1/12 yrs) | clearest warning |
| P/B <= 0.5 | 141 | +2.6% | +10.6% avg, median -22% | lottery: 2011-18 +46%, since 2019 -6% |
| + strong latest quarter | 142 | -0.6% | +1.2% | a turn did not rescue them |
| cheap only because of revaluation | 103 | +0.7% | +10.1% | halves +8.2 / -3.4: not reliable |

Survivorship: the price file has only companies listed today; the bankrupt ones are missing, so the true record
is worse. => The card is a WATCH list with the tested facts, never a buy list.

## Accuracy rules (each stock, before it is shown)
- Year consistency (khi.check_financials): equity <= assets, EPS sign = profit sign; assets = liabilities + equity
  within 1%; fixed / current assets <= total assets; current assets >= each of their parts (KEL 2024 had current
  assets Rs 0.2 bn on the site vs ~Rs 220 bn: a unit slip, refused).
- Statements must be the LATEST announced year: CNERGY / PIBTL / ASTL had FY25 loss statements on the site while
  their FY26 results (profits) were out; such a stock waits until the source updates. Accounts two years old ->
  shown with "newer ones are overdue" (late filing is itself a warning); older -> refused.
- EPS cross-check (3%): scstrade snapshot yearly EPS, else the results announcement (earnings.company FY/CY row).
  Group (consolidated) names: company-only statements, said.
- Shares: scstrade snapshot 'nos' (millions); a change of 3%+ since the year end is said (bonus or rights issue);
  per-share figures use today's count. (Snapshot market cap is in Rs bn, rounded: never used for shares.)
- Price: the radar's checked close.

## Live behaviour
Statements cached in state/lab/fin (refreshed weekly per stock, 240 s of fetching per run, never-cached and
loss-making first). Up to `per_day` (5) names a day: new entrants first, then the longest not shown
(state calls.json `distress`). Card + text to the Lab chat (admin by default).
