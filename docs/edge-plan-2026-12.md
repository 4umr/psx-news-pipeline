# Where the edge is, how we are doing, what holds us back (11 Dec 2026)

Evidence: `lab --record` built on 11 Dec from the live call logs (Lab, swing, model portfolios), the public state
(news_log = last 400 news decisions, 27 Nov to 11 Dec), and the tested results in the other docs.

## 1. What we already know works (tested 2010-2026, before going live)

| Idea | Tested result | Strength |
|---|---|---|
| Earnings growth factor (best fifth by last result vs a year ago) | +8.8% a year vs the liquid market, 14 of 16 years | The only plain factor that clears the many-trials bar (t 3.67) |
| Conviction Stack grade A (good result, +5% reaction, chart confirms, run-up <= 15%) | +16% vs similar stocks over 60 sessions (n 66), +6.9% without the 5 best | Strongest, but only 4-5 calls a year |
| Results momentum / reaction (good result + up 3% / up 5%) | about +4% over 60 sessions, t about 2 | Real but modest, weak before 2018 |
| 10-month trend filter on the whole portfolio | worst fall about halved (-49% to -33%) | Risk control, not extra return |
| Warnings: stage 4, head and shoulders top, spring, lower circuit, bad results + volume | -1% to -4% | Useful for what NOT to buy |

Everything else we tried (chart patterns alone, breakouts, magnets, signal-channel style calls, smart money
following, P/E cheapness before 2023, nowcasting results from public data, peer spill-over) showed no edge
after costs. That is a finding too: the market prices public information quickly.

## 2. How the live calls are doing (12 Nov to 11 Dec, about 4 weeks)

| Family | Live so far | Read |
|---|---|---|
| Blue-chip AI views (123 calls) | right 64% at 5 sessions, but 1-month momentum alone is right 58%; Outperform +0.2% | Mostly "Neutral": adds little over a simple yardstick |
| AI views on scan stocks (94) | right 30% at 5 sessions; Underperform calls went UP +4.1% | Worst family. Not helping |
| Scan: volume + good results (51 flags) | +4.7% at 5 sessions, 62% right | Promising, matches the test |
| Scan: asset-backed P/B <= 1.2 (126) | -0.6% at 5 sessions | Tested at 60 sessions; too early, but not starting well |
| Level alerts: sell zone (9) / target 1 (15) | -14.8% (78% right) / +5.4% | Good start, tiny samples |
| Level alerts: in the buy zone (30) | +0.3%, 47% right | No better than chance (as tested) |
| Swing: lower circuit warning (32 closed) | -5.4%, 72% right | Works as tested |
| Trade cards (18, 2 closed) | both stopped, -6.2% | As tested: chart-level calls have no edge |
| Model portfolios (13 sessions) | Core growth -1.6%, KSE-100 -3.9% | Ahead, but 13 sessions is noise |
| Conviction A | none yet (calls count from 7 Dec) | Next results season (late Jan-Feb) is the first real test |

Honest summary: nothing is proven yet and nothing is clearly broken except the AI views on scan stocks. With
daily overlapping calls on the same few stocks, 4 weeks equal only 4-30 independent calls per family.

## 3. The bottlenecks (biggest first)

1. **Proof is slow.** A +3% edge needs 50-180 independent calls to show up; Conviction A makes 4-5 a year. Live
   tracking alone will take years. Backtests carry the evidence, so their quality matters most.
2. **Backtests are flattered.** All 477 stocks in the history file are still listed today (no bankrupt or
   delisted names). Equal-weight results look better than reality. Assume about half the picking edge.
3. **Record quality.** One stock (LEUL, up 122% in 20 sessions) appears in 6 overlapping scan calls and decides
   whole averages; ARMG twice more. Averages need per-stock caps and a corporate-action check before they mean
   anything.
4. **We enter a day late on our best rule.** Tested: buying at the reaction-day close gives +8.1% vs +5.7% at the
   next open (unlocked stocks). Our results alerts arrive in minutes, but every rule still waits for the next open.
   We never measured how much of the move is left 5, 15, 30 minutes after the PSX filing. That needs minute data,
   which we only started collecting on 9 Dec (Karachi Stocks volume) and 11 Nov (scstrade prices).
5. **No consensus.** Earnings surprise (actual vs what brokers expected) is the classic results edge worldwide.
   We hold 1 stored broker expectation. Without consensus we can only judge "vs a year ago".
6. **News trust gate.** 47% of news (188 of 400) is held only because the source is not trusted; 30 stories found no
   trusted copy in time, including real market news (IMF board meeting on the $1.21bn tranche, Rs446bn sukuk
   auction, T-bill yields up before the MPC). Fuel prices are still 10 of 35 channel posts.
