# Broker track record (24 Dec 2026)

Umer: "I want broker research PDFs, and the image of that broker before, what was their call, because most brokers are
giving false calls." Code: `pipeline/brokercalls.py`; history: `pipeline/broker_calls.csv.gz` (facts from published notes).

## What was read
| Source | Calls |
|---|---|
| JS Global daily Technical Outlook (Karachi Stocks archive), Jun 2024 - Dec 2026, 598 notes | 1,159 picks with two targets and a stop; a strategy table for ~12 stocks |
| AHL recommendation tables: 14 Nov 2024 (Dec-25 targets), 21 Nov 2025 (Jun-26), 23 Dec 2025 and 27 Feb 2026 (Dec-26) | 149 ratings with targets |
| IGI strategy 2026 (10 Dec 2025, Dec-26 targets) | 39 |
| Single company notes with a target (JS, Topline) | 6 |
| SCS analysts' notes | 9 picks |
| KSE-100 targets for Dec 2026 | AKD 263,800, IGI 215,000, AHL 208,000, Taurus 206,000, Topline 203,000 |

## Results (to 24 Dec 2026, dividends counted for the stocks and the KSE-100, targets adjusted for splits)
Corrected 26 Dec 2026: the picks were first measured without dividends against an index that includes them (-13% became -7% / -8%).
The last column was not re-run and is still without dividends.
| Buy list | Buys | Promised | Delivered | KSE-100 | Targets touched | Beat the KSE-100 | Other liquid stocks that beat it |
|---|---|---|---|---|---|---|---|
| AHL 14 Nov 2024 to Dec 2025 | 28 | +29% | +110% | +85% | 25 | 39% | 27% |
| AHL 21 Nov 2025 to Jun 2026 | 26 | +28% | +18% | +11% | 13 | 46% | 21% |
| AHL 23 Dec 2025 to now | 29 | +26% | -7% | -2% | 15 | 45% | 14% |
| AHL 27 Feb 2026 to now | 32 | +30% | -8% | 0% | 10 | 44% | 31% |
| IGI 10 Dec 2025 to now | 34 | +34% | -7% | -1% | 5 | 38% | 15% |

- The size of the promise is what fails, not mainly the choice of stocks: the average promise is about +30% every year,
  whatever the market does. In 4 of 5 lists more Buys beat the index than other liquid stocks did.
- Inside a list, a bigger promised upside went with a WORSE result in 4 of 5 lists (rank correlation -0.11 to -0.47,
  +0.08 in Nov 2024). The lists overlap in time: a hint, not proof.
- Even in the boom year fewer than half of the Buys beat the KSE-100 (a few heavy banks carried it).
- No index target for Dec 2026 was reached (record close 191,033).
- JS picks (1,046 that could be bought): first target first 50%, stop first 50%, average trade -0.3% before about 0.5% costs
  (planned +2.0% against -2.6%). After 20 sessions -0.8% against the KSE-100, 40% beat it, t about -1.1 on monthly averages:
  no edge, not proof of harm. The last 18 months alone looked worse (t -2.7); the longer record says coin flip.

## Not covered
AKD's PDFs are gone from its site (single targets only quoted in search results: not used). Lists behind a sign-up were left alone.
AHL's April 2026 table is an image. Bonus issues under 25% are not adjusted. Small samples get no verdict (under 20 picks).

## Live
- Evening Lab run: `collect()` reads the new notes; Fridays the overview card goes to the bot chat.
- `/broker` (all), `/broker JS`, `/broker FFC` (every broker's calls on a stock); a broker's PDF sent to the chat is read
  (known tables, else Gemini with every number checked against the text), saved, scored from then on, and answered with
  that broker's earlier calls. File ids travel encrypted; results are private.
- Each December / January: add the new year-end index targets to `INDEX_TARGETS`.

## AHL against our own rules on the same days (24 Dec 2026, `research/brokers/ahl_vs_system.py`)
Our side is a REPLAY (rules chosen in December 2026 with this history known; the growth scores are walk-forward), AHL's calls were
made live: treat our lead as flattered. Dividends included, 0.25% a side, before tax.

| | 14 Nov 2024 - 23 Dec 2025 | 23 Dec 2025 - 24 Dec 2026 | Whole period | Worst fall |
|---|---|---|---|---|
| Our two engines | +111% | +3% | +120% | -19% |
| AHL Buys, newest list each time | +113% | -7% | +97% | -25% |
| KSE-100 (dividends in) | +82% | -2% | +78% | -23% |

- Month by month ours was ahead in 11 of 25, average +0.3%, t 0.4: no proof that we are better.
- The lead is the income half (+139%). The growth half (+100%) was level with AHL; held 3-6 months its picks did worse than AHL's.
- Picks beating the average KSE-100 stock after 6 months: income 64% (45), AHL 51% (115), growth 45% (53).
- Stocks on both lists were not better (40% of 25).

## Active calls (30 Dec 2026)
- `/broker` = active calls + the record; `/broker active`, `/broker record`, `/broker AKD`, `/broker FFC`. Read every evening after the Lab and again on
  request; the Friday message has both cards. Bot chat only.
- Live target prices: ksestocks.com "PSX Broker Forecasts" (robots.txt allows reading), one page per share with broker, target, date set and target month,
  read in three light requests (`compiled_targets`). 30 Dec: 422 targets, 93 shares, 22 names. It is a second-hand list: the 2027 PDFs are not public. The one
  target we also hold from the broker's own note matched (JS on SYS, 185). It prints no Buy / Hold / Sell, so none is shown.
- Counted as active: the newest target per broker and share, not touched, 30+ days to run, under a year old, split-adjusted, between 0.4 and 3.5 times the
  price and (4+ brokers) within half to double the middle target. Picks: newest note per share, target and stop untouched, within 10 sessions.
- Index targets for December 2027: twelve brokers, 204,343 to 254,500, same source.
- New lists are judged after 90 days at the earliest; a target without a rating counts as a Buy when it was 10%+ above the price.