7. **Execution unknown.** 47% of the best results stocks lock at the upper limit; costs and fills are modelled,
   never measured. No real fill has been logged.
8. **Too many features, too little signal.** About 20 families send things; only 3-4 have tested edge. The owner's
   attention is the scarce resource.

## 4. The research plan (in order)

Each item: question, data, test, decision rule. Same discipline as before: point in time, next tradable price,
costs, vs similar stocks, both halves, trial count recorded in `trials.py`.

### R1. Clean the scoreboard (this week, no new data needed)
- Per-stock cap in every record average (one stock = one vote per horizon), corporate-action check on any
  |return| > 40% (split, bonus, rights, suspension), flag instead of averaging.
- Rebuild `analog_stats.json` and the results-rule backtests with the fixed EPS parser (open since 20 Nov).
- Decision: the record shows the cleaned numbers; anything that flips sign after cleaning is re-judged.

### R2. Results-day speed (the biggest realistic edge; data: Jan-Feb 2027 season)
- Question: after a GOOD result is filed on PSX, how much of the day's move is still there 5 / 15 / 30 / 60
  minutes later, and how often can you still buy (not locked)?
- Data: our filing timestamps (state events, fast_results), minute prices (intraday release) + minute volume
  (khi-*.csv.gz from 9 Dec). The December-quarter season (late Jan to Feb) will give 150+ results.
- Back-fill now: PSX filing times for past seasons are lost, but the 2,000+ reaction days in history give the
  open-to-close split of the move (how much happens after the open), which bounds the answer.
- Decision: if buying within 15 minutes beats the next open by >= 1.5 points after costs in the season, the
  Conviction / results alerts become same-day calls (private first).

### R3. Broker consensus database (2-3 weeks of building, test in March)
- Collect every results preview with an EPS figure: Karachi Stocks research titles (archive from 2022-23), KSE
  Alert, Trade Chronicle, Topline / AHL previews in the news. Store per company and period.
- Test: surprise vs consensus (beat / miss by x%) on the reaction day and over 60 sessions, compared with our
  "vs a year ago" rule. Needs about 200 matched results: 2023-26 archives should reach it.
- Decision: keep only if surprise adds to the existing rule in both halves.

### R4. Survivorship repair (1-2 weeks)
- Ticker list for the 103 liquidation / default delistings (PSX delisting PDF names -> tickers via the PSX Data
  Portal in a browser, or scstrade name search); fetch their price history (scstrade serves buy-back delistings).
- Re-run earnings growth, Core growth and the results rules with the dead stocks included.
- Decision: publish the corrected numbers; drop anything that falls below the bar.

### R5. Cut what does not work (now)
- AI views on scan stocks: keep logging, stop showing (30% right, Underperform calls rose).
- Trade cards and buy-zone alerts: keep on request only, never pushed (tested and live: no edge).
- Fuel price news on the channel: one official card per change only.
- Decision rule from now: a family that is shown must have a tested edge or be clearly labelled information.

### R6. News: fewer misses (1 week)
- Read the primary sources directly for the missed kinds: SBP auction results (T-bills, PIBs, sukuk), IMF press
  releases calendar, Finance Division. Then the story is official, not "untrusted".
- Raise the trust list with evidence: sources whose held stories were later confirmed by a trusted outlet 80%+ of
  the time (we have the news archive since 4 Dec to measure this).
- Decision: weekly count of missed real stories goes to the 23:45 audit; target under 2 a week.

### R7. Volume and order flow (test in March-April 2027)
- Data now collecting: minute volume of KSE-100 members (khi), daily order flow of KSE-30 (archive-flow), daily
  leverage (MTS, futures OI). Question: does unusual volume in the first hour, or a buyer-share shift, lead the
  next 5-20 sessions? Needs about 60 sessions of data.

### R8. Real money gate (from the trading-system doc)
- Log real fills (price, time, size) for the first 20 trades to measure slippage and locked days against the
  model. Without this, every backtest number is a guess about execution.

## 5. What the 24/7 server changes
It does not reach any source GitHub cannot (SBP, Business Recorder and The News block it). Its value is
continuity: the loop and the minute-level data collection no longer stop when GitHub's jobs stall. That
protects R2 and R7, which depend on unbroken minute data through a results season.

## 6. Timeline
- Week of 14 Dec: R1, R5, R6 (cleaning and pruning, no waiting).
- 15 Dec to 20 Jan: R3 and R4 build, R2 back-fill on history; make sure minute data is complete every day.
- Late Jan to Feb 2027 (results season): R2 live measurement; first Conviction A calls.
- March-April 2027: R2 and R3 decisions, R7 first test, 3-month judgement of the live record.
