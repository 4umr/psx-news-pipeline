# Project history (moved out of CLAUDE.md on 28 Dec 2026, unchanged)

The detailed notes of every build, test and fix, oldest design first. CLAUDE.md is the short guide; search here (grep a module name) for the why behind something. Newer entries at the end win over older ones.

# PSX News Pipeline — project guide (read me first)

Owner: **Umer**, Financial Analyst, runs the Telegram channel/community **"PAKISTAN INVESTORS"** (PSX investors).
Not a developer — explain in plain language, give click-by-click steps, do the technical work yourself.

## What this is
Free, fully automatic pipeline that posts PSX-moving news, official data and market briefs to a Telegram
channel 24/7. Runs on **GitHub Actions** (public repo `4umr/psx-news-pipeline`, branch `main`), not on the laptop.
- Workflow `.github/workflows/pipeline.yml`: cron every 5 min (GitHub actually runs ~every 15–20 min) +
  manual "Run workflow" with a **What to do** menu: run · test --admin-only · test · brief morning/opening/midday/close/results/macro/brokers/week_ahead · about · chats.
  Secrets also include `GEMINI_API_KEY` (set by Umer; health check on 2026-10-16: ok, gemini-2.5-flash).
- `.github/workflows/keepalive.yml`: monthly commit so GitHub never pauses the schedule.
- State (what was sent, snapshots, history) = `state/state.json`, kept in the **Actions cache** (key `psx-state-v2-*`)
  with a backup copy force-pushed to the orphan branch **`state`** (after every run); auto-restored if cache is lost.
- Secrets (GitHub → Settings → Secrets → Actions): `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` (channel `-1004482191611`),
  `TELEGRAM_ADMIN_CHAT_ID` (Umer's *personal* chat id — NOT the bot id 8714104355; bot can't message itself).
  **Never** print/echo secrets or personal ids; Actions logs are public. Don't ask the user to paste tokens in chat.

## Code map (`pipeline/`)
- `__main__.py` CLI: `python -m pipeline run|loop|brief <name>|test [--admin-only]|chats|about [--dry-run]`.
- Owner commands from his phone: send a ticker (STCL), /trade X (trade card), /note X, /portfolio + holdings (or a CSV/Excel file), /plan, /levels,
  /status, /help to the bot chat (`commands.py`).
  `--dry-run` writes messages to `out/preview.txt` and cards to `out/*.png` (no Telegram).
- `runner.py` one pass: collect → watchers → news scoring → send. Every component wrapped in `_safe()`; state always
  saved in `finally`; component-error / source-health alerts to admin after 3 consecutive failures; daily 23:45 report.
  **Infographic mode** (`brand.infographic: true`, default since 2026-10-09): briefs are posted ONLY as image albums
  + short caption (title + top-story source links); every data alert and every score≥8 news item = one infographic
  card + short caption (title + visible links). Quick headlines (score 4–7) stay compact text. Watchers attach a
  structured card spec in `Alert.extra["card"]` (theme, kicker, title, stats, rows, why, sectors, source, links);
  alerts without one get a fallback card parsed from the text. `infographic: false` restores old text posts.
  WhatsApp-ready text copies → admin chat.
- `watchers.py` SBP changes (policy rate, reserves, T-bill/PIB cut-offs, with sanity checks), corporate results (+FY EPS YoY
  from PSX), FIPI/LIPI (+by sector), KSE-100 moves (+intraday path recording), big stock moves & watchlist, PBS CPI/SPI
  (real numbers from the .docx/post), MPC calendar & reminders, PSX company filings (material info, insider dealing),
  unusual volume (needs ≥5 sessions of history), global moves.
- `briefs.py` card albums (Mon-Fri PKT): morning 08:45, opening bell 10:00, midday 12:30, **broker views 13:00**,
  close 17:15 (holiday detection), results tracker 18:30 (only on results days), week_ahead Sun 19:00; macro dashboard
  auto-posts right after each CPI release. AI commentary in briefs via `_ai_points()` (falls back to rule-based highlights).
- `cards.py` matplotlib infographics in the **PAKISTAN INVESTORS brand kit** (`Card` class, px coords, 1080×1560):
  ONE light scheme (warm white bg, white panels, deep green text, gold titles; `THEMES` all share `_LIGHT`, the theme
  name only sets the footer label), "PI" logo (drawn; `assets/logo.png` overrides), serif STIX titles, rounded panels,
  sparklines, footer nav icons + disclaimer. Up green `#1a8a4a` ▲ / down red `#c8372f` ▼. No author tag anywhere.
  Albums: morning = PSX market open + US market close + commodity update + top stories; midday/close = PSX card +
  movers & sectors + top stories; week_ahead = week in review + the week ahead. `alert_card(cfg, spec, when, tiles)`.
  No emoji in images (font can't draw them); `text.parse_math=False`. Preview with `--dry-run` → `out/*.png`.
- `style.py` header/section/footer (one-line signature, **no hashtags**), `to_whatsapp()`.
- `links.py` visible links: decode Google News → publisher URL, short forms (dawn/brecorder/tribune/thenews). `common.link()`
  always renders **plain visible URLs** (hidden <a> links break when copied to WhatsApp).
- `street.py` Street View: captures brokerage forecasts (Topline, AHL, JS Global, AKD…) from news, scores vs actual CPI /
  SBP decisions → accuracy scoreboard (Sunday post). Never invent analyst track records.
- `scoring.py` keyword topics (config.yaml `topics`), dedupe (fuzzy + same-topic; numbers/units and rise=gain
  normalised), US ticker-list filter ("VLO, MPC, PSX" are NYSE tickers), `is_stale()` (old dates in title/URL),
  `exclude_titles` (daily price-list pages), `max_per_global_topic_3h` flood cap.
- `analysis.py` Gemini (free tier, secret `GEMINI_API_KEY`) reads the actual article (HTML or PDF via pypdf) for
  important news: relevant?, summary, why, key facts, level, tone, sectors (fixed list). Not relevant -> admin only.
  Also returns kind (news/opinion/analysis/promo) + event_date: only fresh real news reaches main channel.
  Main channel also requires published <= `max_important_age_hours` (6). Bad key -> one admin warning/day.
  Falls back to `impact.py` rules without key / on error / rate limit. Model in config `ai.model` (auto-picks newest flash).
- `context.py` market context pack (index, movers, FIPI, policy/CPI/real rate, T-bills, KIBOR, reserves, PKR, MPC,
  global, today's headlines marked unverified, broker notes) fed to every AI call. `analysis.narrate()` writes brief
  commentary (What to watch today / What is driving the market / Why the market moved / The big picture).
  Guardrails: `numbers_ok()` rejects AI text with numbers not in the sources; advice sentences dropped; fixed
  sector + KSE-100 ticker lists; `conflicts_official`; `ai.daily_limit`. `_contradicts_official()`: rate cut/hike
  headlines with no SBP meeting today/yesterday -> admin as Unconfirmed.
- Routing: main channel = infographic updates + important news (image + short explanation caption);
  admin channel (`TELEGRAM_ADMIN_CHAT_ID`) = raw headline feed (`raw_news_to_admin`) + warnings + WhatsApp copies.
- `sources/brokers.py` broker research list from ksealert.com/Research (broker, title, PDF) -> 13:00 "Broker Views"
  card, always credited; feeds Street View. Research notes: `docs/broker-research.md`. Never copy broker posters.
- Design (2026-10-13): ONE light scheme for all cards (warm white, deep green text, gold titles); no author tag.
- `impact.py` rule-based impact engine: topic + direction words → level High/Medium/Low, tone, one-line summary,
  sectors positive/pressured. Used in every news post, news card and Top Stories card. General relationships only.
- `style.tidy()` runs on every channel post/caption/WhatsApp copy: **no emojis, no long dashes (—)** (user request).
- `sources/`: `news.py` (RSS + Google News), `sbp.py` (homepage indicators, press releases, MPC calendar), `scs.py`
  (scstrade.com JSON endpoints: results, board meetings, book closures, KSE-100 view, indices, daily activity, FIPI, index
  history, 52-wk), `psx.py` (dps.psx.com.pk/company/SYMBOL filings + EPS), `pbs.py`, `forex.py` (forex.pk open market), `markets.py` (yfinance).
- `config.yaml` everything tunable: brand (name/author/title/channel_link/cards/alert_cards/whatsapp_copy), briefs times,
  thresholds, feeds, Google queries, topics + topic_meta (sectors), watchlist (empty), commodities/regional, `swing:`.

## Fast loop (built 2026-11-10) — the fix for information delay
- Measured 2026-11-06: GitHub started the scheduled pipeline only every 55 min on average (35-82), not every 5.
- `python -m pipeline auto` (the workflow's default): inside `config.fast_loop` (Mon-Fri 08:30-18:45 PKT) it runs
  `runner.run_loop`: a light pass every 60 s (RSS feeds only, scstrade results/KSE-100 view/daily activity, PSX
  filings with an 8-page rotation + watchlist + top-10 + `watchers.results_due` = board meetings today/yesterday
  checked EVERY pass), and every 5th pass a full pass (SBP, PBS, global markets, Google News, FIPI, MPC). A due
  brief or MPC day forces full data. Each job stops after 100 min (`chunk_minutes`) or at the window end and
  writes `continue=true` to GITHUB_OUTPUT; the workflow then dispatches the next job (`actions: write`) unless a
  scheduled run is already queued in the concurrency group. Outside the window: one pass per scheduled run.
- Workflow: `timeout-minutes: 125`; python runs in the background and `.github/backup_state.sh` pushes the state
  to the `state` branch every 10 min; restore keeps the NEWER of cache vs branch (`_saved` stamp in state.json).
- **Always on since 2026-11-11** (GitHub's scheduler had degraded to 5-10 HOURS late for every workflow of this
  repo: Stock of the Day arrived at 04:00, the swing scan the next morning). `fast_loop.always_on: true`: the
  chain never stops; outside the window a full pass every `idle_seconds` (600). `runner.loop_wanted`,
  `set_continue(True/False)`. Hand-over step: `always() && !cancelled() && continue != 'false'`, waits 5 min
  after a failed job, skips if a run is already queued. So: cancel the running job by hand = chain stops (cron
  restarts it hours later); `fast_loop.enabled: false` = stops for good. Manual menu commands (brief x, test...)
  queue behind the current chunk and then hand back to `auto`. Menu option `loop --minutes 3` = quick
  hand-over test / chain starter.
- `runner._start_workflows` (config `start_workflows`): the loop dispatches swing.yml (17:40 Mon-Fri, Sunday 18:00
  weekly cards, Saturday 10:00 re-test) and stock.yml (18:00 + 20:00) on time through the GitHub API with the
  job's own GITHUB_TOKEN (env on the Run step; never logged), 90-minute grace, 3 attempts, flag `wf:...` per
  day. Their own crons stay as a backstop; each workflow is idempotent (last_scan / tries).
- Known risk: a job that is always open is a grey area of GitHub's Actions terms (free for public repos); if GitHub
  ever objects, set `fast_loop.enabled: false` and the old behaviour returns. Local test: `loop --minutes 3 --dry-run`.

## Research Lab (built 2026-11-11) — EXPERIMENT, test chat only
- Umer's idea: compile everything scstrade + other sources show about a stock, let the AI make a call, and TEST
  whether it beats simple rules. Top 5 KSE-100 weights: FFC, UBL, MEBL, ENGROH, OGDC (`lab.symbols`).
- `sources/scs_deep.py`: `snapshot(sym)` = SS_CompanySnapShot.aspx HTML, values in spans `ContentPlaceHolder1_lbl_<key>`
  (strip 24 chars; FIELDS map ~55 keys: price ranges, 1/3/6/12m returns, beta, free float, EPS ytd/last/annual,
  P/E, SCS EXPECTED P/E / growth / BV / ROE / dividend / sales, P/B, ROE/ROA, dividend yield, payout, EV/EBITDA,
  margins, current ratio, debt), EPS by year + by quarter from the highcharts arrays, insider + announcement
  tables. TRAP: SCS appends "at <today's date>" to old board-meeting notices; stripped, never used as a date.
  `technicals()` TA_TechnicalReport.aspx/resdata (MACD d/w, RSI, S1/S2/R1/R2, SMA50/100, 52w; 74 stocks);
  `signal(sym)` TA_TradingSignals.aspx/chart (index KSE100); `signal_record(sym)` TA_TradingSignalsHistory.aspx/grid
  (Buy->next Sell trades over 3 years: FFC 60% right, UBL 40, MEBL 55, ENGROH 38, OGDC 35 as of Nov 2026);
  `research(sym)` RE_Reports.aspx/chart (par, date1, date2); `opinions()` AnalystOpinionMain.aspx tables
  class sTable (sym - company / title / author + m/d/yyyy / text). Market valuation lists, stock comparison,
  heat map, MTS / Valuation Matrix PDFs exist but are not used yet.
- `lab.py`: `dossier()` = snapshot + technicals + SCS signal and its record + SCS reports + analyst notes +
  12-month prices and returns vs KSE-100 (scs price/index history) + volatility/volume + results history
  (earnings.company, NaN-safe) + board meetings + ex-dates + PSX filings + Google News 14 days
  (`lab.news_terms`) + ksealert broker titles + sector flows 4 weeks (flows.week) + news-pipeline market
  context (state branch). `call()` one Gemini request: view Outperform/Neutral/Underperform vs KSE-100 over
  20 sessions, confidence 1-5, headline, 3 thesis points, risks, catalysts, valuation/momentum/technical,
  change_view_if; every sentence passes analysis._checked against the dossier text; < 2 thesis -> no call.
- Scoring: calls in `state/lab/calls.json` (cache psx-lab-v1 + ENCRYPTED branch lab-data); `score()` = entry next
  session's OPEN, exit close after 5 and 20 sessions, minus KSE-100 over the same days; `scoreboard()` hit
  rates for the AI, SCS signal and 1-month momentum on the same dates, Outperform minus Underperform spread.
  Daily calls on the same stocks overlap: judge after ~3 months, not on a few weeks.
- `labcard.py` one-page card (two-pass height): call banner, 8 tiles, 12m price vs SMA50 vs KSE-100 rebased with
  S1/R1, quarterly EPS vs a year earlier, why / risks / coming up, signal strip, lab record line.
- Workflow `lab.yml` (dispatched by the loop at 18:20 Mon-Fri via start_workflows; backstop cron 18:30; manual
  lab / lab --force). Sends to secret TELEGRAM_RESEARCH_CHAT_ID, else the admin chat. Never the main channel.
  Local test without Gemini: build dossiers + placeholder call (cards render, scoring testable).

## Underdog method + fair value (built 2026-11-12) — Umer's way of buying small caps, tested
- Umer: big companies on fair value/fundamentals; underdogs on past season, history, all-time high and ASSET value
  (accumulate in a calculated zone, e.g. STCL below 8.5, then ride the volume when institutions/HNWIs arrive).
- Data: `data/history_long.csv.gz` (scstrade prices 2008-2026, 482 stocks, local only) and `data/bv.csv` (book
  value per share by fiscal-year label, 5 years, `scs_deep.book_values` = snapshot highcharts 'Book Value' series,
  categories latest first; latest label can be a part year). P/B point in time: BV of fiscal year Y counts from
  that year's latest results announcement (`underdog._pb`), skipped 2 years after a bonus/split (exf < 0.92).
- TESTED 2010-2026 vs similar stocks (scratch ud_test.py idea; underdog liquidity floor Rs 2m/day, Mid/Small/Micro):
  3-year price floor -2.2% over 60 sessions (t -3.4, 3/17 years +), floor + volume ignition -2.9%, deep below ATH at
  floor -1.1%, strong calendar month ~0%, season+floor no, below book alone mixed. Good results + up 3%: +4.5%; the
  same within 15% of floor +0.9% (floor adds nothing); **good results + up 3% + P/B <= 1.2: +11.3% (n 78, 2022-26,
  median +0.5%, 51% beat)**; good results + P/B <= 1.2: +5.1% (n 244, 4/5 years). => the underdog edge = ASSET
  BACKING + RESULTS TURN; floors, ATH discount, seasons are shown as information only.
- Fair value (`fairvalue.py`): COE = SBP policy rate + `fair_value.erp` (5) -> 17% now. EPV = last 4 quarters' EPS
  (from snapshot eps_quarters; SCS "expected" EPS annualised one-off quarters: refineries 6x) / COE = headline fair
  value (tested: big caps' most overvalued fifth -4.8% over 60 sessions all 4 years, small/mid 50%+ gap +4.8% all 5
  years 2022-26; but cheap P/E did not work before 2023 -> regime, say so). DDM only if payout >= 40%, g <= 8% and
  <= COE-6. NAV = book. Balance sheet per share: assets = BV / equity-to-assets (snapshot `ear`), liabilities =
  assets - BV, liab % assets, debt/equity, current/quick ratio, cash; flags skipped for banks/insurance/modarabas.
- Live (lab.yml, daily after the blue chips): `underdog.radar` scans ~380 snapshots (traded >= Rs 0.5m today, ~5 min),
  ranks fair-value gaps, lists liquid non-top-30 stocks at P/B <= 1.2 (`underdogcard.radar_card`), flags today's
  tested trigger (results in the last 2 sessions, earnings.assess GOOD, up 3%+, P/B <= 1.2; logged in calls.json
  `underdog` and scored at 5/20 sessions vs KSE-100), and a one-page `watch_card` per `lab.underdog.watch` (STCL):
  asset zone 0.8x-1.2x book (breaks below 0.9 x lower edge), assets vs liabilities tiles, 3-year floor, 52w/3y
  highs, ATH (adjusted), this/next month season, value traded vs 60-day, red flags (`underdog.trap` + balance
  sheet), next board meeting, the trigger. Blue-chip cards gain a "Fair value and balance sheet" tile panel and
  the AI dossier gets the fair value lines.

## Lab v2 (2026-11-12): send only when it matters, verified data, any stock on request
- Umer: "don't need everything in a day, give a call when the opportunity is there; self-sufficient, error free,
  any stock; underdog, fair value, assets vs liabilities 100% correct; most dependable fair value formula".
- SENDING (`lab.run`): calls for the 5 blue chips are made and LOGGED every trading day (scoring continues), but a
  card is sent only for `_bluechip_reasons`: first view, view changed, confidence rose to 4+, board meeting or
  ex-date within 5 sessions (once per event; state `calls.json` -> `sent`). Underdogs (`_underdog_reasons`, state
  `ud_state`): tested trigger, added to watch list, asset-zone state change (inside/above/below/broken), volume
  burst (3x + up 3%), new quarterly results. Friday (or --force): roundup text with all views + record + weekly
  radar card. Quiet day = nothing sent. Gemini busy -> `_call_retry` waits 30/60 s (free quota shared with news).
- ON REQUEST: lab.yml input `symbol` (e.g. STCL or STCL,LUCK) -> `lab --analyse X` -> AI view card + underdog card
  for any stock now, always sent, dated today (live prices), no market scan (`underdog.details_for`, ~20 s).
- CHECKS (`checks.py`, before anything is shown): snapshot price vs exchange close (1%, 5% in market hours),
  4 consecutive quarters, BV > 0, 0 < equity/assets <= 100, P/B vs SCS (rounding + intraday allowed),
  `trailing()`: TTM EPS from snapshot quarters + RESULTS ANNOUNCEMENTS (snapshot can be a quarter behind: STCL,
  TATM missed 1Q27), the 4 used quarters cross-checked (>10% apart = problem, 2-10% = note; older quarters differ
  where SCS restated for splits, LUCK/SYS ~80%, not checked), bonus issue in 12 months = problem. Book value
  brought up to date for missing quarters (`underdog.verify`: + EPS - dividend% x face value), labelled estimate
  (STCL 7.72 -> 6.10, P/B 1.17 -> 1.49: outside its asset zone). Stocks failing a check are not shown (logged).
- FAIR VALUE v2 (`fairvalue.compute(snap, coe, ttm, bv_hist)`): median of EPV (ttm/COE), residual income
  (BV x (ROE-g)/(COE-g), ROE = ttm/BV, g = ROE x retention capped 8% and COE-4) and DDM (payout >= 40%, last
  full-year DPS); range + "methods agree" (range <= 50% of fair). Screens/radar still rank by the tested EPV gap.
  Balance sheet at the last YEAR END (BV of the equity/assets period from book_values) so all figures share one
  date. Liquidation / net-net value NOT computed (no current assets / current liabilities in the data).
- SELF-TEST (`python -m pipeline selftest`, also run at the start of every Lab run; failure -> nothing sent +
  admin note): hand-computed fair value (EPV 58.82, RI 66.67, DDM 72, median 66.67, assets 120, liabilities 72),
  growth cap, quarter gaps, floor 324.9 on closes 1..1000, zone/break, season, ignition, trap flags, scoring
  (entry next open: +3.92% at 5 sessions), plus live source checks on FFC and OGDC.
- Delivery facts: main channel "News Feed" = Umer's (3 members, private); admin = his bot chat (confirmed).

## Daily stock scan + volume tests (2026-11-12) — Umer: "I expect some stocks daily", track volume / big investors
- VOLUME TESTED 2010-2026 vs similar stocks (scratch vol_test.py, liquid >= Rs 2m, Mid/Small/Micro): burst (3x value,
  up 3%) -1.3% over 60 sessions, 0/19 years (reliably negative); + near 3-month high -0.4%; quiet accumulation -0.7%;
  burst AFTER BAD RESULTS (last 90 days) -3.9%, 2/16 years = strong warning; burst + good results + breakout +1.5%
  (11/16, weak); burst + P/B <= 1.2 + good results +4.7% at 20 sessions (small sample). => volume is never shown alone.
- `scan.py` (in lab.run every trading day, SENT DAILY, first card; config lab.underdog.daily_scan): sections
  breakouts (results GOOD + up 3% today/yesterday, small/mid; + P/B <= 1.2 = breakout_backed), backed (radar's
  verified P/B <= 1.2 list with EPV gap >= 50% and GOOD results in the last 90 days; cyclicals with a loss-making
  5-year average marked), volume (burst + GOOD results + within 2% of the 60-session high), warnings (burst + BAD
  results), following (flags of the last 10 sessions: move since flag vs KSE-100, still within 5% of the high).
  Needs today's rows in state/prices.csv.gz: lab.yml restores the swing cache (state + data, read only) BEFORE
  the lab cache. `_last_result` judges on the QUARTER EPS vs the same quarter a year earlier (annual label = 4th
  quarter) and says so in the line. Flags logged in calls.json `scan_flags` / `calls_scan`, scored at 5/20.
- Main-channel unusual-volume card text now states the test result (no chasing). Topic fix: 'reserves' no longer
  matches oil/gas discoveries (OGDCL discovery was filed as forex reserves). lab.yml: failure alert to admin.
- Fair value adds NORMALISED EARNINGS (5-year average EPS / COE) only when the year is abnormal (losses now, or
  TTM outside 0.5-1.5x the average); RI only counted when g > 0 (else identical to EPV). STCL: losses now and on
  average (-0.11): no fair value at all, book value Rs 6.10 is the only anchor (said on the card).

## Scan research + buy/sell levels (2026-11-12) — Umer: "add all the Research Lab stuff to the daily stocks"
- Every daily-scan stock (up to `lab.underdog.research_max` 6, sections take turns: breakouts, backed, volume,
  warnings; not repeated within 5 sessions for the same reason) gets the full blue-chip card: dossier, AI view
  (logged in calls.json `calls_scan_ai`, scored at 5/20), fair value + balance sheet, technicals, chart, quarters.
  Kicker "Research Lab · daily scan"; text lines under "Full research on today's scan stocks". No AI -> NO_CALL card.
- `levels.py` on every Lab card: SETUP from three independent families, one vote each (results/scan section,
  value: P/B <= 1.2 with good results or fair value gap 30%+, AI view conf >= 3); scan warning = -2.
  BUY SIDE >= 3, LEANING BUY 1-2, MIXED 0, LEANING SELL, SELL SIDE <= -3. Technicals never vote (price patterns
  had no edge); they give the LEVELS: swing lows/highs of 5-120 sessions -> buy zone S1..S1x1.03, fails below
  (next support within 8%, else S1 x 0.95), targets R1/R2, reward to risk; sell side: sell zone R1x0.97..R1,
  support breaks below S1. `levels.technicals(px)` fills MACD/RSI/SMA for stocks SCS does not cover (74 only).
- `lab._history` now has high/low and `adjust_jumps` (a move beyond 10% / Rs 1 = bonus or split; BNL 10:1 Dec 2025).
  Quarter chart merges the verified quarters (snapshot lags). fairvalue.lines crashed for normalised-only fair
  values (no 'g'): fixed + self-test.

- Formula audit (2026-11-12): fair value, balance sheet, checks, underdog, earnings classes, price adjustment,
  P/E, scoring re-read and checked against live data (face value read from the snapshot: LUCK/SYS Rs 2, STCL 5).
  Fixed: weekly MACD used numpy 'W' weeks (Thursday-Wednesday) -> ISO weeks (`levels.weekly_closes`); annual
  result lines now show the fourth quarter (the basis of good/weak) then the full year (`earnings.eps_line`,
  also main-channel results posts). Self-test `levels_tests`: RSI 71.43 by hand, weeks, swing levels, setup
  votes, risk line 93.10, reward to risk, split adjustment, result wording. (Lab scoring now uses the KSE-100
  open of the entry day too: fixed 20 Nov 2026, see "Research Lab and data audit".)

## Fair value v3 (2026-11-13) — Umer: "FFC fair value seems inaccurate, maybe 540-545; adjust it (on principle)"
- Old: median(EPV no growth, RI, DDM on last year's DPS) at COE = policy 12 + 5 -> FFC Rs 444. Three flaws: a
  no-growth value averaged with growth values; DDM on a stale dividend (FY25 Rs 37); Gordon formulas fed THIS
  year's EPS instead of next year's; plus the overnight policy rate as the long-term rate.
- Now (`fairvalue.py` docstring): COE = 10-year PIB yield (`risk_free(sbp snap)`, 12.85% on 4 Nov 2026) + 5 = 17.85%;
  g = ROE x retention capped 8% / COE-4 (no switch at ROE = COE: the formula lowers value when ROE < COE);
  E1 = ttm x (1+g); main method RI = BV x (E1/BV - g)/(COE - g); DDM = E1 x payout/(COE - g) only if payout >= 40%
  and natural growth is not capped; normalised = 5-year average ROE x book / COE when ROE is outside 0.5-1.5x its
  average (ROE, so grown companies like UBL are not marked down); 5-year ROE a loss but ROE > COE now -> book value
  joins (refiners). EPV kept as "No-growth value" (tile when one method) and for the tested EPV-gap screens.
- Results 13 Nov: FFC 538 (price 570), UBL 465, OGDC 371, LUCK 393, MEBL 455, HUBC 261, POL 837, MARI 633,
  MCB 267, EFERT 167, SYS 46 (growth stocks above 8% are a known limit of a one-stage model). 13 hand-worked tests.

## Lab v3 (2026-11-13): growth stage, pre-open report, record, polish
- Fair value growth stage (`fairvalue._ri_two_stage`, `history()`): when fundable growth (ROE x retention) AND the
  STEADY 5-year EPS growth (no 3x jump, no unadjusted split = EPS and book fell together, rising 3+ of 5 years)
  are both >= 12% and ROE > COE: growth starts at the lower (max 25%) and fades linearly to g (<= 8%) over 5 years.
  MEBL 455 -> 543, LUCK 393 -> 471; FFC (11.7% fundable) stays 538. Boom (3x jump in a year, SAZEW): 5-year average
  EPS joins + flag "upper bound". MARI's annual EPS is NOT split-restated by SCS (2023 420 -> 2024 64): caught.
  SYS stays expensive on purpose: ROE 17% < COE and EPS grew ~11%/yr; the market prices growth it has not shown.
- PRE-OPEN (Umer chose evening + morning): `lab --morning` (lab.yml menu; loop dispatches 08:40 Mon-Fri, grace 40,
  no cron backstop: a late pre-open message is worse than none). Reads `calls.json` -> `report` (saved by the
  evening run: every blue-chip view + every scan-research stock with setup, zones, risk, targets, close, fair) and
  adds what is new since the close: PSX filings dated after the session, Google News 1 day (ticker or both core
  name words in the title), board meeting today, ex-date today/tomorrow. One card (`underdogcard.preopen_card`)
  + text; no AI, nothing re-valued; `morning_sent` = once a day.
- `lab.chunks()`: Telegram refuses > 4096 chars; every Lab message is split at blank lines (was a silent loss risk).
- `lab.scan_record()`: the scan's own record (r20, else r5) by section on the scan card + text; open scan flags are
  scored BEFORE the card is drawn. Scan lines show the tested number ("tested +5.1%"). Stock cards end with a
  data-check line (passed / problem + notes like book value updated).

## Intraday data fix (2026-11-13) — scstrade's all-stock table is NOT live
- Found from the intraday archive: MS_DailyActivity (daily_activity) changes ONCE a day, ~16:13-16:26 PKT; from
  then until the next afternoon it shows that session. So during market hours it is YESTERDAY. Victims: the
  10:30 "unusual volume" card on 12 Nov (11 Nov volumes), big moves of non-KSE-100 stocks, the results post's
  "stock x% so far today", opening/midday breadth and volume leaders, and the intraday recorder (stored nothing).
- Fix: `scs.activity_is_today(act, view)` (KSE-100 movers: table price == live CurrentPrice?) and
  `scs.live_activity(view)` -> (rows, full): full table once today's, else KSE-100 rows from the LIVE index view
  (price, change; volume None). unusual_volume now runs 15:30-18:00 only on the full table ("Unusual volume
  today"); stock_moves adds mid/small caps only when full; briefs show KSE-100 breadth and no volume figures until
  full; recorder stores live KSE-100 prices every pass. `kse100_view_cached()` 30 s memo.
- Live price for EVERY stock: PSX screener (`psx.screener()`, dps.psx.com.pk/screener, 754 stocks, price + change %,
  no volume). dps market-watch / timeseries URLs now 404. `runner._screener_probe` (11:00-13:00 once a trading
  day) compares it with the live view and stores snap `screener_probe` [{compared, same_as_live,
  same_as_prev_close}] in the public state branch: if same_as_live ~ compared, use it for live mid/small moves.
- Early-edge study (scratch early.py, 2012-2026, mid/small/micro, Rs 2m+/day, vs same-tier liquid stocks):
  live rule GOOD + up 3%: reaction day +6.2%, next-open gap +2.1%, from reaction close +8.1% vs next open +5.7%
  over 60 sessions; but 47% are locked at the upper limit (cannot buy that day). Not locked: gap +0.6%,
  close->60 +6.6 vs open->60 +5.8. GOOD stocks drift +2.7% in the 10 sessions BEFORE results. Previous result
  GOOD -> next GOOD 41% (base 23%); previous BAD -> next BAD 36%. Buying 5 sessions before results after a GOOD
  quarter: +1.0% avg to the reaction close, 15/15 years positive, halves +0.55/+1.20, but median -0.1%, 49% beat
  -> under the 0.75% cost bar, information only.

## Level alerts (built 2026-11-13) — private, bot chat, during the session
- `levelwatch.py`, called by the runner every pass (`level alerts`), weekdays 09:32-16:35, only when >= 20 KSE-100
  stocks are moving (holidays / pre-open skipped). Levels = `report` in state/lab/calls.json (evening Lab run);
  pipeline.yml restores the Lab cache READ ONLY (step "Research Lab levels"; never saved by this workflow).
- Events, once per stock per report (`state.data["level_alerts"]`, 10 days): buy side in_zone, failed (below the
  fails-below line), target1, target2; sell side sell_zone, broke (below support). One message per pass.
- Prices: KSE-100 live from the index view; other stocks from `psx.screener()` (memo 180 s) ONLY when
  `screener_live()` agrees with the live view at that moment; else KSE-100 only (said in the message).
- Config `level_alerts.enabled`. Tests: selftest levels_tests (7 events + screener check); scratch sim.py
  simulates a day (09:20 nothing, zone, sell zone, target 1, failed, target 2, broke).

## Technical analyst (built 2026-11-13) — `ta.py`, chart reading like a professional, tested
- Umer asked for a system that reads charts like an elite technical analyst. Researched what they check
  (Weinstein stages, Minervini trend template + VCP, O'Neil/Morales pocket pivots + distribution days, Wyckoff
  springs/upthrusts, RS line) and turned each into formulas (`ta.features`, docstring). Order book: not free on PSX.
- TESTED 2012-2026 (scratch ta_test.py, liquid Rs 2m+, next open, vs same-tier, after costs, both halves): on their
  own NO edge (stage 2 entry +0.9% median -5.5%, VCP 110 cases split halves, pocket pivot / accumulation +0.8-0.9%
  weak, RS leads ~0, upthrust and distribution not negative). RELIABLE WARNINGS: stage 4 entry -1.1%/60 (large
  -1.6%), Wyckoff spring -1.5%/20 (0/15 years). AS A RESULTS FILTER (results_momentum events, n 371, +4.1%):
  stage 2 +8.1% (halves +4.5/+12.7), RS top 30% +6.5% (9/12 yrs), above 200-day +5.0%; RS bottom half -0.3%,
  below 200-day +0.1%. => the chart confirms or cancels results; numbers in `ta.TESTED`.
- Live: `ta.rs_ranks()` (RS rank of every liquid stock from state/prices.csv.gz, once per Lab run, shared["rs"]),
  `ta.read(px, idx, rs)` per stock in `lab.dossier` -> d["chart"]; `ta.lines` (facts) go into the AI dossier with the
  evidence and onto every Lab card ("Chart read" panel); `ta.verdicts` = only tested votes in `levels.setup`
  (+1 confirm / -1 cancel when results are good or the stock is in a positive scan section; -1 stage 4; -1 spring).
  Self-test: verdict logic + a synthetic uptrend read as stage 2.

## Patterns + Stock of the Day upgrade (2026-11-13) — `patterns.py`, `note._tech_page`, `lab.note_analysis`
- Umer: "advanced analysis, 10-year technical analyst, deep mathematics, every pattern"; and the daily research
  (Stock of the Day AND the daily scan) on the improved engine. He chose to show EVERYTHING publicly (setup label,
  buy zone, targets, fair value) after being told about SECP research-analyst rules; disclosure text updated.
- `patterns.py`: zigzag pivots (confirmed when price moves thr = 2.5 x 20-day vol x sqrt5, clipped 5-15%; point in
  time), double bottom/top, (inverse) head and shoulders, ascending/descending triangles, bull flag, cup and handle,
  RSI divergences, Bollinger squeeze, Fibonacci bounce; maths: volume at price (POC, value area), regression
  channel (slope, R2, z), Fibonacci levels, Hurst, beta/correlation, volatility, max drawdown. `read(px, idx)`:
  completed in last 15 sessions + forming (with the line to watch).
- TESTED 2012-2026 (scratch pat_test.py): bullish patterns alone no edge (double bottom ~0, inv H&S +0.9 weak,
  asc triangle -1.4, cup -0.5); WARNINGS: head and shoulders top -3.8%/60 (2/12 yrs), bullish RSI divergence
  -1.4%/20 (2/15), bull flag outside stage 2 -1.8%/20, squeeze outside stage 2 -1.0%/20, Fibonacci bounce -1.3%/20;
  squeeze inside stage 2 +1.3%/20 (promising, info only). `patterns.verdicts`: one -1 vote max (in levels.setup).
- Lab cards: "Patterns and price mathematics" panel; AI dossier gets pattern lines + evidence.
- Stock of the Day: `lab.note_analysis(sym, cfg)` (dossier without AI, fair value with the 10-year PIB from SBP if no
  state, setup, chart, patterns, 460 sessions of prices) -> d["ta"]; note page 3 "Technical analysis and valuation"
  (chart with 50/150/200-day, support/resistance/fails-below, pattern line, Fibonacci, volume at price; setup table;
  fair value table; chart read; patterns; evidence). Pages: summary, financials, technical, business (if the annual
  report was read; disclosures on the last page). Caption adds the setup and model fair value lines.

## Decision support (built 2026-11-13) — `analogs.py`, `pipeline/analog_stats.json`
- Umer chose: similar past cases + market regime + position sizing. Built by scratch analog_test.py (2012-2026,
  liquid Rs 2m+, one observation per stock per week, 122k stock-weeks, 443 stocks; outcome = 60-session return vs
  same-size liquid stocks, before costs). Profile = result class (latest within 90 days, strictly before the day),
  chart (stage 2 / 4 / other), RS (top 30% / middle / bottom half), P/B (<=1.2 / 1.2-3 / >3 / unknown; book values
  only ~5 years), size, regime. Six back-off levels stored in analog_stats.json (67 KB, committed); live `lookup`
  takes the most specific profile with >= 150 cases, 30 stocks and 5 years.
- Findings: good result + stage 2 + RS top 30% +3.4% avg (median -0.3%, 49% beat, 13/15 yrs); ordinary stock 0.0%
  (sanity); weak result + stage 4 + weak RS -2.4% (3/15 yrs). Results rule by regime: up-trend +5.1% (256), mixed
  +1.1% (64), down +2.7% (54); breadth 50%+ +5.1% vs +1.8%. Sizing (portfolio 2013-2026, 10 slots): equal 18.2%/yr,
  worst fall -35.7%, Sharpe 1.00; vol-scaled 18.0/-35.7/1.03; half in down markets 16.8/-35.7/1.03; both 17.4/-35.7/1.10
  -> no adjustment reduced the worst fall: size = plain risk rule (1% risk / distance to fails-below, 2-10%).
  `portfolio.simulate(..., size_fn)` added for this.
- Live: `ta.universe()` (RS, size tier, breadth, cached per run), shared["regime"] = `analogs.regime(idx)`; `lab.dossier`
  -> d["analog"] (+ lines in the AI dossier), `lab._size(d)` after every setup; panel "Similar past cases, market and
  size" on every Lab card; Stock of the Day technical page section. Display only: no vote (its features already vote).

## Improvements batch (2026-11-13 midday) — from the review list
- FAST RESULTS (`quickresults.py`): in `watchers.psx_filings`, a fresh results filing (RESULTS_FILING) is downloaded
  (GIF/PNG -> PNG via PIL, or PDF), read by Gemini (`analysis.call_parts`, inline_data) into period / EPS / last
  year / quarter / profit / payout; `check()` rejects: no EPS, unknown period, |EPS| > 2000, EPS vs profit sign,
  last-year EPS != scstrade history (3%). Sent PRIVATELY ("Results just filed", Alert kind fastresults, admin) with
  the tested rule; state `fast_results` (10 days). Config `fast_results.enabled`.
- SWING: `_chart_check` tags results ideas (results_momentum / results_reaction / earn_accel) confirm / weak / neutral
  from ta.features (tested: strong +6.5-8.1%, weak ~0%); weak ideas take no plan slot, all stay logged and tracked.
- NEWS: `editor.corroborate` = untrusted source with score >= 9 -> Google News 2 days for the same story from a
  trusted outlet (word overlap >= 50%, numbers shared); found -> the trusted article replaces it (max 6 searches/h).
  Petrol / diesel price-change headlines are dropped (the official PSO fuel card covers each change once).
- BOT CHAT: raw headlines collected in `state.data["admin_feed"]` and sent as one "Headlines" digest every
  `raw_news_admin_digest_minutes` (120) or at 25 items; the rest flushed after 22:00 (`runner._flush_admin_feed`).
- SCORING: `levelwatch` logs every alert in `state.data["level_log"]` (price); `lab.level_record(idx)` scores them at
  5 sessions vs KSE-100 (read-only pipeline state in lab.yml) and appends to the scan record line.
- RESULTS WEEK (Sunday card): note with how many companies had a strong / weak last result + the repeat odds
  (strong -> strong 41% vs 23%; weak -> weak 36%).
- REALITY CHECK: `watchers.log_price` on big moves and level alerts; `watchers.reality_check` once after 16:00 when the
  all-stock table is today's: every logged price must lie in the day's low-high (0.3% leeway); one admin message.
- Gemini: `_backups()` = configured backup if listed, else other text flash models ('-latest' and lite first), up to 3;
  a model answering 404 goes into `_DEAD` for the run (13 Nov: 2.5-flash-lite 404'd although configured); the
  daily health line lists the backups. Stock of the Day previews send every page.

## First live day of the new Lab (13 Nov 2026) — lessons
- Nothing new arrived overnight: every new Lab feature was pushed AFTER the 12 Nov 18:20 run, whose old code saved no
  `report`, so the 08:40 pre-open ("morning: no evening report") and level alerts had nothing. Manual run #12
  (lab --force, 10:50) sent 12 cards at 11:11 and saved the report; morning() now always says why it is empty.
- Run #12 log: `gemini-2.5-flash-lite` -> HTTP 404 on this key (every fallback failed) and from 10:59 the main model
  hit its per-minute limit (RetryError) -> most scan stocks without an AI view. Fixed: `analysis._backup_model`
  picks the configured backup only if `_available_models()` lists it, else the newest other text flash (lite first);
  research calls paced 12 s apart (`_LAST_RESEARCH`). Self-test sets `_AVAILABLE` itself (never the live list).
- Same log: 52 stocks rejected in market hours because `checks.basic` compared the live snapshot with YESTERDAY's
  close (stale all-stock table) at 5%: in market hours the tolerance is now the day's price band (10.5% / Rs 1.05).

## R&D fixes (2026-11-14) — from 3 days of live state (news_log, posted, street, snap, events)
- CPI: PBS posted the October 2026 review as a PDF (was .docx) -> `pbs.cpi_details` read nothing for 12 days, snap
  stayed September. Now docx, else PDF (`_pdf_text`, pypdf) + `tidy_text` (PDF word breaks: "month -on- month",
  "a n", "in crease", "1. 5%"); MoM must be in the SAME paragraph (old regex took the next item's figure);
  range check. `watchers.pbs_releases`: `behind` = newest release not in snap (snap["post"] = url) -> catch-up read
  every 15 min (`_PBS_TRIED`); fresh release unreadable -> one admin note; `_cpi_consistent` (new prev_yoy must
  equal our last month within 0.15pp) else admin "data check", nothing posted; old release caught up -> snap/hist
  updated, Street View scored, admin note only (flag `cpi_post:<month>` = once). October: 9.6% (prev 10.3).
- Street View: had captured India/Thai/Singapore/Norway CPI ("Reuters poll") and an SBP DECISION as forecasts.
  Now `_about_pakistan` (foreign country in the title without a Pakistan word = out; international sources need a
  Pakistan word), `_is_forecast` (forecast verb in the SAME sentence, not "below/above forecast"), one-off clean
  (`clean_v2`), scoring only counts calls made BEFORE the release (`_score(until=)`).
- Filings: material information + results -> own card at once ("Material information on PSX" / "Results filed on
  PSX"); everything else (83 of 116 logged were insider disclosures) -> ONE "Company filings today" card at
  `psx_filings_roundup` 17:30 Mon-Fri (insider dealings grouped in one line; or at `psx_filings_roundup_max` 40).
  Was 10-19 single-filing cards a day (half of all channel posts). `_filings_alert`, `_urgent_filing`.
- News + AI: an item over the per-pass AI budget (`ai.max_per_run` 6) was dropped untried as "AI unavailable"
  (13 Nov: NEPRA industrial rates, SBP Rs 500bn profit). Now it waits for the next pass (`ai_retry`), up to 5
  tries in 60 min (also for 429/5xx errors).
- Corroboration: `editor.corroborate_queries` = names + amounts (+Pakistan) and the 4 most specific words (old
  6-word AND query found 0 of 8 real cases; new finds 4: ADB $500m, weekly SPI, World Bank debt, IMF auto policy).
  The Saudi $3bn rollover (12 Nov) and China/Kuwait rollover (13 Nov) had NO trusted coverage at all: correct to hold.
- Live prices for every stock: `psx.live_screener(view)` (one shared copy, 180 s, used only while
  `psx.screener_live` agrees with the KSE-100 view; levelwatch uses it too) and `scs.live_activity(view, wide=True)`
  (adds screener rows, `screener: True`, no volume). Used by stock_moves (mid/small caps DURING the session now),
  results posts' "x% today" and filing card prices. Briefs keep KSE-100-only breadth (wide=False).
  Mid/small moves in session are batched (`moves_pending`, `big_moves_batch_minutes` 45 or 6 stocks); KSE-100 /
  watchlist moves go at once and take the waiting ones along.
- Regulators (`official.py` watchers `nepra`, `ogra`, hourly): NEPRA home page tables (date | text | PDF) filtered
  by `_NEPRA_KEEP` / `_NEPRA_DROP` (tariffs, FCA, quarterly adjustments, SRO notifications, hearings marked "not yet
  decided"; no jobs, licences, show-cause, drafts), last 4 days; OGRA download lists (RLNG, LPG, consumer gas).
  OGRA PDFs are scanned images: cards show the published title + link only, never a number. First run silent.

## System review fixes (2026-11-13) — evidence: 100 runs, state, 59 editor decisions, 60 channel posts
- Stock of the Day was published at 01:00-03:00 (11-13 Nov): stock.yml's backstop cron fires hours late, after
  midnight = a new day. `sotd.run` now refuses a SCHEDULED run (GITHUB_EVENT_NAME=schedule) outside 17:30-23:00;
  the loop's 18:00 / 20:00 dispatch and manual runs are unaffected.
- Results filings ("Financial Results for the ...", `watchers.RESULTS_FILING`) skip the 30-minute filings batch.
- Filing cards price from `scs.live_activity` (the all-stock table is yesterday's during the session).
- Gemini: `analysis.models_for(cfg, research)` + `_call(..., research=)`: news = ai.model then ai.fallback_model
  (gemini-2.5-flash-lite); Research Lab + annual-report reader = ai.research_model (flash-lite) then the main model,
  so they no longer use the news quota (12 Nov: two news items fell back to "AI unavailable"). 429 / 5xx / 404 /
  time-out -> next model; counts once against ai.daily_limit.
- Open from the review (not built): read results from the PSX filing image with Gemini vision (fastest results),
  chart filter on swing results signals, score level alerts, "strong quarters repeat" (41% vs 23%) in the results
  week card, monthly Lab auto switch-off, corroborate untrusted-source news (missed: Saudi $3bn rollover 12 Nov),
  one petrol post a day, bot-chat digest (~200-300 msgs/day), 17:00 reality check of posted numbers, audience.

## Fixes 2026-11-18 (from live runs 14-18 Nov)
- Stock of the Day failed 16 + 17 Nov (both 18:00 and 20:00) and Umer's FABL preview on 18 Nov: `prices.meta` asked PSX
  for ~485 company pages 8 at a time every run; PSX answered 429 (Too Many Requests), ~90% failed, failed pages were
  never stamped so every run repeated the burst, and the block then broke `index_members` / `profile`. Now max 60
  oldest pages per run, 2 at a time, stops after 6 refusals in a row (`tried` stamp, never-seen first).
  `sotd.members()` keeps the last good KMI-30 / KSE-100 list in state/sotd (45 days) when PSX does not answer;
  no list at all -> admin note instead of a crash; profile retried once after 45 s.
- Level alerts fired "in buy zone" for all 5 blue chips at 09:32 every morning (they CLOSED in their zones):
  `levelwatch.fresh_events` = only levels reached since the report's close (self-test covers it).
- Editor `official_covered`: news that repeats a figure our official cards post is kept for admin while that reader
  is healthy (fails < 8): petrol/diesel price moves (wider words: down, drop, Rs 328...; fuel sales / imports /
  subsidy / levy stay news), current account and remittance figures (forecasts stay news). Was: "Petrol Down 11th
  Day in a Row" and the current account $39m news posted next to the official cards.
- Wording: `common.count()` -> "1 stock moving sharply" (was "1 stock(s)").

## System review 2026-11-20 (Umer: "analyze the system, improve, add beneficial things")
- WORST BUG: on Thu 13 and Thu 19 Nov the 17:15 closing album was replaced by a "PSX closed today (public
  holiday)" text on the main channel (log: briefs=['close'], no "album ... sent"). Cause: `record_close` at 16:50
  read scstrade's index TABLE, which was still yesterday's -> kse_session_date / kse_last_close a day behind ->
  holiday notice; and the NEXT day the view's PreIndex != the stale close, so opening bell, midday, KSE-100 alerts,
  stock moves and the intraday chart were all skipped as a "holiday" (16 Nov and 20 Nov). Fix (`watchers`):
  `official_closes()` (scstrade index HISTORY, memo 1 h), `prev_session_close`, `view_session(view)` = 'today' /
  'previous' / None (reference = last official close before today, own record as fallback), `sync_closes` fills
  gaps (13 and 19 Nov were missing), `record_close` takes the close from the LIVE view and stores volumes only once
  the all-stock table is today's (`volrec:` flag; unusual-volume history skips duplicated stale days). Close,
  opening, midday briefs and levelwatch use `view_session`; close waits (no notice) when it cannot tell.
- Fake "12 stocks moving sharply" card at 09:15 every weekday: PRE-OPEN order prices (19 Nov 09:15 UBL 429 vs
  429.97 close, index flat until 09:32; Friday the index moves from 09:16). `trading_started(now, view)` = past the
  open (Mon-Thu 09:30, Fri 09:15) AND the index moved; kse_moves (stock moves, intraday recording) and level alerts
  wait for it.
- Every result went out twice (bare "Results filed on PSX" card, then the scstrade results card with EPS vs last
  year 2-30 min later: AGIC, MWMP, GLOT). Now a results filing waits `results_filing_wait_minutes` (10) and is
  dropped when `corporate_results` posted that company (`state.results_posted`, 3 days). Fast AI-read numbers still
  go privately at once.
- `silent_hours` ["23:00","07:00"]: posts arrive without a notification sound (`Sender.quiet` ->
  disable_notification); breaking items (priority/score 10) stay loud. The daily fuel card came at 01:00-02:00.
- Owner commands (`commands.py`): Umer's private bot chat (TELEGRAM_ADMIN_CHAT_ID only; others ignored, nothing
  logged): a ticker "STCL" or "/analyse STCL,LUCK" -> dispatches lab.yml with the symbol (Lab card in 3-6 min),
  "/note FABL" -> stock.yml `sotd --preview`, "/levels" -> last night's Lab levels with live prices, "/status",
  "/help". getUpdates each pass (offset in state `tg_offset`, messages older than 30 min ignored); between passes
  the loop long-polls (`commands.wait`) so a command is answered within seconds. Limit `commands.max_per_day` 12.
- Self-audit (`audit.py`) at the end of the 23:45 report: loop gaps (passes vs ~690 weekday / 143 weekend),
  workflow starts given up (`wfgaveup:` flag), holiday notice on a traded day (`holiday_notice:` flag), daily
  briefs missing, close not recorded / differs from official, intraday line < 120 points, 3+ news items without AI.
- News speed: news_log rows carry `pub` (publication time); the daily report shows the median delay of posts.
- Lab: a call whose AI headline failed the number check but whose reasons passed is kept with a plain headline
  (OGDC dropped twice on 19 Nov). `ai.fallback_model` -> gemini-flash-lite-latest (2.5-flash-lite 404s on this key).
- Healthy in the review: all runs green 13-19 Nov, ~690 passes per weekday, AI 15 requests/day of 200, no
  component errors, level alerts correct since the 18 Nov fix, SOTD on time (PAKT 19 Nov 18:03).

## Research Lab and data audit 2026-11-20 (Umer: "check each factor, every number authentic and accurate")
- EPS PARSER (`earnings._num`): scstrade appends notes to EPS ('12.23 Restated', '-0.75 (Restated)', '0.14
  Consolidated', '41.98 un', 'B-53.87 D- 31.07', typos 'Restaed', '-0..11'); 2,321 of 43,036 values (248 companies)
  used to be read as missing, so many results had no year-ago figure (FFC 1Q26, HY26). Rows keep `restated`.
- SPLITS / BONUS (`earnings.share_events`, applied in `earnings.company` = every live consumer: results posts,
  scan, Lab, SOTD): a price move beyond the daily limit that does not reverse in 10 sessions = ex-date; factor
  snapped to the exact ratio (1/2, 1/2.5, 1/3, 1/4, 1/5, 1/10 or 100/(100+bonus%)); rows announced before it (not
  marked restated) are scaled. LUCK HY26 read -79% (vs pre-split 73.17), now +1.3%. SYS 2025 and BNL 2025 found.
  NOT applied to the bulk backtest data (`fetch_all`): split years there can still look like big drops.
- `earnings.change_word`: sign changes in words ("turned to a loss", "back to profit", "loss narrowed/widened"),
  never "-1300%". Used by results lines, scan, Lab dossier, card chart.
- QUARTERS (`checks.pick_quarter`): announced figure when within 15% of the snapshot (company's own, restated),
  snapshot when far apart (split-adjusted). FFC 2025 Q3 16.63 snapshot vs 17.24 announced: card said +19% while
  the results post said +14%. `trailing()` returns `all_quarters` (card chart and AI dossier use the same set).
- ONE-OFF QUARTER (`checks.oneoff`): a trailing quarter 2x+ the median of the other three, not the latest, and
  not seasonal (same quarter a year earlier also 1.6x+ its year) -> fair value uses the typical level and the
  card shows the range with and without it (`fv.fair_reported`). OGDC FY26 Q4 29.55: 157 to 371.
- VOTES (`levels.setup`) only where tested: P/B <= 1.2 + good results and the EPV gap >= 50% vote for mid / small
  caps only (`tier`, else market cap < Rs 150bn); the model fair value never votes (info line). Buy zone capped
  below target 1. Asset zone line only for non-large caps. PAKT's published SOTD "Leaning Sell" came from the
  untested fair value vote.
- ZERO GROWTH (`fairvalue.g_zero_why`): payout >= 99% or unknown and ROE > COE -> growth 0 -> the value is a FLOOR,
  said on the cards and the note (PAKT payout 128%: 779 vs price 1,511). Known model choice, unchanged: with ROE
  below COE the growth assumption LOWERS the value (OGDC one-off-adjusted ROE 11% -> 157 rather than 231).
- CARD CONSISTENCY (labcard / underdogcard): probe canvas 9000 px (long cards were cut off under the footer),
  52-week high from intraday highs everywhere, P/B on the checked book value, our 1-year beta everywhere,
  EV/EBITDA negative -> n/a, "beat it by / lagged by x%", trailing P/E tile (checked EPS), last session's date
  instead of "today" at night, year-end book value in the year-end panel, basis "group (consolidated) figures"
  (scstrade uses consolidated where a company has subsidiaries; PSX's page is standalone: ENGROH 46.20 vs 0.21),
  required-return source on the card (`fairvalue.rf_source`), PSX cross-check of the quarters (`lab.psx_check`,
  standalone names only). On-request Lab dated by `watchers.view_session`. Lab fetches SBP's 10-year PIB itself
  when the state lacks it.
- SCORING like for like: Lab calls' KSE-100 leg from the index OPEN of the entry day (`lab._IDX_OPEN`, scstrade
  index history has opens); calls scored the old way re-scored once (`sv` = 2). Level alerts store `kse` at the
  moment they fire.
- SOURCES: PSX added "Face Value" to the equity box -> shares / free float stopped parsing (meta kept old values,
  SOTD showed blanks). `psx.equity()` reads label/value pairs, incl. `face_value` (stored in meta) -> payouts card
  shows "Dividend Rs 5.00 (3.3%)". The News feed /rss/1/8 had been stuck on 29 May 2026 -> /rss/1/4 (business,
  mostly world, pk false). `news.FEED_STATS` -> state `feeds` -> self-audit warns after 5 days without a new story.
- Self-test mutes its own log lines (made-up data looked like real events in the public log).
- Not done (needs the scratch scripts): rebuild `analog_stats.json` and the backtests with the new parser.
- TWO FAIR VALUES (Umer chose "show both models", 20 Nov 2026): `fairvalue._ri_fade` = residual income with ROE
  moving in a straight line from ROE1 to COE over `FADE_YEARS` (10), book on the same growth path; from the normal
  ROE in an abnormal year. `fv.fade`, `fv.fade_upside`. Cards: tiles "If returns stay (x%)" / "If returns fade
  (y%)" + "How to read the fair value" line; note page 3 rows "Returns stay" / "Returns fade (10 years)"; levels
  info line names both; neither votes. 20 Nov: FFC 538 / 323, MEBL 544 / 292, OGDC 157 / 290, PPL 177 / 253,
  PAKT 779 / 521, MCB 267 / 266. "Floor" wording removed (the fade value can sit below the no-growth value).
- Live check Fri 20 Nov on the new code: opening, midday and closing cards all sent, close 177,382.57 recorded
  from the live view, no holiday notice, 442 intraday points, all feeds fresh. BUT 09:17 posted Thursday's 13 big
  movers again: in the first minutes the view's stock rows still show the previous session and 'agreed' with the
  stale table. Fixed: `scs.activity_is_today` is False before 16:00 on weekdays; `stock_moves` drops any quote
  showing exactly yesterday's close and move (self-test replays the 09:17 case).

## Portfolio review (built 2026-11-22) - `pipeline/pf/`, private, on request
- Umer: "complete all-in-one portfolio analysis, professional industry-grade formulas, test on all financial rules,
  past and future bad times". Research notes and every method + source: `docs/portfolio-review.md`.
- Use: bot chat `/portfolio` + one holding per line (`FFC 500 @ 450`, `MEBL 800`, `OGDC 20%`, `FFC Rs 250000`,
  `cash 100000`; shares, percentages OR rupees, not mixed), or send the broker's CSV / Excel (symbol + quantity
  columns, cost optional; `holdings.from_table`). `/portfolio` alone = the last one again. lab.yml input
  `portfolio`: `enc:<...>` (from the bot), `saved`, `sample` (made-up 7-stock example). Local:
  `python -m pipeline portfolio --file x.csv --dry-run` -> out/portfolio (8 PNG + PDF + summary.txt).
- PRIVACY: commands.py checks the holdings, ENCRYPTS them (`pf.encrypt`, openssl AES-256 PBKDF2, key = bot token)
  and dispatches lab.yml; lab.yml prints step env in its public log, so plain holdings are refused. The last
  portfolio is saved encrypted in state/lab/portfolio.enc (Lab cache + encrypted lab-data branch). `_Mask` log
  filter replaces every holding symbol with *** during a review. Report goes to the admin chat only.
- Data (`pf/data.py`, ~5 requests a stock, ~2.5 min for 7 stocks): scstrade prices since 2008 per holding (two
  chunks; 5000-row limit), KSE-100 index since 2008 (`clean_index` drops weekend rows and one-day spikes: 7 Jan
  2024 Sunday 78,824), payouts with ex-dates (`bm_bc_exp`) -> `split_series`: TOTAL return (prices.adjust 'ac')
  and PRICE return (dividend factors matched to announced DPS = div% x face value removed; unmatched >= 0.95 =
  dividend). The KSE-100 is a total return index: it is compared with the TOTAL return (corrected 26 Dec 2026). Risk-free = SBP policy rate in
  force each day (`POLICY` table 2007-2026 + state snap sbp.policy_rate; 26 Oct 2026 hike to 12%). Macro factors
  USD/PKR + Brent from yfinance (monthly). KMI All Share members (psx.index_members KMIALLSHR), tier
  (ta.universe), KSE-100 weights (IndexWeightCur).
- Engine (`pf/engine.py`): today's holdings at today's weights, rebalanced daily, from the youngest holding's
  listing. Windows 1y/3y/5y/all; calendar years. Formulas in `pf/metrics.py` (docstring lists sources): CAGR,
  vol, Sharpe/Sortino/Calmar/Ulcer/Martin/Omega, CAPM beta/Jensen alpha/Treynor/TE/IR, Morningstar capture +
  batting, VaR hist/normal/Cornish-Fisher/EWMA 0.94, ES, Kupiec + Basel zone, Euler risk contributions,
  Ledoit-Wolf 2003 constant-correlation shrinkage, diversification ratio, Meucci ENB, HHI, active share, Blume beta.
  Stress (`pf/stress.py`): KSE-100 falls >= 15% + NAMED (COVID, 2021-23 slide inside longer falls), buy-and-hold
  from the top with beta proxies for unlisted stocks (coverage shown), worst days, SBP cycles (>= 3 points),
  monthly 3-factor regression + correlated shocks (conditional expectation), Monte Carlo stationary bootstrap
  10,000 paths (normal = re-centred on CAPM rf 10y PIB + beta x 5%; crisis = bear-market days only).
  Fundamentals (`pf/fund.py`, underdog.verify): P/E (checked TTM), P/B, yield, ROE, debt, both fair values,
  harmonic portfolio P/E, dividend income after 15% WHT, CGT 15%. Rules (`pf/rules.py`, 13 checks with sources:
  SECP fund limits 10%/15% stock, 30%/35% sector, UCITS 5/10/40, >= 15 stocks, eff. N >= 10, risk share <= 20%,
  illiquid <= 15% (SEC 22e-4), vol <= 1.25x, VaR backtest, crisis loss <= 1.2x, corr > 0.8, quality, Shariah).
  Alternatives (`pf/optimize.py`, scipy): equal weight, min variance, ERC (Spinu), max diversification.
- Report (`pf/report.py`, note.Page with header 'PORTFOLIO REVIEW | PRIVATE'): 1 summary + findings + rule check +
  growth chart; 2 holdings/sectors/concentration/liquidity/calendar years; 3 statistics table + drawdown chart;
  4 VaR table + risk vs weight + diversification + correlation heatmap; 5 history stress; 6 scenarios + factor
  sensitivities + Monte Carlo fan; 7 fundamentals/income/tax/bond yield/events/Lab levels; 8 rule book with
  numbered sources, alternatives, methods, disclosure. note.wrap now measures each word once (cached): pages
  render in ~2 s instead of ~25 s (Stock of the Day benefits too).
- Self-test `portfolio_tests` (in every Lab run): 30 hand-worked checks (CAGR, drawdown, Ulcer, Sharpe, Sortino,
  Omega, VaR/ES/CF, risk contributions, DR, ENB, HHI, active share, LW, ERC 1/3-2/3, min variance 20/80,
  episodes, correlated shock -33%, bootstrap, dividend vs split series, policy rate in force, cycles, spike
  cleaning, parsing, CSV).

## Investment plan + recommendations (built 2026-11-22) - `pf/plan.py`, `profile.py`, `cma.py`, `select.py`, `advice.py`
- Umer: "industry-grade portfolio recommendations and portfolio creation by customer needs, time frame, investor type".
  Research + every test number: `docs/portfolio-planning.md`.
- PSX FACTOR TEST (scratchpad factor_test*.py idea; data/history_long + data/results; 2010-2026, monthly top 120 by
  60-day median value traded, equal weight, total returns, point in time): best fifth vs universe: EARNINGS GROWTH
  (last result vs a year ago) +8.8%/yr t 3.67 14/16 yrs halves +8.3/+8.5; MOMENTUM 12-1 +4.7% t 1.70; low vol /
  low beta / dividend yield ~0 return but volatility 18-21% vs 26% and worst fall -34..-39% vs -57%; cheap P/E +1.2%
  t 0.3 (no edge); reversal none. 20-stock portfolios every 3 months: "Core growth" (growth+momentum+low vol)
  +5.7%/yr t 1.81 14/17 halves +4.7/+6.6 vol 21% mdd -32% Sharpe 0.85 (monthly +7.0% t 2.30; top-60 liquid +7.3% t
  2.85), cost ~1.4%/yr; "Core defensive" (growth+low vol+yield) +2.4% vol 19% mdd -27%. Bottom 30% of Core growth
  -3.5%/yr (4/17 yrs), top 30% +5.9% (13/17). Survivorship in the price file flatters all equal-weight numbers.
- ASSET CLASSES 2008-2026 monthly in PKR: KSE-100 14.3%/yr vol 23% worst -64%; gold (Comex x USD/PKR) 16.8% vol 20%
  worst -34%, +3.2% avg in the KSE-100's worst 15% of months (corr -0.12); USD 8.2%; T-bills (policy rate) 11.2%.
- `/plan` (bot) -> template (`profile.HELP`); answers (amount, monthly, years, goal, max loss, reaction to a 20% fall,
  experience, income, age, cash needed in a year, shariah, gold, optional `holdings:` lines = switch plan, then amount =
  NEW money) -> encrypted -> lab.yml `portfolio` input (`pf.run` routes text starting /plan to `_plan`). Profile =
  lower of capacity (horizon, income, age, liquidity) and tolerance (loss, reaction, experience, goal), 5 levels
  (SECP-style Low..Very high). SAA (`cma.py`): equity base 20/35/50/70/85% capped by horizon (<1y 0, 1-2 15, 2-3 30,
  3-5 50, 5-7 70), gold 5-10% if allowed, rest T-bills; loss check cuts equity 5 points at a time until the 1-in-20
  12-month result >= -max loss. CMAs: T-bills = policy rate, equity = 10y PIB + ERP, gold = 6% + 1%; risk from a
  monthly stationary bootstrap of 2008-2026 (block 6, 5,000 paths, re-centred). Projection with monthly additions,
  5-mix comparison, plan in past crises. Equity sleeve (`select.py`): universe as tested, Core growth (Balanced+) or
  Core defensive (Conservative / Mod. conservative / income / preserve), screens (no defaulters, no TTM loss-makers),
  KMI All Share if Shariah, <= 30% of names per sector, position <= 20% of a day's value, equal weight, whole shares;
  20/15/10 names by size; equity < Rs 200k -> ETF advice (MZNPETF Shariah, NBPGETF / UBLPETF; HBLTETF for T-bills).
  Holdings in the better half of the score are kept first (`keep`) to cut trades and tax. Switch plan: sells/buys,
  CGT estimate, gold and T-bill rows, money in = money out. Report (`planreport.py`) 5 pages + the 9-page review of
  the proposed portfolio (PDF merged with pypdf); album = 5 plan pages + review page 1. The plan is saved encrypted
  (state/lab/plan.enc) and its profile feeds later /portfolio suggestions (loss limit, style).
- Review page 9 (`advice.py`): style percentiles (earnings growth, momentum, steadiness, yield, score) per holding +
  suggested changes in priority order (limits -> quality -> bottom-30% score replaced by the best same-sector top-30%
  stock -> diversification adds -> loss limit vs saved plan -> liquidity), each with its evidence. Findings line 2
  points to it.
- Disclosure on every plan: model plan for a risk profile, not personal advice; investment advice to clients is
  SECP-licensed (NBFC investment advisory); AMCs follow SECP Circular 06 of 2022 (suitability, risk categories).
- Self-test `plan_tests` (profile 4.25/4.25 -> Growth, short horizon -> Conservative, cautious wins, horizon caps, loss
  cut 70% -> 45%, projection 2,395.08, model sector cap + rounding + keep, trim 2,000 shares). Sample: lab.yml
  input `sample-plan`; local `PORTFOLIO=sample-plan python -m pipeline portfolio --dry-run` -> out/plan.

## System audit 2026-11-23 (Umer: "check the whole system, weaknesses, what stops us getting an edge")
- Evidence: last 100 workflow runs all green (19-23 Nov), no component errors, all 21 feeds fresh, ~690 passes per
  weekday, news median delay 8 min from publication, 33 of 236 news items posted (93 kept as untrusted source).
- BIGGEST MISS: 'IMF approves $497 mln loan for Pakistan' (Sun 22 Nov 17:06) never reached the channel. It came
  first from Yeni Safak (untrusted), and `_news_alerts` de-duplicated BEFORE the trust check, so every later
  trusted report of the same story was silently dropped as a duplicate. Fix: `State.add_title(..., weak)` marks
  titles from untrusted sources; a trusted item is only de-duplicated against `state.strong_titles()`.
  Plus `editor.before_ai` queues important untrusted stories (score >= corroborate_min_score 9) in `corro_queue`
  and `runner._corroboration_retries` searches Google News again at 20/45/90/180/360 min (cap 12 searches/h);
  found -> the trusted article goes through the normal editor + AI; not found -> `corro_missed` -> 23:45 audit line.
- Repeated global alerts (Brent -3.3% Fri, -3.7% and -3.0% Mon; gold twice Mon): futures' daily bar date rolls, so
  the date key re-alerted the same move. `watchers.global_moves`: one alert per market per 18 h unless the move grew
  by another full threshold (state `g_last`).
- PRIVACY: the state file is backed up to the PUBLIC `state` branch and held the Research Lab's level alerts (buy
  zone / target / fails-below hits), their price log and command counters. `State._sealed` / `_unseal`: keys in
  `state.PRIVATE` (level_log, level_alerts, price_checks, tg_dispatch, tg_offset) are stored encrypted in `_private`
  (pf.encrypt, key = bot token); without the key nothing is written in the clear (old sealed copy kept).
- Self-test bug from 20 Nov: `scs.activity_is_today` returns False before 16:00 on weekdays, so two level tests failed
  whenever the self-test ran in market hours, which stops on-request Lab runs (`lab.run` runs the self-test first).
  The tests now pin the clock (mock pipeline.common.now_pkt) and a test covers the before-16:00 rule.
- EDGE: `modelpf.py` = live forward test (paper) of the two portfolios that tested best ("Core growth", "Core
  defensive", pf/select.py): 20 stocks, equal weight, rebuilt every 63 sessions, 0.4% cost a side, value from
  adjusted closes every session, benchmarks KSE-100 and the equal-weight liquid universe. State
  state/model_pf.json (swing cache + encrypted swing-data). Runs at the end of `swing.scan`; private message on
  start / rebuild days and Fridays (holdings with return since entry, week, since start, next rebuild). First
  start: the swing scan of 23 Nov 2026. Judge after 2-3 rebuilds, not weeks.
- Self-test `edge_tests`: weak-vs-trusted dedupe, retry finds a trusted report at 25 min, 6-hour expiry ->
  missed, oil alerts 1/0/1, model portfolio cost 0.996 / value 1.494 / switch cost + 50% turnover, state sealing.
- Known limits, not fixed: the repo is public (code and research docs can be copied; a private repo would not have
  the free minutes the always-on loop needs); back-tests use only stocks listed today (survivorship flatters
  equal-weight results); results expectations coverage is thin (1 preview stored); `analog_stats.json` still
  built with the old EPS parser.

## Pipeline 2.0 (plan agreed 30 Nov 2026) + Phase 1 reliability
- Review evidence (11-30 Nov): channel 3 members; 40 of 400 news posted (16 of them fuel prices); 173 held only
  for an untrusted source; median news delay 11.5 min; Fri 27 Nov the loop froze at 12:45, GitHub killed the job at
  13:26 ('cancelled' = no hand-over) and nothing ran until ~17:00; a dead feed (ARY 502) made each light pass 135 s.
  Plan page: claude.ai/artifact/AZCSgzjgmxdDcYszegNT46 (5 phases). Umer's decisions: audience = newcomers AND
  professionals; members read on WHATSAPP (he copy-pastes our text there, so the WhatsApp copy is the main product);
  English only; research public, and check our calls' live performance; try the free Oracle Cloud server.
- PHASE 1 (built 30 Nov): `.github/run_watchdog.sh` runs the pipeline step: state/heartbeat (written before,
  during and after every pass by `common.heartbeat`) older than 15 min -> TERM, KILL after 30 s, line in
  state/watchdog.log, loop restarted in the same job with the minutes left (`auto --minutes N`); work ends by minute
  105 so save + hand-over always happen before GitHub's 125-min limit; crash -> restart after 30 s (max 3); state
  backup every 10 min (as before). `runner._watchdog_report` tells the owner once and keeps state `watchdog`
  (23:45 audit line). SIGTERM -> KeyboardInterrupt -> normal save path; loop/auto end with os._exit(0) (abandoned
  threads are never joined).
- `common.BREAKER` (3 failures in a row -> paused 30 min for feeds, 10 min for pass sources) and
  `common.result_within` (time limit per source: news 80 s, SBP 60, results / markets / KSE-100 view 45);
  `news.collect(limit=60)` skips late feeds; requests timeout (8, 20). Paused sources listed in the 23:45 audit.
- `HEARTBEAT_URL` secret (optional): pinged after every pass (max once a minute, background thread); meant for a free
  healthchecks.io check that alerts Umer when pings stop. Not set yet.
- `check.yml`: on every push to main (code paths): compileall, bash -n of .github/*.sh, selftest; failure -> bot chat.
- `rehearse.yml` (manual): copy of the live state from the state branch, never saved; posts go to secret
  TELEGRAM_TEST_CHAT_ID (else the admin chat); env PIPELINE_REHEARSAL=1 -> no owner commands read, no heartbeat ping;
  no GITHUB_TOKEN -> starts no workflows. Options: run, brief morning..week_ahead.
- Self-test `guard_tests`: breaker 2/3/reset, 1-s time limit returns the fallback, a hanging feed skipped.
- ORACLE SERVER (Phase 4 started 30 Nov): Umer's Oracle Cloud FREE TIER account (tenancy usd-systems, his own email,
  home region Abu Dhabi, cannot be charged; existing VM n8n-host = E2.1.Micro 1 GB, his n8n, do not touch). Planned
  server: psx-pipeline, VM.Standard.A1.Flex 1 OCPU / 6 GB (memory kept above 20% use so Oracle does not reclaim it as
  idle), Ubuntu 24.04 aarch64, public subnet of n8n-host, SSH key ~/.ssh/psx in his Cloud Shell (RSA; Cloud Shell is
  FIPS: no ed25519). 30 Nov: launch failed "Out of host capacity" (Arm, Abu Dhabi); Cloud Shell closes after 60 min
  without typing, so since 1 Dec the retry runs ON UMER'S LAPTOP: `deploy/oracle_launch_retry.py` (pythonw, hidden,
  every 60 s, 120 s on 429, 14 days; stops when an instance 'psx-pipeline' exists and writes its IP to
  ~/.oci/psx_server.txt; log ~/.oci/psx_launch.log). Oracle API key made locally (~/.oci/oci_api_key.pem, never
  leaves the laptop; public key uploaded with Umer's OK, fingerprint b7:49:...:95), config ~/.oci/config. SSH key for
  the server from the laptop: ~/.ssh/psx_oracle (RSA 4096). Real python: AppData\Local\Python\pythoncore-3.14-64.
  Files: deploy/server_setup.sh (apt, 2 GB swap, PKT clock, clone to /opt/psx-pipeline, venv, service),
  deploy/server_loop.sh (systemd psx-pipeline.service: git reset to origin/main, decrypt lab-data levels,
  run_watchdog.sh auto with JOB_MINUTES 100 / BACKUP_SECONDS 300, backup, intraday release upload via gh),
  /etc/psx-pipeline.env (from deploy/psx-pipeline.env.example; UMER pastes the secrets himself + a fine-grained
  GitHub token for this repo: Contents RW, Actions RW).
- HAND-OFF (`lease.py`): server renews lease.json on branch 'lease' every 2 min (`lease.renew`); GitHub's run_loop
  checks it before every pass: fresh (< 10 min) -> standby (no passes, no Telegram polling); stale -> `_take_over`
  (newest state from the branch, one admin note); server back -> `_yield_to_server` (state pushed with `_yield`).
  Server start while GitHub ran (branch `_host` github, < 15 min) -> claims the lease, waits for `_yield` (12 min
  max) -> takes that state. No lease branch = GitHub runs as before. State carries `_host`. backup_state.sh never
  pushes over a newer branch copy (compares `_saved`), so a standby job cannot overwrite the server's state.
- `record.py` / `lab --record` (lab.yml menu): every call's live record from stored scores (Lab AI views with SCS and
  momentum yardsticks, scan flags by section, scan AI views, underdog triggers, level alerts, swing signals open and
  closed, model portfolios) -> plain copy in the public run log (Umer chose public research) + bot chat.

## Phase 2 (built 2 Dec 2026): a clean channel for copying to WhatsApp
- Umer (2 Dec): the Telegram channel is ONLY his; he copies its posts into his main WhatsApp groups (the readers).
  So no Telegram growth work (QR code drawn only if `brand.channel_link` is set: left empty on purpose).
- Rhythm (config `briefs`): 08:30 morning, 10:15 opening, 13:00 midday, 13:05 broker views, 17:00 close,
  20:00 results wrap, Saturday 12:00 `learn` (`learn.py`: one lesson a week from our tested research, LESSONS
  list, numbers only from finished tests, state `learn_i`), Sunday 19:00 week ahead.
- Close = "PSX Market in 60 Seconds" (`briefs.market60`): short WhatsApp-ready text (index, range, breadth,
  why it moved (AI), index movers, best/worst sector, top KSE-100 gainers/losers, FIPI if out, next session);
  it is the album caption when it fits and the WhatsApp copy. `brand.market60: false` = old long wrap.
- Cut to the owner (admin chat) instead of the channel: big stock moves with NO reason found
  (`big_moves_need_reason`; was 8-10 cards a day), unusual volume (`unusual_volume_channel`), the 17:30 routine
  filings roundup (`psx_filings_roundup_channel`; material info + results still post at once), global moves other
  than Brent/gold/DXY (`global_channel_markets`), fuel changes under Rs 5 (`official_data.fuel_post_min_rs`; shown
  as a line on the morning card, `briefs.fuel_line`, state official.fuel.chg).
- Global moves: within 3 days a market re-alerts only if the PRICE moved another threshold since the last alert
  (`g_last.px`; Brent's one fall went out 3 times on 30 Nov - 1 Dec).
- Broker Views: ksealert.com's Cloudflare answers GitHub with 403 since ~28 Nov (works from home). A 403 pauses
  the source 6 h (BREAKER) instead of asking every minute; card returns only from a host it accepts.
- MONTHLY SCORECARD (built 2 Dec): `scorecard.py`, called by lab.run after scoring; first Lab run of a month posts
  last month's card + caption to the MAIN channel (WhatsApp copy to admin), flag calls.json `scorecard`. Every
  family scored 5 sessions after the call (20 shown too); level alerts, swing (closed, after costs), model
  portfolios, SCS/momentum yardsticks. Manual: lab.yml `lab --scorecard --preview` / `lab --scorecard`.
- TradingView added to editor.trusted_sources (Umer, 2 Dec). Bol News still untrusted.

## Phase 3 (built 4 Dec 2026): calendar, second price source, trade card, sector figures
- Member bot skipped (readers are on WhatsApp). Sources probed from GitHub with probe.yml first (all below answer).
- `marketcal.py` = one event list: SBP MPC (snap mpc), auctions (snap sbp upcoming_auctions), board meetings and
  ex-dates (scstrade), US Fed decisions (federalreserve.gov fomccalendars, parsed, state `fomc` weekly, FED_KNOWN
  fallback 2026-27), PSX closed on fixed national days (5 Feb, 23 Mar, 1 May, 14 Aug, 9 Nov, 25 Dec; Eid not
  shown), usual release days marked "expected" (checked vs our records: reserves Thursday evening, SPI Friday
  afternoon, CPI first working day, PBS trade first working days, current account ~17th, petrol 15th / month end).
  Used by: morning album card 2 "Today's Calendar" (`cards.calendar_card`, Today + Coming up 15 days) and the
  morning text/AI facts; Sunday week ahead (Key dates, Data releases; the week-ahead card is now calendar_card
  with 2-line wrapping); website `calendar.html` (30 days, nav link "Calendar", stock links).
- SECOND PRICE SOURCE `sources/psxfile.py`: PSX's own end-of-day file dps.psx.com.pk/download/mkt_summary/
  YYYY-MM-DD.Z (zip, date|sym|sector|name|o|h|l|c|v|LDCP; futures sector 40 dropped; 404 on non-trading days).
  LDCP = the adjusted reference price (3 Dec: 490/490 closes and refs equal to scstrade; SNGP/ZAL/FASM ex-dates
  equal). scstrade's history rounds to 1 decimal (max gap 0.05%). `prices.update_live` falls back to it when
  scstrade returns too few symbols (`psx_sessions`); `prices.cross_check` (swing scan, once per session, state
  swing `price_check`) warns the owner when > 2% of closes differ by > 0.5%; None = file not out yet (retry).
- TRADE CARD (`official.py` watcher `trade`, hourly): PBS 'Summary on merchandise trade statistics' workbook
  (link from PBS home page post 'monthly-summary-on-foreign-trade-statistics-for-<mon>-<year>', 2 Dec for Nov):
  exports / imports / deficit, MoM, YoY, fiscal year to date; checks exports - imports = balance ($2m), ranges.
  First sighting posts only a same-day file. Editor `official_covered`: trade-deficit news repeating it -> admin
  (textile / IT / rice exports stay news).
- SECTOR FIGURES from news (`editor.sector_figure`: oil/OMC sales, cement despatches, urea/DAP offtake, power
  generation, textile exports, with a figure and a period; car sales left to PAMA): score raised to instant in
  runner, the AI's kind 'analysis' accepted (brokerage-compiled data), materiality >= 3, once per sector per month
  (flag `sector:<name>:<YYYY-MM>`). Missed before: 'OMC sales dip 1pc in November ...: AHL' (2 Dec).
- Not built yet: KSE-100 rebalancing preview, IPO tracker (no source answering), MUFAP / NCCPL (blocked).
- Self-test `data_tests` (prefix 'sources:'): Fed parse incl. cross-month, holidays, CPI on the first working day
  (1 May 2026), auction parse, calendar week, payout line, PSX file parse, PBS workbook + bad balance refused,
  sector figures, once-a-month rule, trade news coverage.

## Signal-channel call style TESTED (4 Dec 2026) - Umer showed a "Trade Flow Advisors" FFL card (24 Nov:
buy 14.30-14.70, stop 14.00 closing, TP1 15.50-15.90; it hit TP1 on 2 Dec, after a low of 14.01 on 30 Nov)
- Recipe (scratch callstyle.py / callstyle2.py, data/history_long 2010-11 Nov 2026, liquid Rs 5m+, adjusted, tier
  costs): support = 10-day low, buy limit min(close, S x 1.05) for 5 sessions, stop S x 0.998 on a CLOSE, target =
  lower of 60-day high / 50% of the 120-day range that is 4%+ above entry, reward >= risk; 'momentum' = close >
  20 and 50-day averages, MACD > signal, RSI 50-70; 40-session limit. Reproduces the FFL card's levels.
- RESULT: 7,970 trades, target hit 41%, stop 53%, net +0.31% a trade (median -4.1%), vs the equal-weight liquid
  market -0.42% a trade, beat it 44%, positive in 4 of 17 years, both halves negative. Levels only (no momentum
  filter): target 28%, -0.64%. + volume 1.5x: no better. + GOOD results: -0.23% (9/16 yrs); BAD results -0.77%.
  Winners +8.9% avg, stop losers -6.4% (planned risk 4.6%: 45% of stop exits closed 1%+ below the line).
  => chart-level calls alone do not beat holding the market on PSX; channels show the ~41% that hit. Our engine
  already draws the same levels (FFL 24 Nov: zone 14.01-14.43, targets 15.05 / 15.70).
- LEVEL EXITS ON OUR TESTED ENTRIES (scratch resultslevels2.py: exact backtest entries = signals.features with
  market-cap tiers + earnings.event_rows, Rs 10m, no-fill skip; yardstick = same-tier liquid stocks, same open to
  same exit day; 2010-2026). Excess vs similar, results_momentum / results_reaction / earn_accel:
  hold 60 +3.4 / +4.7 / +1.6% (2018-26: +4.7 / +4.5 / +1.8, close to the stored +6.2 / +5.0 / +3.0);
  closing stop under the 10-day low +3.2 / +4.9 / +1.5 (37 / 31 / 57% stopped, worst tenth -17.7 vs -18.8%: barely
  safer); stop 10% below entry +2.7 / +3.5 / +1.0 (worse); recipe target +1.2 / +2.1 / +1.1; stop + target (the
  channel call) +1.2 / +2.0 / +0.8; fixed +15% target +1.1 / +1.3 / +1.1 (61% "hit", median trade +14% but the
  average halves). Limit order in the support zone instead of the next open (resultslevels.py) filled only 26 / 22%
  (earn_accel 59%); the missed signals were the best (+4.0 / +4.9 / +5.8% held). Planned risk to the 10-day low after
  a results jump is a median 16-17% (earn_accel 7%).
  => targets cut the edge by half or more (the edge comes from a few large winners: median excess is negative, the
  average positive); stops neither help nor hurt much; waiting for a pullback misses the best ones. Keep the
  tested rule (next open, hold 60 sessions). Levels stay information (where the idea is wrong), never the exit.

## Trade cards (built 4 Dec 2026) - `tradecard.py`, Umer: "the trade card like I showed you, exact; on request
for any stock from Telegram; and automatically find which stocks can be traded and send their cards"
- Layout of the Trade Flow FFL card (brand style, `cards.alert_card`): buy range (limit orders, valid 5 sessions),
  stop loss (CLOSING basis), Target 1 / Target 2 (1% band under the level), risk Low/Medium/High (ATR 14 < 2% /
  < 3.5%; a 5% move today or -8% in 5 sessions = High), allocation 4-5 / 3-5 / 2-3%, type swing 2-6 weeks,
  reward/risk, cancelled-if, "how the levels were found" (labelled levels), results line (scan._last_result) and
  the tested record line (41% target / 53% stop, no better than the market). Caption = WhatsApp-ready text.
- Levels (`plan`): below the price = swing lows (11-session pivots, 250 sessions), 10/20-day lows, 50/100/200-day
  averages, middle of the 120-day range (old highs count too: polarity); S = nearest at or below the price,
  cluster = levels within 3% under S; range = cluster low .. S x 1.01 (min 1.5% wide); stop under the next level
  within 4% (x 0.995) else range low x 0.98; T1 = first level 4%+ above mid-range, T2 next 4%+ above T1 within
  30%. All ratios from the rounded card numbers. READY = price in the range or <= 3% above, price > 200-day and
  50-day > 200-day, T1 >= 1.5x risk; else WAIT + reasons (the on-request card is always sent).
- `/trade SYM` (aliases t, tc, setup, call) in the bot chat: made in the news loop (scstrade history via
  lab._history + adjust_jumps; live price from psx.live_screener / KSE-100 view after the open; today's
  unfinished bar dropped), reply photo + caption within ~1 minute; cap commands.trade_per_day 25; asks logged
  in state `trade_req` (PRIVATE, sealed). Move reason (watchers.move_reasons) when |today| >= 3%.
- `python -m pipeline trade SYM[,SYM] [--dry-run]`; lab.yml menu 'trade' + symbol.
- Evening scan in swing.yml (`tradecard.scan` after the model portfolios): liquid (Rs 10m) stocks not locked up,
  READY plans, no card for the same stock within 14 days, weak last result (big_down / to_loss) skipped, GOOD
  last result first then reward/risk, max `trade_cards.max_per_day` 3, to `trade_cards.chat` (admin = bot chat,
  default; channel = main channel). Cards logged in the swing state `trade_cards` (encrypted swing-data backup);
  `follow` each evening: waiting -> open (filled at min(open, top of range)) / missed after 5 sessions; open ->
  target 1 (band) / stopped (close under stop) / time limit 40 sessions; 0.6% cost; follow-up message on changes
  + Fridays with `record`. Local replay from 27 Nov: CLVL, JATM, EFERT carded; CLVL target 1 next day.
- 4 Dec MLCF example: fell 6.2% on the court ruling upholding Punjab's 6% cement royalty (Mettis); the card made
  on 3 Dec's close (buy 104.3-107.4, stop 102) would already be broken: cards say which close they are from.
- Self-test `trade_tests` (prefix trade:): level order, risk from mid-range, READY rule, short history, follow-up
  by hand (+8.30% target, -6.13% stop, missed, resume).
- NEWS RISK (`newsrisk.py`, 4 Dec 2026; Umer asked whether the MLCF card knew the Federal Constitutional Court had
  upheld Punjab's 6% cement royalty that day: it did not, and the pipeline's headline list never had the story
  because it matched no topic). Every card now searches Google News (7 days, own date filter): company ("core
  name" OR SYM; a name or ticker alone needs a Pakistan or sector word: not Maple Leaf Foods / FFC basketball;
  generic names like 'Oil & Gas', 'United Bank' use the ticker + 'L') and sector (`SECTORS` words + Pakistan +
  policy/legal words; items naming a sector PEER are that peer's news; banks need the plural). Tone by rules:
  adverse vs relief words ('strikes down / cuts ... royalty' = relief). Risk = negative company news, or a
  DECIDED sector policy/legal change (`POLICY_ADVERSE`, not `SPECULATIVE` proposals / hearings, not routine fuel
  prices or levy collections for OMCs); mixed company news + a 5% fall in 5 sessions counts too. Risk -> red
  "News risk" row, status WAIT, risk High (2-3%); evening scan sends no card and lists it in the follow-up as
  "held back". Other news = one "Recent news" row. Not back-tested: a caution. Self-test `news_risk_tests`.
  Checked 4 Dec: MLCF/LUCK royalty, UBL US action, MEBL IHC super-tax petition flagged; FFC, SYS, OGDC clean.

## Holdings news watch (built 5 Dec 2026) - `holdwatch.py`, private, bot chat
- The saved /portfolio (state/lab/portfolio.enc, decrypted with the bot token; pipeline.yml restores the Lab cache
  read only) -> per holding `newsrisk.check` (company + sector news, 7 days) + board meetings / ex-dates (7 days).
  Weekdays: morning summary at `hold_watch.morning` (08:15; weekends 11:00), then every `every_minutes` (30) until
  17:30 only NEW negative items (state `hold_watch`, PRIVATE/sealed, seen keys 10 days). `/holdings` (mynews, hw)
  = the summary now. Log lines masked with pf._Mask (symbols + names) during a check: Actions logs are public.
  Runner hook after level alerts. Self-test `holdwatch_tests`. Relief rule added: "bars ... retrospective recovery".

## Results season mode (built 5 Dec 2026) - `season.py`, private, bot chat
- RESULTS DUE (`season.due`, weekdays from `results_season.due_at` 08:25, once): liquid (swing.min_adtv) companies
  with a board meeting today or the next working day: time, strong / weak last time, last result line, next period
  and what the same quarter earned a year earlier (`_to_beat`; annual = 4th quarter), broker expectation if
  captured, the repeat odds (41% vs 23%, weak 36%).
- RULE MET NOW (`season.trigger`, every pass 09:30-15:35 once trading started): `watchers._results_hits` puts every
  GOOD liquid result on `state.season_watch` for its reaction day (`reaction_day`: same day in session, next
  weekday after hours / weekend). Up `trigger_pct` (3%) live -> one message per stock: chart check (ta.verdicts;
  RS rank needs state/prices.csv.gz, not in the news loop, so stage 2 / 200-day only there), news risk
  (newsrisk), upper-limit warning (>= 9.5%: 47% locked), large caps (scstrade snapshot market cap >= Rs 150bn)
  skipped. Tested line: +4.1% (371), at the reaction close +8.1% vs next open +5.7%; counts only on the close.
- SECTOR SCOREBOARD (`season.sector_lines`, sectors with 3+ results in state['season'], 60 days): evening
  Results Tracker text "Season by sector" + "Best sector so far" highlight.
- Expectations: brokers' "2QFY27" now stored as HY27 and "4QCY26" as CY26 (were never matched before); more
  verbs (clock in / book / deliver, "at", "around"); Google query for result / earnings previews.
- Self-test `season_tests` (prefix season:).

## What history says (built 5 Dec 2026) - `eventstats.py`, `pipeline/event_stats.json`, PUBLIC
- Event study 2008-2026 (build: `python -m pipeline eventstats --build`, local, needs data/history_long; preview:
  `eventstats --move cut|hike [--first]` -> out/history_<move>.png). SBP changes from pf.data.POLICY (entry = close
  before the effective date), Brent +-15% / rupee 4%+ weaker in 20 days (yfinance). Sectors = equal-weight liquid
  stocks vs all liquid stocks; shown only when n >= 8, |avg| >= 2 points, |t| >= 2, same sign in both halves.
- Found: cuts later in a run (23, 5 cycles) KSE-100 +4.5% / 20 sessions (83% up), +9.2% / 60 (78%) vs any day +1.4%
  (61%) / +4.2% (65%); FIRST cut of a run -3.4% / 20 (2 of 5 up; 2009, 2011, 2020 crises); hikes later in a run
  +0.1% / -2.4%. After cuts autos +11.4%, cement +5.2% vs other liquid stocks (60 sessions); glass, auto parts,
  cables lagged; banks no reliable pattern either way. Oil and rupee shocks: market like any day (oil +15%: +5.3% /
  60; oil -15%: +1.5%; rupee -4%: +2.8%), no exporter / OMC / E&P pattern held.
- Live: `watchers.sbp_changes` adds `eventstats.rate_alert` after the breaking SBP card (main channel, priority 8,
  first-of-run from `first_of_run` on policy_schedule). Two Saturday Learn lessons (rate cuts; oil and rupee).
  Self-test `eventstats_tests` (prefix history:). Windows overlap within a cycle: every card says so.

## Live record health check (5 Dec 2026) + AI guard
- `lab --record` on 5 Dec (5-session scores only, 12 Nov - 27 Nov calls): blue-chip AI right 75% of 65 (SCS 54%,
  momentum 57%; mostly Neutral, spread +0.2%); AI on scan stocks right 31% of 59, Outperform +4.9% vs Underperform
  +6.5% (spread -1.5%, wrong way, small); scan flags: asset-backed 72 scored -1.1% (5 sessions; tested at 60),
  volume + good results +5.3% (65% right), warnings +3.9% / median -0.9%; level alerts: sell zone -5.9% (75% right),
  target 1 +7.2%; swing: lower circuit closed 24 -3.7% (71% right), pre-results risk 26 closed -0.2% (50%: already
  switched off by the re-test on 10 Nov, these predate it); open results signals too young; model portfolios 9
  sessions. => nothing switched off by hand: samples too small and too short.
- `lab.ai_guard` (automatic switch-off, both AI families): >= 40 calls scored at 20 sessions with 8+ Outperform and
  8+ Underperform: Outperform minus Underperform <= 0 AND right% <= 1-month momentum -> PAUSED (not shown:
  PAUSED_CALL card text, no vote in levels.setup, a paused view change is not a reason to send a blue-chip card),
  still called and logged so it can recover; admin note on change; state calls.json `ai_guard`; record line.
- `record.py` now includes trade cards (tradecard.record on the swing state). Self-test `ai_guard_tests`.

## Conviction Stack (built 6 Dec 2026) - `conviction.py`, Umer: "a call, an opportunity catcher, use our edges"
- TESTED AS A WHOLE (scratch stack_test.py / stack2.py / stack3.py; history_long 2010-2026, results.csv.gz, mid +
  small caps, liquid Rs 2m+, entry next open with no-fill skip, 60 sessions, tier costs, vs same-tier liquid stocks
  bought and sold the same days). Base = GOOD result + up 3% on the reaction day: +3.0% (428).
  GRADE A = GOOD result + reaction >= +5% + chart confirms (stage 2 or RS top 30%) + 10-session run-up to the
  reaction close <= 15%: +14.6% (74, median +7.1%, 64% beat, 11/13 yrs, 2010-17 +23.9 / 2018-22 +5.5 / 2023-26
  +19.1; worst tenth -20.6%); every neighbouring threshold (RS 0.6-0.8, reaction 4-6%, run-up 10-20%) +10% to +19%;
  without the 5 best +6.3% (median +5.9%); Rs 10m+ floor +12.8% (50). About 4-5 a year. Grade B (two of the three
  extra checks) +2.1% (176) = no edge; one or none -1.0%; stage 4 -4.0% (22).
  NOT confirmed: P/B <= 1.2 added nothing in 2021-26 (+4.6% vs +8.0% above 1.2): no vote. Reaction-close entry
  (unlocked only) not better than the next open. Run-up > 15% before: -0.2% (110).
- Live: `swing.scan` -> `conviction.scan` after the trade cards (swing.yml, evening). Candidates = liquid mid/small
  caps up 3%+ today whose results reaction session is today (`earnings.company`, after-hours -> next session).
  A -> newsrisk check -> card (`cards.alert_card`, kicker "Conviction Stack · tested call") + WhatsApp caption to
  `conviction.chat` (admin default; channel = main channel); negative news -> 'A-held' (logged, not sent).
  A, A-held and B logged in swing state `conviction` (encrypted swing-data backup) and followed by `swing._track`
  (next open, 60 sessions, same tier liquid Rs 2m, after costs); next-day upper lock all day -> 'missed'.
  Guard: 40+ closed A averaging <= -1% -> paused (still logged). Owner text lists near misses and why.
  record.py and the monthly scorecard ("Conviction" row, A only) include it. season.trigger's intraday note says
  what tonight's A call needs. Self-test `conviction_tests` (prefix conviction:).
- Replay on live prices (Sep-Dec 2026): A = FCEPL 26 Oct, GHNI 27 Oct, FZCM 30 Oct (after ~25 sessions +10.2 /
  +4.8 / +0.9% vs similar); not seeded into the live record (calls count from 7 Dec 2026).

## Money System study (6 Dec 2026) - `docs/money-system.md`, scripts `research/money_study/`
- Umer: "deeper study, I want to make actual money, design how". Whole system run as money 2010-2026 (costs,
  idle cash at the policy rate, position <= 10% of 20-day value traded, Rs 1m-200m): T-bills 10.8%/yr,
  KSE-100 (dividends in) 18.8% (worst fall -48%; first written 24.3%, dividends counted twice), Core growth 28.0% (-45%), + results signals (10% slots funded
  from the base, 60 sessions) 30.6% (-49%), + trend filter (base to T-bills while KSE-100 below its average)
  30.7% (-33%); every average 100-250 days halves the worst fall; 10-month month-end rule chosen (25 switches
  in 17 yrs, worst year -5.6%); 2008: index -57%, filter +12%. After ~15% CGT: system ~26% vs index fund ~23%.
  Limits: survivorship flatters stock lists (assume half the picking edge), 2023-25 rerating, filter whipsaw
  (2026 -17% vs +1%). Forward guess ~17%/yr after tax. Design: base Core growth (ETF under Rs 500k), results
  slots, 10-month filter, filer, emergency fund, monthly additions.
- LIVE (`moneysys.py`, end of swing.scan, config `money_system`, state/money_sys.json in the swing cache): Rs 1m
  paper system from the first run; base = `moneysys.picks` (select.universe, growth + momentum + low vol, max 2
  a sector), slots = swing log results_momentum with chart 'confirm' + Conviction A of the previous session
  (1/10 of NAV from the base, next open, 60 sessions, tier cost + 0.4%), filter on `month_end_session` (fixed
  holidays) -> pending switch / quarterly rebuild at the next open (list sent that evening = list used).
  Messages to the bot chat: start, month-end check, rebuild list, slot open/close. Self-test `moneysys_tests`.

## Earnings nowcast study + results odds (6 Dec 2026) - `nowcast.py`, `docs/earnings-nowcast.md`
- Study (scratch nowcast/nc_panel.py, nc_model.py, nc_lr.py, nc_surprise.py; walk-forward 2015-2026, 17,691
  results): target strong (big_up / turnaround; loss after loss = NOT strong; an earlier run without that showed a
  fake 83% hit rate). Own results record AUC 0.69 (calibrated); + peers / price / commodities (Pink Sheet + Yahoo) /
  rupee / policy rate 0.72 at best. Trading it (liquid, buy 5 sessions before, after costs, vs similar): top fifth
  -0.4% to the reaction close, no fifth positive. Surprise model bottom fifth -1.5% (0/10 yrs), top -0.25%.
  => public data is priced in; odds shown as information only. Plan v2 (company volumes, quarterly financials
  database from PSX PDFs, broker previews as consensus, sector margin models, decision gate) in the doc.
- Live: `season.due` (morning results-due list) adds "odds of a strong result x%" per stock (band rates 14 / 21 /
  38 / 57 / 69%, base 30%), logs each prediction in state `nowcast_log` (120 days), `nowcast.score` fills the
  outcome when the result is out, `nowcast.record` line once 10+ are scored. MODEL coefficients embedded (LR fitted
  2011-2026); live features match the study (299 of 300 identical). Self-test `nowcast_tests`.
- AUTOS PILOT (Phase 1, 6 Dec 2026; docs/earnings-nowcast.md): PAMA quarter units vs a year earlier matched the
  direction of quarterly EPS ~4 in 5 (rank corr 0.67, 69 results 2022-26); from PAMA's quarter-end file to the
  results day units up +4.3% vs liquid stocks (42), down -2.1% (26), before costs, small sample -> information.
  `official.auto_quarters` / `units_line` / `units_for` / `AUTO_TESTED`: each new PAMA file stores the quarter units
  (state official.autos.units, units_hist) + private note "Auto units this quarter"; season.due adds the units line
  for a maker reporting within 80 days of a completed quarter. Parser: blank 'Awaited' Sale cell and lone cumulative
  (`_fill_cumulative`); 'Awaited' = unknown (card row "awaited"), '-' for a 100+ seller = not reported.
- PAMA monthly PDFs before the latest are not linked but answer by address from 2024
  (pama.org.pk/wp-content/uploads/YYYY/MM/Production-Sales-<Month>-<Year>.pdf); the World Bank Pink Sheet link
  tried serves data only to Dec 2024.

## Daily data archive (built 4 Dec 2026) - `archive.py`, Umer: "collect the history you need for accuracy"
- What disappears unless saved on the day, one gzip CSV per kind per day in the PUBLIC release 'archive'
  (public data only): archive-news (every headline of the day + the editor's decision, reason, AI materiality,
  kind, level; state keeps only 36 h of headlines / 400 decisions), archive-filings (state events of the day),
  archive-psx (PSX's official closing file: all listed symbols incl. later delistings = survivorship-free prices
  from now on), archive-snap (Lab radar: scstrade snapshot values of ~380 stocks + EPS quarters = point-in-time
  fundamentals). News/filings/PSX: news loop after 23:30 PKT (`daily`, flag archive:<day>), files in
  state/intraday (cache path list unchanged: changing it would reset the cache), uploaded by pipeline.yml's
  archive step (archive-* -> release 'archive', the rest -> 'intraday'; server_loop.sh the same). Snapshots:
  `archive.snapshots` in underdog.radar -> state/lab/archive -> lab.yml step 'Archive fundamentals snapshots'.
  Local copies kept 10 days. Self-test `archive_tests`.
- PSX's old closing files (before 2020) answered 403 from home on 4 Dec after a few quick requests: do not
  retry or work around it; 2020+ dates worked. scstrade history (2008+) stays the long price source.

## Company story page (built 2 Dec 2026) - Umer: "back story, where they earn, what they own and its value,
plans, a proper background check (FFC is fertilizer but invested in a lot of businesses)"
- `reader.py` VERSION 3 (every cached report is read again once): also sends the standalone profit or loss
  statement, the investment notes (subsidiaries / associates, up to 3 pages), the other-income note, the auditor's
  report, contingencies and credit rating pages (`select`, extra budget 40k chars). New JSON: story, profit_sources
  (source + amount), holdings (name, what, stake, carrying value, listed), assets (main standalone lines),
  background (sponsors, audit opinion, rating, contingencies). Same checks: every number/year must be in the pages.
  `reader.rupees()` turns 'Rs 9,000,000 thousand' into rupees; a bare number without a unit is not trusted.
- `sotd.stake_values`: holdings matched to PSX symbols by name ('Limited/Ltd/Company' removed; exact, or one name
  starting the other with 10+ letters; never one word) and valued at stake % x that company's market value today;
  total vs the company's own market value. d["stakes"], d["defaulter"].
- `note._story_page` = new page before "Business, outlook and risks" (only when the report gave any of it): the
  story so far, where the income comes from (Rs bn), what it owns, investments in other companies (book vs market
  value, sum line), background check (owner, auditor + opinion, rating, claims, PSX defaulter list, free float).
  Notes now have up to 5 pages. Same page for /note requests from the bot chat (stock.yml preview).

## Industry-grade note (built 2 Dec 2026) - Umer: "fine if the report gets large, proper industry grade research,
everything we need to know about a company before investing"
- `deepdive.py` + reader VERSION 4 (extra pages: six-year summary, cash flow statement, segment note, pattern of
  shareholding, board composition, CEO pay, related parties; JSON adds financials {unit, basis, years, rows},
  segment_results, shareholding, governance, industry; every figure must be in the pages sent).
- `deepdive.fin_table`: units read ('Rs in million', "'000"), brackets = negative, years oldest first; checks equity
  <= assets, gross <= revenue, current <= total assets; profit and sales CROSS-CHECKED with PSX's filed figures
  (3%): a standalone table that disagrees is NOT shown (logged); consolidated tables shown labelled as group.
  `ratios` (margins, ROE, ROA, debt/equity on borrowings, current ratio, interest cover, cash from operations /
  profit, free cash flow, payout), `cagr`, `dividends` (% x face value, payout, latest year 'so far'), `peers`
  (largest same-sector stocks, scstrade snapshots), `checklist` (OK / Watch / Flag by stated rules of thumb; only
  the price-trend rule is tested; never a rating), `sponsor_share`.
- Note pages now (up to 9): summary, Before you invest: checklist, financials (PSX), financial analysis (multi-year
  statements, ratios, profit vs cash chart, dividend record, segments), valuation and peers (peer table + median,
  P/E vs own 5-year usual and sector, scstrade ratios; scstrade's debt/equity NOT used: it counts all liabilities),
  technical, story, ownership/governance/announcements (shareholding + bars, board, CEO pay, related parties,
  latest PSX filings via psx.company), business/outlook/industry/risks + disclosures (height from the text).
- sotd.collect adds fin, val_hist (trailing P/E now from research.valuation, state/stock_pe.csv usual, sector
  median now/usual), peers, filings. PSX profile retried 45/60/90 s (2 Dec: PSX dropped GitHub's connections for
  minutes; preview #145 built nothing).
- FFC review fixes (2 Dec): `deepdive.jumps` / `jump_note` (equity +60% in a year = merger, acquisition or new
  shares: FFC FY24 FFBL merger +113%; growth marked Info and a red line on the analysis page); P/E wording by
  direction (FFC usual 3.7 is real: scstrade group EPS, 2022-23 P/E 3-4); margins chart when no cash flow;
  `reader.is_filler` drops title-only / pointer governance rows (also at render time for cached reports);
  sponsor share matches the parent's name; peers' "Cons" stripped; story page assets in two pairs when no income
  table. Windows Bash tool collapses "\\" in heredocs: write Python edit scripts with the Write tool.

## Karachi Stocks source (built 7 Dec 2026) - `sources/khi.py`, `docs/khistocks.md`, Umer: "use it A to Z"
- Business Recorder's www.khistocks.com mapped section by section (docs/khistocks.md: every endpoint, field, use and
  what is NOT used). CodeIgniter + Cloudflare; data tables are DataTables POSTs (draw/start/length=-1, from/to
  YYYY-MM-DD) where each filter's "everything" value is 'all' (symbol=all, index=all, id=all): one request = whole
  market. Headers X-Requested-With + Referer. BREAKER key 'khistocks' (3 fails 30 min, 403 = 6 h), 0.8 s gap, memo
  TTLs, failures not cached. Tested from the dev container only: GitHub's servers may get Cloudflare 403 (ksealert).
  Company figures are STANDALONE; group names skip comparisons, cards say "company-only figures". Credit
  "Karachi Stocks (Business Recorder)". Config `khistocks:` enabled + brokers/context/lab/sotd/fair_value/trade/archive.
- Uses: broker notes merged with KSE Alert (`brokers.reports`); snap `khi_market` every 2 h (BRIndex100/30 P/E vs
  own history since 2020, leverage MTS/MFS/futures, breadth, PKRV, KIBOR, USD commodities) -> `context.py`; Lab
  dossier + card panel "Long record and positioning" (10-year ROE, profit CAGR + loss years, OCF/profit, borrowings
  = interest-bearing debt / equity (the site's D/E counts all liabilities: FFC 223% vs 59%), dividends since 1999,
  MTS / futures OI / MFS / delivered %, book value), scstrade EPS cross-check 3% -> data-check notes, announcements
  when PSX filings fail; SOTD: `deepdive.fin_from_khi` 8-year statements (only if PAT / sales match PSX 3% + equity,
  gross, current checks), long-record bullets, BR brief link, face value; `fairvalue.with_market_rf`: 10-year PKRV
  only when SBP's 10-year PIB is missing (labelled PKRV; also pf engine / cma); trade card rows "Leverage" and
  "Order flow today" (quote-rule buy share, VWAP, bid/ask sizes; NOT tested); daily `archive-khi-*.csv.gz` in the
  public 'archive' release (MTS, MFS, futures OI by stock, settlement, P/E, breadth, rates, commodities, fund NAVs,
  research titles) = history for future tests. `runner._screener_probe` also stores snap `khi_probe` (are the
  site's KSE-100 constituent quotes live, with volume?) before it is ever used for intraday volume.
- Not used on purpose: rupee gold/silver, the site's D/E and beta, signals from leverage / order flow (untested).
- Self-test `khi_tests` (prefix khistocks:, offline).

## Main-channel editor (built 2026-11-11) — AI tuning from the first live day
- Evidence (10 Nov 2026, from `state.json` headlines + raw run logs): 14 news posts on the channel, ~4 worth it.
  Failures: same event from 2-3 outlets (petrol cut BR+ARY, Saudi fund BR+Minute Mirror), weak sites (Investify,
  Pkrevenue daily price page, ABP Live, Pakistan Observer, Bloom Pakistan, UrduPoint), speculation ("petrol to
  drop to Rs338 tonight"), ceremonial ("envoy outlines priorities"), Bol News "PSX nears 97,000" with the index at
  179,000, 4 fuel posts in one run, and AI number-check failures still posted with rule text.
- `editor.py` gates every instant item: `before_ai` (trusted source regex `editor.trusted_sources` or official;
  `index_conflict`: a 5-6 digit level near KSE/PSX/index words, no forecast words, must be within 10% of the
  current/previous/last-5 closes; `max_per_topic_day` 3, score-10 exempt), then `analysis.analyse(..., posted=
  editor.posted_list(state))`, then `after_ai`: not relevant / stale / kind != news / `same_event` / materiality
  < `min_materiality` (4) / not confirmed unless materiality 5. No AI (`analysis.last_status` unavailable or
  error): only official or score >= 10 and no post on the topic within `topic_gap_hours`. check_failed -> admin.
- AI prompt adds `confirmed`, `materiality` 1-5 (rubric in ANALYSE) and `same_event` (must quote an ALREADY
  POSTED line; validated against the list). Data alerts are recorded too (`editor.record_alert`, ALERT_TOPIC map)
  so news about an event already shown as a card counts as the same event.
- State: `posted` (3 days) and `news_log` (400 rows: ts, t, s, sc, topic, d=posted|admin, why, mat, conf, kind,
  lvl) in the PUBLIC state branch: review decisions any time from
  raw.githubusercontent.com/4umr/psx-news-pipeline/state/state.json. Admin chat items carry "Kept off the main
  channel: <reason>". 23:45 report adds "Main channel news: N posted, M kept for you (reasons)".
- First live day (11 Nov): 5 news posts (Hormuz, OGDCL discovery, ADB $500m, petrol cut twice), 22 kept for admin.
  Fixes: `editor.burst_hours` (2): a second post on a topic within 2 h needs materiality 5 (AI same_event missed the
  ProPakistani + The Nation petrol posts 10 min apart); PSX filings were batched (30 min; replaced 14 Nov by
  the 17:30 "Company filings today" card, see R&D fixes) because the every-minute loop produced ~20 "1 new
  filing on PSX" cards a day. Lab ran on time 18:20 (5 calls, 5 cards, admin chat).
- Replay test: `python -m pipeline review --hours 36` (workflow `review.yml`, manual, uses the Gemini key, reads
  the state branch, sends/saves nothing): runs the last hours' candidates in time order through the same gates
  with a simulated posted list (`editor._clock` set to each item's time) and prints a table + RESULT.
- Raw run logs readable in the in-app browser (signed in): github.com/4umr/psx-news-pipeline/commit/<full sha>/
  checks/<job id>/logs redirects to the blob; job id + sha from the public API /actions/runs/<id>/jobs.

## Official data cards (built 2026-11-11) — new sources, one infographic per release
- `sources/official.py` readers (each returns None on fetch/layout problems and has its own sanity checks):
  `fuel_prices()` PSO price page (psopk.com/en/fuels/fuel-prices: "Effective From" + PREMIER EURO 5 = petrol,
  HI-CETANE DIESEL EURO 5, SKO, LDO); `remittances()` SBP `assets/document/Homeremit_Arch.xlsx` (sheet "July 2018
  onwards", first row under "Country" = total, column labels are dates or 'Oct-26'/'Sep-26R'; needs openpyxl);
  `bop()` SBP `Balancepayment_BPM6.pdf` page 1 in pypdf layout mode (title month, "Items" header + FY label row:
  the year-to-date heading spans the last two columns; exports - imports must equal the trade balance);
  `auto_link()` + `auto_sales()` PAMA monthly "Production-Sales-<Month>-<Year>.pdf" (layout mode; every company
  has a Prod row and a Sale row with last year's months + cumulative, then this year's; company rows on the car
  page must add up to PAMA's TOTAL CARS or nothing is posted). GROUPS maps rows to INDU, HCAR, SAZEW, MTL, AGTL,
  ATLH (+ Pak Suzuki, Hyundai Nishat, unlisted). PAMA excludes Kia, Changan, MG (said on the card).
- `official.py` watchers, called in full passes (`runner`: "official data"): fuel every 20 min, remit/bop hourly,
  autos every 2 h; state in `state.data["official"][name]` (checked, key, data, fails). First sighting is silent
  unless the file's Last-Modified is under 3 days old; fuel always needs a previous list to show the change.
  8 failures in a row -> one admin note; >30% fuel move or >45% remittance MoM -> admin "data check", not posted.
  Config `official_data:` switches each one. Test: call `official.WATCHERS` functions with a fake old state.
- All four sites answer from GitHub's servers (checked with `.github/workflows/probe.yml`, a push/manual probe
  whose results are public run annotations: `/check-runs/<job id>/annotations`). SBP rejects HEAD requests (403).
- NOT available: APCMA publishes no despatch data on its site; NFDC site unreachable; OGRA/NEPRA/Finance pages
  answer but are not parsed yet (PSO covers fuel prices).

## Intraday snapshots (built 2026-11-10, first data 2026-11-11) — the dataset nobody else has
- `intraday.py`: every pass in market hours (Mon-Fri 09:15-16:45) appends changed rows of scstrade daily
  activity (time, sym, last price, cumulative volume, high, low) + the KSE-100 level to
  `state/intraday/YYYY-MM-DD.csv`; `housekeeping` gzips finished days (yesterday, or today after 17:00) and
  keeps 10 days. `scs.daily_activity()` is memoised 30 s so a pass downloads it once.
- Workflow: the pipeline cache now holds `state/state.json` + `state/intraday`; the "Archive intraday data"
  step uploads each finished day once to the GitHub release **`intraday`** (assets named YYYY-MM-DD.csv.gz,
  public URL https://github.com/4umr/psx-news-pipeline/releases/download/intraday/<file>). Nothing reads
  it yet: after ~3 months, test early unusual volume / opening gaps with the usual backtest discipline.

## Research round 3 (2026-11-10): `edge.py` — results season and dividend calendar, tested 2018-2026
- `peer_results` (sector peers strong -> laggard 5 sessions before its own results): NO edge (design half -1.4%).
  `peer_results_risk`: nothing. `div_runup` (sell before ex-date) +0.2%, `div_capture` (collect the dividend at
  the ex-date close, adjusted return includes it) +0.4% vs similar, t 2.1, 7/9 years up: real but under our
  0.75% bar after costs -> not live; good content ("stocks do not fall by the full dividend").
  `runup_momentum` (up 15%+ in 20 sessions before results): the opposite of "sell the news": +1.6% over 60
  sessions, both halves positive, but median negative, beat 43%, design-half t 1.0 -> candidate, NOT live.
- **`peer_spillover` = the finding, but weak.** The day a sector's season tally first reaches 2+ reported with
  2 in 3 strong (EPS +50%/turnaround), the sector's liquid stocks still to report within 14 days lagged similar
  stocks over the next 10 sessions. Idea was tested as a long and came out reversed, so it is a WARNING rule
  (kind risk, h 10, live). On the Oct-16 data files it looked strong (-1.4%, t -4.1); on data refreshed 2026-11-10
  it is -0.6%, t -2.6, both halves negative, 62% did worse, median -1.7%, mid caps -1.5% / large caps +0.9%,
  3 of 9 years positive -> "Weak warning". The shrink on refresh is a fragility sign: do not over-claim.
  Live: `swing._spillover_signals`: scs.results (latest 200 only) just says WHICH sectors had a result today; the
  season tally comes from every sector member's own history (`_history`); laggards = members, liquid, not
  reported in 45 days, board meeting within 14 days; `done` key `spill:{SECTOR}:{date}` = once per 45 days;
  no signal if the tally was already strong before today. Replay on 2026-10-29 showed sane tallies (16 cement
  reported, 5 strong etc.).
- Same re-test switched `pre_results_risk` OFF (Weak warning -> Not a warning) automatically.
- Scratch evaluation without downloads: build df from data/history.csv.gz + state/meta.json, `backtest.forward`,
  `edge.events`, report every horizon and both halves (script idea in the 2026-11-10 session; ~4 min).

## Swing research (Phase 1, built 2026-10-16) — PRIVATE, admin chat only
- Workflow `.github/workflows/swing.yml` (Mon-Fri 17:40 PKT + catch-ups 19:40 and 08:10; manual: swing / swing --force /
  backtest --send). Data in Actions cache `psx-swing-v1-*` + **encrypted** backup branch `swing-data` (openssl, key = bot
  token) because the signal log is private and the repo is public. Separate from the news pipeline.
- `prices.py` price database: scstrade `MS_HistoricalPrices` per stock (history back to 2018), daily append from daily
  activity. Adjusted for dividends/bonus/splits via PSX reference price: ref = close - change; ratio ref/prev close
  (consecutive sessions only, <0.997) = ex-date factor. PSX price limit: 5% until 2020-01-20, 7.5% until 2024-06-10, then
  10% (or Rs 1). Live file `state/prices.csv.gz` (~460 days), full history `data/history.csv.gz` (local, gitignored).
  `meta()` shares/free float from PSX company pages (monthly) -> size tiers by market-cap rank: Large 1-30, Mid 31-100,
  Small 101-200, Micro 201+. Liquidity floor `swing.min_adtv` Rs 10m/day.
- `earnings.py` results history per company (scstrade `MS_Announcements` with par=SYMBOL, back to ~2010): YoY on the same
  label (1Q/HY/3Q/FY/CY + yy), classes big_up/up/flat/down/big_down/turnaround/to_loss. `EVENT_SIGNALS` rules.
- `signals.py` price rules (point-in-time) + `backtest.py` (entry next open, skip if locked up all day, costs by tier for
  ideas only, edge vs same-tier liquid stocks same day, t-stat on daily means, year by year). `python -m pipeline backtest`
  -> `out/backtest/*.png|csv` and `pipeline/swing_stats.json` (track record shown on live cards; committed).
- **Findings (Jan 2018-Oct 2026, 481 stocks, ~21k trades):** price patterns (breakouts, 52w highs, upper circuits,
  dip buying, accumulation, RS, washout) = NO edge after costs vs similar stocks. Buying before the close looked good only
  because of locked upper-circuit stocks (cannot be bought). WORKS: `results_momentum` (EPS +50% YoY or turnaround AND +3%
  on results day, mid/small caps, hold 60 sessions: +6.2% vs similar, positive all 9 years, but only 50% beat; median
  +0.5%) and `results_reaction` (+5% on results day, 60 sessions: +5.0%). Weak warnings: `lower_lock` (58% did worse
  over 2 weeks) and `pre_results_risk` (board meeting within 7 days after a bad last result). `results_drop` not live.
  Mid/small filter was chosen after seeing data: live tracking must confirm. Do not over-claim.
- `swing.py` daily scan: live rules -> log in `state/swing.json`, `_track()` follows each signal to its horizon vs
  same-tier peers; Radar card + Tracker card (`cards.swing_cards`) + text to admin. Sent only if new/closed signals or Friday.
- No Gemini/AI text in this feature (user asked "no AI traces"): plain rule-based wording only.

## Phase 2 (built 2026-10-16): results edge everywhere + self-checking automation
- `earnings.assess(sym, label)` / `eps_line()`: same-period-last-year EPS for ANY company from scstrade history
  (quarter for 1Q/HY/3Q, full year for FY/CY; `norm_label` maps CY-24, 9M-26, 1HY26...). Used by:
  `watchers.corporate_results` (intraday public post now shows YoY + price move for all companies; plus private
  "Results hit" admin alert for liquid stocks with EPS +50%/turnaround), `briefs.results` (18:30 tracker for all
  companies, reaction on the day, season tally). Old `eps_yoy` (PSX page, FY only) is no longer used there.
- `watchers.psx_filings`: rotation now covers KSE-100 then every liquid stock (avg value >= swing.min_adtv via
  `avg_values()` = recorded volumes x price). Insider/material filings logged to `state.data["events"]` with price
  (for a future backtest: PSX pages keep only ~5 recent filings, so history must be collected).
- Sunday PUBLIC cards from `swing.weekly()` (workflow 18:00/20:00 PKT Sunday): "Mid & small caps this week" (liquid,
  market-cap rank 31+, adjusted week returns, value traded vs usual, big moves with no PSX filing in 2 weeks) and
  "Results week ahead" (board meetings next 7 days, liquid stocks, last result vs a year ago). Data only, no calls.
- `education_card` (out/backtest/education.png): public-ready lesson from the backtest; NOT auto-posted (owner decides).
- Robustness (user asked "error proof, accurate in future"): Saturday re-test (`backtest --notify-changes`) refreshes
  `state/swing_stats.json`; `swing.active_rules()` uses only rules whose latest verdict is in `backtest.ACTIVE`;
  `_monitor()` warns at 20 live cases and auto-pauses at 40 if the live record is the opposite of the backtest;
  `_band_ok()` pauses circuit rules if PSX changes the 10% limit; `prices.update_live` never saves partial downloads
  (attrs["stale"] -> admin note); backtest never uses an unfinished session; workflow failure -> admin message;
  fresh-start / missing data / all-rules-off -> admin note. Drill script idea: simulate scs._post=[] etc.

## Phase 3 (built 2026-10-16): why is it moving + data hub website
- `watchers.stock_moves` now covers KSE-100 + watchlist + every liquid stock (avg value >= swing.min_adtv), and
  `move_reasons()` adds the public reason: results today (with YoY), a PSX filing since yesterday (NOISE filtered),
  or a headline from the last 24h matching the ticker (case-sensitive) or the two-word company name (`_core_name`;
  single words like 'Punjab' gave false matches). Else "No company filing or news found so far".
- `site.py` + `python -m pipeline site` -> static site in out/site: index (screener: search, sector/size/liquidity
  filters, sortable), s/SYMBOL.html (returns, 12-month adjusted SVG chart, key facts, board meeting, book closures,
  results vs a year earlier), results.html (next 14 days + last 14 days), about.html. Public data only.
  Built in swing.yml after each scan; deployed by the `deploy` job (actions/deploy-pages, continue-on-error) to
  https://4umr.github.io/psx-news-pipeline/ once Pages is enabled (Settings > Pages > Source: GitHub Actions).
  Build raises on bad data -> previous site stays; admin told. Local preview: .claude/launch.json "site" (port 8765).
- Face value IS on PSX pages since Nov 2026 (`psx.equity`, stored in meta): the Sunday payouts card shows rupees and
  yield; the website still shows dividends as % of face value.

## Phase 4 (built 2026-10-16): research round 2 with a design/test split
- Verdicts now require the rule to work in BOTH 2018-22 (design) and 2023-26 (test) (`backtest.SPLIT`); report cards
  show both halves. `research.py` EXTRA_SIGNALS: earnings momentum (streak, acceleration), dividend raise, valuation
  (trailing P/E from results history: ttm = YTD EPS + last full year - YTD a year earlier; `research.valuation`, no
  P/E within 2 years (520 sessions) of a split/bonus because announced EPS mixes share counts, e.g. SYS 2025 split),
  sector flows (`flows.py`: weekly foreign + mutual fund net/gross by sector from scstrade, back to 2019).
- Result: ONLY `earn_accel` (EPS growth >= +20% and >= 30 points faster than last quarter, previous >= 0; +3.0% vs
  similar over 60 sessions, +2.3%/+3.5% in the two halves) is new and live. Sector flows: no edge. Cheap P/E worked only
  since 2023 (regime) -> rejected. Expensive+worsening failed after the split guard -> auto switched off, live=False.
- Live DB now keeps 800 days (one-time backfill in `update_live`); the valuation rule refuses to run with < 2 years.

## Phase 5 (built 2026-10-16): portfolio test, data fixes, analyst expectations
- `portfolio.py` (run inside `python -m pipeline backtest`, card `portfolio_card`): N equal slots, buy next open,
  full cost at entry, hold rule period, idle cash earns 0. Result 2018-2026: 10 slots +18.1%/yr, max fall -35.7%;
  KSE-100 (price, no dividends) +17.4%, equal-weight liquid +12.5%. Stop-loss -15% HURT (14.8%). 2025 lagged badly
  (+5.9% vs KSE +48.8%: large-cap rally). Honest framing: a way to pick mid/small caps, not a market replacement.
- `prices.adjust` fixes: (1) the source 'change' field can be wrong for weeks (STPL 2018: ref ~9 vs close ~17):
  a reference price is only trusted if the close is inside the price band around it; (2) splits happen across
  trading suspensions (SYS Jun 2025): across a gap, factors are accepted for liquid stocks (avg value >= Rs 5m).
  Portfolio entry also skips impossible overnight jumps. After fixes only 2 suspicious moves in liquid stocks.
- `expectations.py`: parses results previews ("EFERT is expected to post EPS of PKR6.58 in 3QCY26") from all news
  (+ Trade Chronicle feed + Google query), stores `state.data["expect"]` (180 days); 1Q/2Q/3Q -> 1Q27 style labels,
  4Q -> FY/CY label compared with the quarter EPS. Shown as "beat/missed expected EPS x (source) by y%" in the
  intraday results post and the Results Tracker highlights. Coverage is thin (about 1-2 previews a week).

## Phase 6 (built 2026-10-16): valuation, market health, payouts, sector results, MPC poll
- scstrade `bm_bc_exp` (book_closures 'date') is the EX-DATE ("xDate" on the page), not the book closure start:
  labels everywhere now say "ex-date (buy before this date to receive it)".
- `research.sector_pe/save_sector_history/sector_table`: weekly median trailing P/E per sector of liquid stocks
  (>= 3 stocks), history saved by the Saturday re-test to `state/sector_pe.csv` (cached + backup).
- Website: P/E column in the screener, P/E line on company pages (or why not: loss / split-bonus in 2 years),
  new sectors.html (P/E now vs usual since 2018, "cheaper than x% of weeks").
- Sunday album (`swing.weekly_extras`, each card independent, failures -> admin note): Market health (share of liquid
  stocks above 200-day average, 1-year line, 52-week highs/lows this week), Payouts coming up (ex-dates next 15
  days, liquid first), Results by sector (only if >= 8 results that week), Sector valuations (first Sunday of month).
  Week return everywhere = this week's close vs last week's close (adjusted).
- `watchers.mpc_poll` (runner, every run): anonymous channel poll 2 days before each MPC (>= 10:00, max 3 tries);
  after the decision closes it via stopPoll (waits for the new rate, or the evening after if unchanged) and posts
  how the community called it. `Sender.send_poll/stop_poll` (InputPollOption format).

## Data sources that DON'T work (don't retry)
dps.psx.com.pk/announcements POST (403), SECP & IMF sites (403), APP feeds (403 from GitHub), Profit/Mettis RSS (404),
Yahoo `^KSE` (no data). Gold per tola: sources disagree — intentionally not shown. MUFAP and NCCPL (403 from home
AND GitHub, Cloudflare, 4 Dec 2026), eipo.psx.com.pk (JavaScript only), OCAC statistics (answer, but monthly sales
PDFs are ~2 months late: news reports come within days).

## Dev gotchas
- Windows + Git Bash: long heredocs with Python often fail ("unexpected EOF") → write a script to the scratchpad and run it.
- Test locally with `--dry-run`; delete `state/state.json` + `out/` before committing (gitignored anyway).
- Before pushing: `git pull --rebase origin main` (keepalive may commit). From 2026-10-16 Umer asked for "no AI traces":
  no Co-Authored-By trailer in commits, nothing AI-sounding in outputs.
- Verify on GitHub via public API: `https://api.github.com/repos/4umr/psx-news-pipeline/actions/runs` (+ `/jobs`); view step logs in Chrome.
- Requirements pinned with `~=`; Actions use checkout@v4 / setup-python@v5 / cache@v4 (Node 20 warning is harmless).

## User preferences (important)
- **Free only** (no paid APIs/LLMs). Telegram (WhatsApp API is paid/ToS-risky).
- Wants: instant/fast news, everything shareable to WhatsApp, image cards, clean friendly design, **no hashtags**,
  visible links, disclaimer "info only, not investment advice", proactive ideas that give an informational edge.
- Wants things to run unattended and robustly; prefers I do the work (incl. via his Chrome) over long instructions.

## Open items (as of 2026-10-16)
1. **Admin channel id**: CONFIRMED SET in GitHub secrets (2026-10-16 live run). Earlier note: Umer had to create a private Telegram channel, add the bot as admin, run `chats`, and put the id
   (starts -100) into the `TELEGRAM_ADMIN_CHAT_ID` secret, then run `test --admin-only`. Not confirmed done: until then the raw
   headline feed, "Unconfirmed" items, health warnings and the 23:45 report have nowhere to go (check the Telegram channel/logs).
2. **cron-job.org** 2-minute trigger (POST `https://api.github.com/repos/4umr/psx-news-pipeline/actions/workflows/pipeline.yml/dispatches`,
   headers Accept `application/vnd.github+json`, Authorization `Bearer <fine-grained PAT, Actions RW, this repo only>`,
   X-GitHub-Api-Version `2022-11-28`, body `{"ref":"main"}`) -> faster news + smoother intraday charts. Not done.
3. Waiting on Umer: channel invite link (`brand.channel_link`), **watchlist** stocks (5-10 symbols + alert % in `watchlist:`),
   real logo as transparent PNG -> `assets/logo.png`.
4. Gemini key was once pasted in chat (exposed); Umer said he added a key to GitHub: remind him to confirm it is a NEW key
   (old one deleted at aistudio.google.com/apikey). Never use/enter keys myself (rule); never echo secrets.
5. Watch the first days of live AI posts: read GitHub run logs (kept off main channel / "AI summary failed the number check"
   / "Unconfirmed" lines) and Telegram output; tune `impact.py`, `analysis.py` prompts, `config.yaml` (topics, exclude_titles).
6. Ideas not built: QR/join link on cards, weekly poll before MPC, web archive page (GitHub Pages), Urdu summaries,
   Sunday "Learn" explainer card, dividend/book-closure tracker, cron-job.org.
7. Rupee 1-month move tile on the macro dashboard appears after ~20 days of recorded SBP interbank rates (`hist.usdpkr`).
8. Swing Phase 3 ideas (not built): director-dealing backtest once `events` has ~6 months, GitHub Pages screener,
   intraday early movers (needs cron-job.org), dividend calendar, KSE-100 recomposition preview. Post education card?
   Check the first live swing runs (`swing.yml`), Sunday public cards and the admin chat output.

## Phase 7 + live verification (2026-10-16)
- GitHub Pages ENABLED (Source: GitHub Actions) by me in Umer's Chrome with his OK. Site live:
  https://4umr.github.io/psx-news-pipeline/ (deployed by swing.yml `deploy` job; `if: always()` so a later
  failing step can't block it).
- First live swing runs exposed workflow bugs, fixed: backup `ls` of not-yet-existing files killed the step (bash -e);
  Telegram curl steps failed with exit 3 (bot token secret likely has trailing whitespace): secrets are trimmed with
  `tr -d '[:space:]'` and curl ends `|| true`; caches now use whole folders (`state`, `data`) because changing
  the path list changes the cache version (silent fresh start). Backup tar = all of state/ except state.json/.bak.
- CONFIRMED 2026-11-12 with `python -m pipeline whereis` (lab.yml menu; prints chat type/name, never full ids, and
  sends a test note): bot @Newsfunnel_bot; TELEGRAM_CHAT_ID = channel "News Feed"; TELEGRAM_ADMIN_CHAT_ID = Umer's
  private chat with the bot (he sees it there); TELEGRAM_RESEARCH_CHAT_ID not set (lab cards fall back to admin).
- Company pages: `site._quick_check` (profit trend last 4 results, profitable years, dividend years, P/E vs sector
  and own usual P/E from `state/stock_pe.csv` (Saturday re-test, 5-year weekly median), 200-day trend, 12-month high,
  liquidity, PSX defaulter flag from "(Defaulter)" in the company name). No EPS growth line on purpose: bonus
  issues make multi-year EPS not comparable.
- Private radar `swing.plan_check`: slots in use vs `swing.plan_slots` (10), new ideas vs free slots, holding
  periods ending within 5 sessions, results due for open ideas (board meetings).

## Stock of the Day (built 2026-10-17) — PUBLIC, every day 18:00 PKT
- Umer's decisions: read annual reports (Gemini), every day, 18:00, straight to the main channel.
- Workflow `.github/workflows/stock.yml` (18:00 + 20:00 catch-up; manual: sotd / sotd --preview + symbol). Restores the
  swing cache read-only (prices etc.) and its own cache `psx-sotd-v1-` (path state/sotd) + plain backup branch `sotd-data`.
  Builds + deploys the website too; swing.yml also restores state/sotd before its site build and removes it before saving.
- `sotd.py`: queue = KMI-30 first then KSE-100 (`psx.index_members`, XD/XB suffixes stripped), no repeats per round,
  largest first, no same sector twice in a row, results in last 3 days first, results due within 2 days later.
  18:00 run waits if the annual report could not be read (admin note); the 20:00 run publishes with PSX numbers only.
  `_result_lines`: ALL financial figures from the PSX company page (scstrade EPS can be consolidated while PSX is
  standalone: LUCK FY26 60.78 vs 31.83). Latest period chosen with the company's year-end month (June FY: "Q3 2026" is
  older than "2026"). Multi-year charts use profit, not EPS (bonus/split). `_prune`: pages 2+ deleted after 30 days (PDF kept).
- `psx.profile()`: description, people, address, website, registrar, auditor, year end, annual/quarterly tables
  (Sales or Mark-up/Total Income for banks, Profit after Taxation, EPS; Rs thousands), ratios, shares, free float.
- `sources/reports.py`: financials.psx.com.pk `annQtrStmts.php` (name=get_comp_data, smbCode) lists every annual and
  quarterly report since ~2013; PDF via lib/DownloadPDF.php?id=.
- `reader.py`: picks ~30 relevant pages (profile, chairman/directors' report, plants, subsidiaries, segments, outlook,
  balance sheet; scoring by keywords, number-heavy pages penalised), one Gemini call (timeout 240s), JSON with page
  numbers; every sentence's numbers AND years must appear in the pages sent (`numbers_ok` + `_years_ok`), advice dropped.
  Cached per report id in state/sotd/reports. No local Gemini key: test with `sotd --preview` on GitHub (the run log
  prints "ANNUAL REPORT SUMMARY" JSON; preview goes to admin only and never to the website).
- Logos: `assets/logos/SYM.png` = 58 logos reviewed by eye (2026-10-17); automatic picks were wrong for some
  (product brands, award badges, group logos), so only reviewed files are used; others get drawn initials.
  `logo.py` fetcher is a review helper (`_LOOSE` flag), not used at publish time.
- Format (Umer, 2026-10-17: "brokerage house type, human made, professional", then "3 pages, clear, not merged"):
  `note.py` = sell-side style research note, A4 pages at 150 dpi (1240x1754), DejaVu Sans (ships with matplotlib;
  runners have no Arial). Posted as an album of page images + the same note as a PDF (`Sender.send_document`),
  NO links in the post, NO rating/target. Page 1: header band, title + factual headline (FY profit change, from PSX)
  + subhead, sidebar (key data, price performance vs KSE-100, 12-month chart, management), main (overview ending on
  a whole sentence, business mix, latest results, outlook). Page 2: financial summary, recent quarters, sales and
  profit bar charts, track record, balance sheet (only clean figures: `_figure`), coming up. Page 3: operations
  (generic "Pakistan" row dropped), capacity, group companies, milestones, outlook continued, risks, disclosures.
  No annual report read -> 2 pages, disclosures on page 2. Files: published/SYM-1..3.png + SYM.pdf + SYM.json.
  Old 7-card `cards.sotd_cards` is no longer used. Reader prompt VERSION 2 (short items, history milestones,
  standalone balance sheet figures); cache file name includes the version.
  Website: r/SYM.html (all sections with page refs + page images + PDF download) and stock-of-the-day.html archive.

## Research 8 Dec 2026: dividends, 20-day, magnets, deals, distressed assets, smart money
- Docs: docs/dividends-and-magnets.md, docs/distressed-assets.md, docs/smart-money.md; scripts in research/
  (dividends_magnets, distress, smart_money). Local data kept for later tests (gitignored data/): history_2010.csv.gz
  (+ .sectors.json, 477 stocks 2010-2026), khi_fin/ (Karachi Stocks 10-20 year statements, 335 companies),
  flows_by_type.csv.gz (NCCPL weekly flows, 9 investor types x 10 sectors, 2019-2026), khi_stock/ (MTS, futures OI
  since Apr 2021, delivered % since 2016; 194 liquid stocks).
- MAGNETS: no level pulls the price (20/50/200-day, volume peak, 52w VWAP reached LESS often than a mirror level;
  round numbers equal; gaps above filled 55% vs 48% but no return edge). `ta.MAGNET` / `MAGNET_SHORT` on cards,
  note, AI dossier. 20-day: above a rising one +0.7% / below a falling one -0.6% (14/17 yrs, below costs) =
  `ta.MA20`, sma20 + open_gaps in `ta.read`.
- DIVIDENDS `divrecord.py`: raise 10%+ +2.5% (both halves), two years without -2.3% (weak warning), skip NOT
  reliable, growth per original share (bonus counted). Lab dossier + card panel "Dividends and deals", SOTD.
- DEALS `deals.py` + reader v5 (deals, deal_plans, segment basis/year): note page "Earnings mix, deals and plans"
  (segment revenue / profit shares, standalone income sources, deals done, stated plans, PSX deal filings 3 yrs,
  deal news 12 months; untrusted news marked unconfirmed; nothing predicted).
- DISTRESSED `distress.py` (evening Lab, config lab.distress, card underdogcard.distress_card): asset-heavy (fixed
  >= 50% of assets) + 2 of 4 signs (loss, EBIT < finance cost, borrowings >= equity, current ratio < 1). Tested a
  value trap as a group (-6.3% a year, median -18%); negative equity -20% a year; P/B <= 0.5 a lottery. Checks:
  balance 1%, current assets >= their parts (KEL 2024 unit slip), statements must be the LATEST announced year
  (CNERGY / PIBTL / ASTL FY25 losses vs FY26 profits refused), EPS vs scstrade or the announcement (3%), shares
  from snapshot 'nos' (mn; snapshot mktcap is Rs bn rounded: never for shares). Cache state/lab/fin weekly.
- SMART MONEY `smartmoney.py` (swing.scan, config smart_money): following foreigners / institutions does NOT work
  on PSX (after heavy foreign selling +9.3% vs +3.4% after buying, 12 weeks); retail-in / institutions-out not a
  trap. Live rule = 15%+ rally in 20 sessions + futures OI +0.5 days of value traded (-1.3% over 3 months, median
  -6%, both halves, weak warning); MTS shown as context (not a warning when tested); Friday investor-type flows
  with the tested facts. Alerts scored at 20 sessions (`smart` in swing state). Self-test research_tests.
- Second GitHub repo: NOT needed (Umer asked 8 Dec): public repo minutes are free, two always-on loops double the
  Actions-terms risk and split the state (duplicate posts); the backup host is the Oracle server + lease hand-off.

## 5-year winners study (8 Dec 2026) - `docs/five-year-winners.md`, `research/five_year/`
- Umer: "FFC 5 years ago made ~10x with dividends; how to find the next one?" Cohorts Dec 2010-2021, 1,139 cases,
  point in time. FFC Dec 2021 = top 7% on score (rank ROE5 + E/P + D/P): EPS x3.16, P/E x1.79, dividends x1.84 =
  10.4x; market (size-weighted) 4.2x. Score best fifth +38% vs median stock, lost money 15% vs 44%, top 20 beat
  the market 12/12 cohorts (~+32% / 5 years, both halves); momentum and growth did NOT pick 5-year winners; 10x
  cases are not predictable (as many in the worst fifth as the best). Cards sent once via outbox (8 Dec);
  not a live feature.

## Full system check 2026-12-09 (Umer: "check all systems a to z, apply fixes")
- Evidence: last 40 workflow runs green, selftest passes, pyflakes finds no undefined names, all workflow YAML and
  .sh files parse, 14 of 16 news feeds fresh (Trade Chronicle times out often, PBS posts weekly), state saved every
  few minutes, KSE-100 closes recorded through 8 Dec, ~690 passes a weekday, AI 13 requests / day, no watchdog restarts,
  scheduled backstop runs (Lab, Swing, SOTD at 05:16-06:10) correctly did nothing ("already done" / "outside window").
- Fixed: (1) selftest muted only INFO, so its made-up warnings ('PBS trade: exports - imports != balance' with a
  -4,000 deficit, 'source paused ... x') sat in the public run log looking real: now everything below ERROR is muted.
  (2) `runner.sub`: on an MPC day SBP is no longer skipped while its breaker is paused (3 slow answers = 10 minutes
  without SBP exactly when the rate decision is out; SBP answered 'too slow' 5 times in one hour on 9 Dec).
- Known, not fixed: the daily 'errors' stat counts slow sources (SBP, Trade Chronicle), not crashes (comp_errors is
  empty); audit.py reads `briefs` that keep only the latest date, so it is only meaningful for the current day;
  `max_per_topic_day` 3 keeps later Afghanistan-Pakistan strike headlines off the channel (admin gets them).
- 9 Dec 2026 (SYS research request): Stock of the Day had published NOTHING on 8 and 9 Dec. `sotd.collect` had a local
  `from . import divrecord, earnings` (added 8 Dec) that made `earnings` a local name for the whole function, so the earlier
  `earnings.assess` raised UnboundLocalError for every stock; runs stayed green. Fixed; the no-report admin note now carries
  the error and says when every stock failed the same way. AST check for names used before a later local import in the same
  function: only this case. Also: khi.financials skipped sections whose year list differs (IndexError for SYS), report
  listing retried 3 times (financials.psx.com.pk flapped 200/502), `trade` command logs what it sent. sotd-data backup
  tar is 50 MB (GitHub refuses files over 100 MB): prune before it doubles.

## Accuracy work 2026-12-09 (Umer: "what and how can you improve the accuracy ... ok you can do it")
- WHY LIVE CALLS CANNOT PROVE AN EDGE FAST (measured on data/history_2010, liquid Rs 10m+, 2015-26, outliers trimmed):
  spread of excess returns 5.4% (5 sessions), 11% (20), 20% (60). Independent calls for t = 2: a +3% edge needs ~13 /
  54 / 176 calls (5 / 20 / 60 sessions), +1% needs 119 / 488 / 1,587. Grade A makes 4-5 calls a year; the blue-chip AI
  views cover 5 stocks, so 112 daily calls are ~5 stocks of evidence. Backtests are the evidence, live is a safeguard.
- `record.py`: every group now shows the mean with a 95% range, the number of INDEPENDENT calls (one per stock per h
  sessions: `independent`) and a plain verdict ("no proof yet (a +3% edge needs about N independent calls)").
- `trials.py` (`python -m pipeline.trials`): register of tested ideas with the Sidak bar for N trials (t >= 3.47 at
  100, 3.66 at 200, 3.83 at 400; N is an estimate: the notes hold well over 150 ideas). Only earnings growth (t 3.67)
  and Conviction A (t ~6.3 estimated from n 74) clear it; momentum, Core growth, dividend capture do not; results
  momentum / reaction / earn_accel have NO recorded t-statistic: re-test them (scratch scripts were not kept).
- SURVIVORSHIP: PSX's delisting report (psx.com.pk/psx/themes/psx/uploads/Delisted-Report-<date>.pdf, 397 rows) lists 103
  liquidation / default delistings since 2010 (57 in the 2012 clean-up, mostly tiny; liquid ones: Japan Power, Southern
  Electric, Javed Omer Vohra, Beema, Mukhtar Textile) and 110 buy-backs (holders paid out: PMPK, GLPL, Shield). data/
  history_2010 holds 477 stocks, ALL still listed. scstrade DOES serve price history of buy-back delistings (PMPK
  2010-Oct 2025, GLPL to May 2026) but the PDF has names, not tickers: guessed tickers mostly hit other companies
  (INDU, ISL, SAIF are live stocks), JPGL / SEPCO / BEEMA returned nothing. The PSX Data Portal needs a browser.
  Not repaired; next step = a ticker list for the delisted names (browser or archive-psx from 4 Dec 2026 on).
- `smartflow.py`: daily private smart-money entry / exit note (see docs/smart-money.md). Self-test `smartflow_tests`.
- KARACHI STOCKS AS AN EDGE (9 Dec): market-wide delivered share, MTS change, futures OI and the BRIndex100 P/E tested as
  KSE-100 timing signals (research/khistocks/market_timing.py): none works (all |t| < 1 except P/E buckets that
  contradict each other); broker research archive only from ~2022-23 and almost all sector / macro notes. No new
  signal taken; see docs/khistocks.md.


## Validation + trading system (10 Dec 2026) - `docs/trading-system.md`, `research/validation/`
- Umer: "implement those ideas, research more, make the system dependable, a proper trading system to make real money".
- RESULTS RULES RE-TESTED OUT OF SAMPLE (`results_rules.py`, history_2010 + results.csv.gz, same code as the live backtest,
  2011-17 = years the rules never saw): results_momentum 2011-17 -4.3% (n 41; Rs 2m floor +0.5%, n 89), 2018-22 +3.0%,
  2023-26 +6.9%, all +3.8-4.1% (t 1.6-2.7); results_reaction +4.2 / +6.1 / +3.2% (all +4.3%, t 2.1); earn_accel -0.5 /
  +1.9 / +2.7%; Conviction A (Rs 2m floor) 2011-17 +19.5% (n 8), 2018-22 +10.0, 2023-26 +18.4, all +16.0% (n 66, t 3.2 daily,
  3.8 monthly; +6.9% without the 5 best; Rs 10m floor +14.6%, n 43, t 2.1, +0.8% without the best 5). The 2018-26 numbers in
  swing_stats.json carry t 2.1-2.3 (earlier notes said 'not recorded'); none of the plain rules clears the 100-trial bar.
  `learn.py` public lesson corrected (was '+6.2%, 9 of 9 years'). `trials.py` register updated.
- WHAT TO EXPECT (`expectations.py`, Momentum 8 + filter curve): 2018-22 CAGR only 10.6% vs T-bills 9.6% (2010-17 44.2%,
  2023-26 47.3%); bootstrap 3 years: 17% forward case median 1.6x, 14% lose money, 48% see a 30%+ fall. money_study
  systems.csv: Core defensive + results + filter 28.0%/yr, worst fall -26%, worst 3 years -4.9%, halves 31.2 / 25.2 = the
  steadiest combination.
- KSE-100 REBALANCING: `rebalance.py` + `psx.index_table(index)` (dps.psx.com.pk/indices/KSE100 and ALLSHR: price, index
  weight, FREEFLOAT (M) for members, SHARES (M) for all, cap; free float on company pages equals the index figure). PSX
  reviews twice a year (period Sep-Feb -> notice mid-March, effective 1 April; Mar-Aug -> mid-Sept, 1 October; 13 Mar 2026
  and Oct 2026 notices read). The 2012 brochure rules (largest free-float cap per sector + biggest to 100) do NOT reproduce
  the real 1 Oct 2026 list (PRL, NRL, HASCOL, EPCL, DLL, SLM come out 'in', nine smaller members 'out'; liquidity does not
  explain it), so the preview stays OFF (`rebalance.enabled` false). `archive.index_rows` saves both tables daily
  (`archive-index-*`) to fit the real rule after the March 2027 notice. Self-test `rebalance_tests`.
- ORDER FLOW: `archive.flow_rows` saves a compact daily row per KSE-30 stock (`archive-flow-*`, quote-rule buyer share, VWAP,
  hourly volume, closing queue; 170 s limit); test in ~May 2027. Index + flow files are written by `archive.after_close`
  (weekdays from 16:45, once PSX's closing file for the day exists; asked every 10 min; no file by 22:00 = holiday, skipped).
- STARTING PLAN: staged entry with gates (30% of intended money in 3 tranches, Gate A at 3 months + 20 logged fills, Gate B
  at 12 months), kill rules and sizing are in docs/trading-system.md. Not built: fill log buttons in the bot.

## News and what it means (built 9 Dec 2026) - `stocknews.py`, Umer: "add current news of that stock or sectors and
its impact on that stock in research too"
- `newsrisk.check(..., days=30, broad=True)`: company news 30 days (ticker, core name, and the LEGAL name 'Systems Ltd /
  Limited' via `legal_name_rx` / `legal_hit`: 'Systems' alone found world news; 'Elbit Systems Ltd' rejected because a
  capitalised word precedes it and no Pakistan word), sector news of any kind 14 days, peers' items kept as scope 'peer'.
  The 7-day trade-card risk flag is unchanged (computed on the last 7 days only); 'calls for' added to SPECULATIVE
  ("PTA calls for lower telecom taxes" is a request, not a decided change); _JUNK drops data-site pages ("SYS Technical
  Analysis - Systems Ltd").
- `stocknews.build(sym, name, cfg, facts)`: one Gemini research call reads up to 18 headlines against the business facts:
  relevant?, effect (positive / negative / mixed / neutral), size (high / medium / low), why (checked numbers, advice
  dropped), plus a one-line balance. No AI -> headline tone only, said on the page. Untrusted outlets marked unconfirmed.
  Reading, not a tested signal.
- Used by: Stock of the Day note page "News and what it means" (`note._news_page`, before ownership; `sotd.collect` ->
  d["news"]), Research Lab card panel "News and what it means" (`labcard.lab_card` builds d["newsread"] only for cards
  that are drawn; switch `lab.news_read`), deep research reports (SYS 9 Dec: page 7). Self-test `stocknews_tests`.

## /report (built 9 Dec 2026) - `deepreport.py`, Umer: "type /report STOCK in Telegram, get such a report + a short
summary in clear words, nothing AI-sounding"
- Bot chat `/report SYS` (aliases research, deep, r) -> stock.yml command `report` -> `python -m pipeline report --symbol SYS`:
  the Stock of the Day note (sotd.collect + lab.note_analysis, same pages) with a FRONT PAGE "Our read"
  (`deepreport.draw_page`, band "RESEARCH REPORT | ON REQUEST"): call = levels.setup label in words (Buy side / Leaning
  buy / Wait / Leaning sell / Avoid for now), held at Wait when a high-impact negative company story is under 7 days
  old; one-line read (kind of company + price vs the 12-month range); What is good / What to watch (PSX company
  figures, dividend record, balance sheet, chart, value model, news, similar past cases, group vs company-only
  mismatch); What would change the view (board meeting, next result and last year's figure to beat, 200-day average,
  chart zone); 12-month range = profit a share x the stock's own P/E (2-year point-in-time P/E, else the past year's
  prices at today's profit), bear/base/bull 25/50/25 + last dividend vs required return; key numbers.
- Sent to the bot chat only: albums of 10 pages, the PDF, then the short summary text (`summary_text`, templates only).
  Counts toward commands.max_per_day. Local: `python -m pipeline report --symbol LUCK --dry-run` -> out/report.
  Self-test `report_tests`. First live run 9 Dec (SYS, 12 pages, ~2 min of work after data load).
- Pre-open levels moved to the NIGHT (Umer, 9 Dec 2026: "I often miss 08:00"): `lab --night` at 22:00 Mon-Fri
  (start_workflows, grace 90) sends the card + levels for the NEXT session (Friday night -> Monday) with filings,
  headlines, board meetings and ex-dates known by then (state calls.json `night_for`, `night_items`). Nothing the
  morning used is only available at 08:00 (levels are from the evening run; filings / news are searched again).
  The 08:40 `lab --morning` then sends ONLY what is new overnight ("Pre-open update"), and nothing when there is none;
  without a night message it sends the old full pre-open message.

## Pakistan prices + every fuel change (built 10 Dec 2026) - `pkprices.py`, Umer: "post whatever petrol change;
daily commodity prices in Pakistan, inflation basket stuff, gold, silver, wheat, rice, with change %"
- Fuel: `official_data.fuel_post_min_rs` 0.01 = every official PSO petrol / diesel change gets its channel card.
- DAILY album (Mon-Sat, from `pk_prices.daily_after` 11:00, once a new market day is in Karachi Stocks' tables;
  checked every 30 min): card 1 gold Rs per tola / 10 g (Karachi rate published by Business Recorder), gold /
  silver $ an ounce, petrol, diesel, interbank and open-market dollar, KCA cotton spot (Rs per maund), PMEX rice and
  maize, kerosene; card 2 Lahore Akbari Mandi wholesale food per kg (week and month change: these quotes change
  rarely; items unchanged for 60+ days are left out and named: 15 of 26 on 10 Dec); card 3 global energy, metals,
  crops. Day-on-day change against the previous market day in the same table; > 40% = table error, left out.
- WEEKLY album after each PBS SPI release (snap spi post): all 51 SPI items from the report workbook (national
  average this week / last week / a year ago) in Food / Energy and fuel / Clothing and other, plus Appendix B city
  averages (urea, DAP, cement, wheat, fine flour). Releases older than 8 days are recorded, not posted.
- Captions are WhatsApp-ready; copy to the admin chat. State `pk_prices` (day, spi_week, om_usd history).
  Self-test `pkprices_tests` (prefix prices:). Gold per tola is now shown from this one labelled source.
- Pre-open: the 08:40 `lab --morning` dispatch is removed; levels come only at 22:00 the night before.

## Backup host + volume recorder (9 Dec 2026)
- Oracle server psx-pipeline is up: VM.Standard.E2.1.Micro (1 GB + 2 GB swap), IP in ~/.oci/psx_server.txt, setup done,
  /etc/psx-pipeline.env filled by Umer. First run (9 Dec 23:29): SBP, Business Recorder and The News answer 403 from
  Oracle; TELEGRAM_ADMIN_CHAT_ID there was the BOT's id (Umer to fix via @userinfobot); the server's bot token did not
  open lab-data. FIXED 11 Dec: admin id set (test note 200); GitHub's TELEGRAM_BOT_TOKEN secret is the token + TWO
  trailing line breaks and the workflows' openssl backups (lab-data, swing-data) use it raw (Python `pf` strips it),
  so server_loop.sh tries token+"\n\n" first. Service enabled 11 Dec 12:23 PKT: "standby: GitHub is running the loop".
- Roles switchable: config `server.primary` (github default). The primary renews the lease; the standby runs passes
  only while the primary's lease is > 10 min old (`lease.set_primary/is_primary/primary_alive/wait_for_standby`,
  `runner._take_over/_yield_to_primary`). Start the server only after a GitHub job on this code renewed the lease
  as host "github" (else the server sees a stale oracle lease and both would post).
- `intraday.record_khi`: Karachi Stocks KSE-100 member quotes WITH volume + trades every pass -> state/intraday/
  khi-YYYY-MM-DD.csv (gz -> release 'intraday'). Data for testing early unusual volume (~3 months).

## Call improvements (11 Dec 2026) - from the levels backtest (`research/levels/levels_test.py`, 2012-2026)
- Test: chart levels alone do not beat the market (zone fill held 20 sessions -0.63% vs the equal-weight liquid
  market after 0.6% cost; level exits -0.49%; every filter combination positive in at most 7 of 15 years). Buying
  on a dip into the zone beats a random next-open entry by ~0.5%. Closed already inside the zone -0.79% vs fresh dip
  -0.08%; ATR >= 7% median -3.9%; target 1 within 1 ATR hit 65% but ~0% earned.
- `levels.setup`: `atr_pct` (14-session ATR %, `d["atr_pct"]` overrides); volatile (>= 7%) -> no buy / sell zone;
  target 1 closer than one ATR -> next level becomes target 1 (info line "no room"); price closed in the zone ->
  `in_zone_close` + "wait for a fresh dip". Self-test covers all three.
- Trade cards: the evening scan cards ONLY stocks with a strong result (big_up / turnaround) in the last 90 days;
  on-request cards without one show a "Tested reason: none" row.
- Live record 11 Dec (lab --record): warnings work (sell-zone alerts -14.8% at 5 sessions, 78% right; lower circuit
  -5.4%, 72%), buy-zone alerts +0.3% (47%), asset-backed flag -0.6% (41%, scored at 5 sessions; tested at 60),
  trade cards 2 closed both stopped.
- Google Drive folder "PSX research data" (Umer's Drive, private): KSE-100 daily 2007-2026, company results
  2010-2026, SBP policy rate history, PSX trade log (Umer types his real trades; read it with the Drive connector
  when he asks "check my trade log").

## Prediction card + sector lens (built 11 Dec 2026) - `predict.py`, `sectorview.py`, `pipeline/predict_model.json`
- Research (research/edge/combined*.py, predict_build.py, market_dip.py): one walk-forward model of 8 inputs the
  system always has (results surprise + reaction, strong-result flag, 12-1 momentum, 1-month reversal, 60-day
  volatility, 52-week-high distance, the stock's own same-month history), ranked within the 150 most traded stocks.
  2016-2026 out of sample: top 20 +12.6%/yr over the universe after costs (t 3.08, 11/11 yrs), bottom 20 -10.6%;
  decile 10 beat the market 54.7% over 3 months (avg +3.65%), decile 1 36.4% (-1.53%). Statement features (F-score,
  P/B, yield) added almost nothing (all 12: +13.2%), so the live model uses the 8 only (fewer failure points).
  predict_build.py writes predict_model.json (weights, decile calibration 1 + 3 months, per-stock month table).
- DIP BUYING TESTED: a stock 25%+ below its 52-week high lagged other stocks by 7.2%/yr over 12 months (t -3.0,
  both halves); quality (F-score 7-9) dips -10.3%. Falling ALONE (market within 15% of its high) -7.1%; in a
  market-wide sell-off about the market (+1.4%). KSE-100 25%+ below its high: next 12 months +30% (only 4 months
  since 2011). => for long-term buyers: quality + cheap (P/B cheapest fifth +8.7%/yr, 5-year score), add in
  market-wide sell-offs; never buy a stock just because it fell.
- `/predict SYM[,SYM]` (aliases odds, outlook, p) -> lab.yml command predict -> `python -m pipeline predict SYM`:
  card (cards.alert_card: odds 1 / 3 months + usual range, outlook Strong / Positive / Neutral / Weak / Avoid, for /
  against with numbers, warnings, sector lens, long-term line, AI "what it means") + caption, bot chat only.
  Warnings only lower the outlook: company negative news (cap Neutral; sector items shown only), falling alone,
  lower circuit. Stocks outside the 150 scored against them and flagged. Logged state/lab/predict_log.json,
  scored at 21 / 63 sessions (record line on the card).
- Monthly Top 20 / Avoid 20: swing.scan -> predict.monthly on the first evening of a month (bot chat), logged in
  state/predict.json, scored 21 / 63; paused when 6+ lists at 63 sessions show Top - Avoid <= 0.
- SECTOR LENS (`sectorview.view`): Umer (11 Dec) "research pulls generic stuff for every stock; think per sector and
  its current scenario". 14 lenses (banks, cement, fertilizer, E&P, OMC/refinery, power, tech, textiles, autos,
  pharma, food, industrial, engineering, financial): the 3-4 drivers of profit, today's readings (policy rate +
  last move + run + next MPC + real rate, KIBOR, T-bill, rupee 1-month, Brent 1-month, petrol, cotton, copper,
  sugar, market P/E from the state), the sector's liquid stocks 1 / 3 months vs all, the sector's last-100-day
  results (strong / weak), and tested facts only (event_stats: cuts -> autos +11.4%, cement +5.2%; banks / E&P /
  exporters no reliable pattern). Used on the /report front page + summary, and on the prediction card.
  stock.yml step "Market readings" copies the state branch to state/news_state.json (read only, never saved).
- Self-test `predict_tests` (prefix predict:): deciles, made-up strong / weak stocks, illiquid scoring, reasons,
  news cap, falling-alone rule, excess return, calibration, rate line, rupee / oil change, lens mapping, AI number check.

## Live alerts for our calls (built 11 Dec 2026) - `callwatch.py`, private, bot chat
- Umer: "notification of which stock is in buy range / sell range / hit target on our calls; make sure our calls are
  done when needed". Trade cards and Conviction A calls are made in the evening swing scan; `callwatch.export(st)`
  (end of swing.scan) writes the open ones to state/calls_watch.enc, ENCRYPTED with the bot token (pf.encrypt), and
  swing.yml step "Publish open calls (encrypted)" force-pushes it to the branch `calls`.
- News loop (runner, after level alerts): `callwatch.plan` = "Today's plan" at `call_alerts.plan_at` 09:05 on trading
  days (not on fixed holidays): Conviction buys at the open, trade-card limit ranges with stops, open trades with stop
  and target. `callwatch.check` each pass 09:32-16:35 once trading started: trade card in_range / void (fell through
  to below the stop while waiting) / stop (says the stop counts on the close) / target1 / target2; Conviction buy_day
  on the first session after the call (+ do-not-chase line when 9%+ up). A card that entered its range earlier the
  same day is watched as open. File re-read every 10 min from raw.githubusercontent.com (cache-busting param).
  Keys `call_alerts` (dedupe) and `call_log` (price, KSE-100) are PRIVATE (sealed in the public state).
- Self-test `callwatch_tests` (prefix calls:).
- v2 (11 Dec 2026, Umer "integrate AI, all in one"): with AI on, `predict` adds the Research Lab's full file
  (`lab.note_analysis(...)["text"]`: snapshot valuation and quality, EPS by year / quarter, results, SCS technicals,
  signal and its record, insider trades, filings, reports, fair value + balance sheet, dividend record, deals,
  Karachi Stocks 10-year record and positioning, patterns, similar past cases, chart read) to the AI facts (up to
  22k chars). The AI writes meaning / blind spot / watch and its OWN view (outperform / neutral / underperform,
  confidence 1-5) logged in predict_log (ai_view, ai_conf) and scored on its own ("AI read ... on trial" row; record
  line compares its Outperform vs Underperform once 5+ each are scored). It never changes the outlook or the odds.
  Card rows Value (both model values, info) and Chart (first chart-read line).

## Audit 11 Dec 2026 (Umer: "check everything, faults and accuracy, fix")
- Evidence: last 40 workflow runs green; selftest passes; pyflakes clean; no name-before-local-import cases (the 8 Dec
  SOTD bug class); all feeds fresh; KSE-100 closes recorded through 10 Dec; comp_errors empty; AI 14 of 200 a day.
- Prediction model checked against raw prices (FFC 3Q26 reaction +2.23%, GHNI +9.98%, LUCK -0.28%, 1-month moves);
  150-stock universe, deciles 15 each, missing inputs <= 9%. Sector lens readings checked for 14 sectors against
  the live state (policy 12%, KIBOR 12.58, T-bill 12.64, CPI 9.7, PKR 276.27, Brent 84.3, petrol 315).
- Not faults: no fuel card for the 11 Dec diesel cut (Rs 3) because the loop job that saw it (10 Dec 21:21) ran the
  code before PR #4 (old Rs 5 rule): the next change posts. No 13:05 Broker Views on 11 Dec: only 2 notes (the card
  needs 3; KSE Alert blocks GitHub). The 08:40 'lab --morning' dispatch on 11 Dec came from a job started before the
  merge; config on main has only the 22:00 night run.
- Fixed: prediction run log now says whether the AI read came through ("AI read ... / EMPTY"); petrol date on the
  sector lens in words.
- Fixed (accuracy, seen on a MEBL report): (1) the 12-month range used a TWO-year P/E window: MEBL re-rated 4x -> 10x,
  so the bear case read -58%; now the past year (deepreport.pe_range): bear -12%, base +7%. (2) Prediction labels now
  follow the tested odds: tenths 7-8 beat the market 47-49% with a negative median -> Neutral (was Positive); Positive
  = tenth 9 (52%), Strong = 10 (55%). (3) "A dip to the buy zone" when the stock already closed inside it -> "closed
  inside the zone ... wait for a fresh dip" (the tested in-zone rule).

## 11-13 Dec 2026: albums, top-30 AI trial, Google Sheets, card style v2, Core 20, market-trend rules
- `telegram.send_album`: Telegram takes at most 10 photos per album; longer notes / reports go as parts of 10
  (SOTD MTL's 11 pages were refused on 11 Dec). Self-test live check re-asked once after 45 s (one slow scstrade
  answer at night stopped the Lab); `scs_deep.book_values` two tries, 60 s.
- `lab --wide` (19:30 Mon-Fri via start_workflows, config lab.wide n 30): AI views on the rest of the top 30 KSE-100
  (`wide_universe` = psx.index_table weights minus lab.symbols), logged in calls.json `calls_wide`, scored 5/20,
  nothing sent; record.py section. Self-test runs FIRST in wide() (it had loaded `_IDX_OPEN` before the test). First
  run 11 Dec: 19 views, ALL Neutral -> the prompt now also asks `prob` 0-100 (chance of beating the KSE-100 over 20
  sessions), logged on every AI call (blue chip, scan, wide); record.py shows top third vs bottom third by prob once
  30 are scored. Scan AI views hidden on cards (`lab.underdog.scan_ai_show` false, still logged; 29% right live).
- `sheets.py` + `sheets.yml` (23:50 daily via start_workflows; menu sheets / --backfill / --only): Google Sheets in
  Umer's Drive folder "PSX research data" (books in config `sheets:`): PSX prices 2016+ (4 books, one tab per year,
  PSX closing file daily, bills/sukuk dropped), market (KSE-100 daily, breadth, value, policy rate in force, SBP
  changes, investor flows weekly by type and sector 2019+ and daily FIPI), company (results 2010+, dividends paid
  with Rs/share and yield, dividends by year 1999+ from khi.dividends), calls record (private), news archive.
  Needs secret GOOGLE_SERVICE_ACCOUNT (service account with Editor on the folder): NOT set yet (Umer's 10-minute
  setup, steps given). No secret = the job does nothing. The Sheets/Drive connector works in the chat for manual use.
- CARD STYLE v2 (`brand.style: v2`, live since PR #15/16): Inter font (assets/fonts, OFL), flat paper #f7f5ef + 8 px
  green bar, compact masthead, footer = name + disclaimer left, Instagram @pakistaninvestor and WhatsApp group QR
  codes right (`brand.instagram`, `brand.whatsapp_link`, tracking params stripped), no decorative icons / slogan /
  glow / deco chart; cards cropped to their content (`_mark` + crop in png()); index tiles = level in ink, change in
  colour; consumer prices (SPI basket, mandi food, kerosene, petrol/diesel tiles: 4th tile element) show a RISE in
  red. `watchers.global_why(sym, pct)` = direction-aware explanation (Brent card said "higher prices" under a fall).
- CORE 20 (`core20.py`, end of swing.scan, config `core20`, state/core20.json): the predict model's top 20 of the
  150 most traded, max 3 a sector (`choose`), decided on the month-end session after the close, traded at the next
  open, KSE-100 month-end close vs its 10-month average -> invested or T-bills (policy rate). A missed month end (and the
  start) is decided at the next run on the last COMPLETED month's close. Tested (research/system/core_portfolio.py, walk-forward 2016-2026): 26.0%/yr, worst fall
  -26%, worst 12m -17%, 2 losing years of 11 (no filter 17.6% / -63%; KSE-100 price 14.2% / -56%; T-bills 11.8%);
  0.8% costs 22.4%. Filter held T-bills 6 months of 2017, 7 of 2018, 10 of 2019, all 2022. Record line in record.py.
- CONVICTION MARKET RULES (research/system/asym_setups.py, asym_stops.py; 7,147 results 2011-2026, Rs 2m+):
  results momentum with KSE-100 above its 200-day +16.0% avg, 17% lost 10%+; below it +1.2%, 34% lost 10%+.
  Best setup (strong + up 5% + run-up <= 15% + stock above 200-day + market above 200-day): 147 cases, +21.3% avg,
  median +10.4%, 67% made money, W/L 3.35, +10.1% vs similar (t 3.0, halves +11.0 / +10.0). Exits: fixed stops
  8-12% / trailing 15% / reaction-day low cut the average to +12-16%; exit when the KSE-100 closes under its
  200-day kept +19.8% and cut the worst trade -38% -> -25%. Live: `conviction.market` / `market_exit`: an A with
  the KSE-100 under its 200-day = 'A-market' (logged, not sent); the day the index crosses under, every open A
  gets a market-trend exit note (stored `mx`); card + caption say so. 20-session holds: no edge.
- Market sell-offs (research/system/market_selloff.py, KSE-100 2007-2026): buying 10-30% below the 52-week high
  was about the same as any day 12 months later (+17-29% vs +20%), 2008 kept falling 58-65%: not a signal.
- Playbook for Umer: docs/playbook.md (Core 20 core + results slots + warnings + what does not work).
- Audit fixes 13 Dec: PBS renamed the SPI annex ("SPI-Annexture_...xlsx"): urea / DAP / cement / wheat city averages
  were missing from the weekly basket card; pattern fixed + warning when empty. PSX company pages: 6 failures in a
  row pause them 10 minutes (`psx._PAGES`; 11 Dec 13:00-15:00 PKT outage = 61 retries per page). Checked against
  second sources: KSE-100 close 170,407.69 (state = scstrade history), breadth 194/275 (khi) vs 191/269 (PSX file,
  ETFs and debt excluded), fuel 12 Dec card = PSO page (petrol 313, diesel 328, kerosene 241.41, LDO 193.61), AGL
  prediction figures = PSX filing (9M EPS -6.92 = -1.70 -1.83 -3.39). Daily prices album waits for Business
  Recorder's next market day (11 Dec data not out on Saturday): correct, not a fault.
- Sources probed, not added: PBS LSM item tables (Table-2-<Mon>-<yy>.xlsx: item production monthly, ~6 weeks late,
  after the quarter's results: little prediction value); dps.psx.com.pk POST /announcements still 403 (WAF).
- AGL (12 Dec, on request): prediction Avoid (tenth 1: beat 36-38%), losses widening 3 quarters, no cash dividend in
  19 years, liabilities 80% of assets; report 11 pages sent (annual report: 0 items passed the checks).

## System plan applied (14 Dec 2026) - Umer: "apply it, all approved, make sure we make money"
- Plan doc: claude.ai/artifact/7JXfXdV4aFPUhVbQMYHvwR. Live record 14 Dec (lab --record): sell zone -14.8% (78% right),
  lower circuit -5.4% (72%), volume + good results +4.3%; buy-zone alerts +0.3% (47%), asset-backed flag -0.7% (38%),
  scan AI 29%, 8 old trade cards all stopped (-6.0%).
- SWITCHED OFF (still logged where it was): level alert `in_zone` (`level_alerts.events_off`), scan section
  'backed' (`lab.underdog.scan_hide`) and scan AI calls (`scan_ai: false`), distress card monthly (`distress.every`),
  smart-money note Fridays (`smart_flow.send_days [4]`, recorded daily), model portfolios (`model_pf.enabled`) and
  Money System (`money_system.enabled`) frozen: Core 20 + the Buffett 10 replace them.
- RECORD (`record.py`): one-per-stock averages (`per_stock`: LEUL was in 6 calls), prediction cards, monthly lists,
  smart money, call alerts (`_call_alerts`), Money System, Buffett 10, taken vs skipped (`_taken`).
- NEWS (`editor.after_ai`): a confirmed story from a trusted source at materiality 3 on a market-moving topic
  (`editor.mat3_topics`) posts, max `mat3_per_day` 3; counted only when it really posts (state `mat3_count`).
- 10 PM LEVELS (`lab.night_extras`): Core 20 state, open Conviction A / results ideas (day x of 60), warnings (sell
  setups, lower-limit closes in 2 weeks, futures rallies, Avoid 20), timing note (research/patterns/
  seasonal_calendar.out: Monday -0.15% avg, up 47%; turn of the month +0.23%, up 61%; both halves).
- TREND CARD (`core20.trend_spec / trend_post`, main channel once a month after the month-end decision, flag
  `trend_posted`, config `core20.public_trend`): KSE-100 month-end close vs 10-month average, last 6 month ends.
  Rule recomputed on the index 2008-2026 (price, T-bills when out): 16.7% vs 14.0% a year, worst fall -30% vs -64%,
  2008 -8% vs -58%; from 2010 17.4% vs 18.6% (insurance, not an edge); 29 switches.
- TRADE CARDS (`tradecard.py`): hold up to `MAX_HOLD` 60 sessions, exit early only on a close below the stop;
  targets are watch levels (`t1_hit` noted; old 'target 1' closes stay in the record). Tested reason: selling at a
  target cut results-backed gains from +3.2% to +1.2%. Buttons 'Took it / Skipped' under private trade and
  Conviction cards (`commands.log_buttons`, callback_query in `handle`/`wait`, state `trade_log` PRIVATE, /mytrades).
- LONG TERM (`longterm.py`): Buffett rules (ROE 5-yr >= 15% + worst >= 12%; debt <= 0.5x; no loss + profit up 3/5;
  OCF >= 0.8x PAT; cover >= 5x; banks exempt from the last three), price = owner-earnings yield (banks earnings
  yield). Figures equal the study's (FFC 3/5, POL 5/5, PAKT 5/5, LCI 3/5, AGL 1/5). On the prediction card
  ('Quality' row + AI facts) and the /report front page. Buffett 10: first Lab run from 15 Dec each year = 4-5 rules
  + cheaper half (median of liquid stocks, refreshed Fridays) + quality first, max 2 a sector / 3 financials
  (14 Dec preview: PAKT MEBL POL ATLH CHCC HMB BWCL TGL GHGL FATIMA), private card + text, record vs KSE-100
  (state/lab/buffett.json, Lab cache). Fridays: saved /portfolio holdings with 2+ tested warning signs (fails 3+
  rules, model tenth 1-2, weak last result, stage 4), logs masked. Statements: distress.statements cache.
- SAME-MONTH LIST (`predict.season_text`, with the monthly Top 20 / Avoid 20): steady names of the top fifth + those
  that lagged in that month 4 of 5 years (tested best vs worst fifth +1.3% a month, t 3.4).
- VALUATION: `checks.sign_flip` - a snapshot quarter with the opposite sign of the announcement is wrong (BAHL 3Q26
  -5.97 vs 7.61; TTM 12.33 -> 25.91, check now passes). `fairvalue.price_linked` (info, not tested, never a vote):
  payout >= 99% and ROE > 2x COE -> EPS x 1.05 / (COE - 5%) (PAKT 1,136 vs no-growth 779).
- Self-test `longterm_tests` (prefix longterm:). Not built: SBP auction reader, broker EPS database, KSE Alert via
  Oracle (results season, January); Google service-account secret still needs Umer.

## Incident 14 Dec 2026: news loop crashed 09:05-09:33
- `callwatch.plan` wrote the clock time ('09:05') into `state.data["flags"]`; `State.save` prunes flags by age (now - v)
  and raised TypeError on every save, so each pass crashed, the watchdog restarted the loop 3 times a job, and the plan
  was sent again after each restart (3 jobs failed: runs 49200551241, 49210950453, 49211888596). Back to normal after
  09:30 (outside the plan window). Fix: `state.set_flag`; `State.save` now treats any non-number in seen / flags /
  titles / headlines as written now (one bad writer can no longer stop the save). Self-test `calls:` runs the REAL
  State + plan + save (the old fake state hid it). Rule: never write `state.data["flags"]` directly; use set_flag.
- Same day: Umer got no levels on Monday morning. Not a fault (Friday 22:04 had sent Monday's levels) but easy to miss:
  `lab --night` is now dispatched Sunday-Thursday 22:00 and sends only when the next session is TOMORROW
  (`lab.night_due`; `_next_session` skips PSX's fixed holidays), so Sunday night carries Monday's levels with the
  weekend's filings and news, and a night before a holiday stays quiet. Self-test `night:`. `/levels` in the bot chat
  gives the latest levels with live prices at any time.

## Dividend swing study (14 Dec 2026) - `docs/dividend-swing.md`, `research/dividend_swing/`
- Umer's teacher: sell before the ex-date, buy back the "bigger than dividend" dip, value anchor = 10x the annual dividend,
  sell at last year's peak when the dividend was not raised. Tested 2011-2026 (1,027 liquid cash-dividend events).
- FALSE: ex-date close falls 0.89x the dividend (only the intraday low 1.45x); peak-to-trough 4.4 dividends vs 3.8 in a
  no-dividend window; pre-dividend run-up only in hindsight; every sell-before / buy-back variant loses on average (limit
  buy-back wins 80% but -0.67%); bank dip swings no edge.
- TRUE: 10x anchor. Consistent payers at yield 15%+ +16.0% vs market next 12 months (11/15 yrs), 12-15% +11.3%, 10-12%
  +6.9%. Portfolio (yield >= 10%, sell at the high without a raise or at yield 8%) 27.6%/yr, worst -32.6% vs KSE-100 price
  20.0% / -42.2%; 2012-18 it LAGGED the liquid market (21.3 vs 24.5), 2019-26 33.3 vs 15.3. At the high WITH a raise:
  +8.2% (do not sell). 15%+ yields cut 44% of the time. Trailing dividends are bonus-adjusted (BAFL).
- Not built live yet (owner decides): monthly Dividend Value list, 10x anchor line on cards.
- PART 2 (study4-6): vs the 30 most traded WITH dividends the rule is +3.3%/yr (P 85%, 2012-18 -1.1, 2019-26 +7.1) but
  half the risk (worst -32.6 vs -57.0, Sharpe 0.80 vs 0.44, 12-month losses 7% vs 29%). Money = ~1/4 dividends, rest
  P/E re-rating. Traps: finite-life power plants (KAPCO) and peak-cycle chemicals (EPCL): only when the dividend was
  raised (V13 28.3%). A 20-factor walk-forward score did NOT beat the one-line rule (t 0.6). Trend filter cuts return
  (22.4%) and worst fall (-24%). Today v2: NBP, POL, BAFL, INDU, APL, BOP.
- PART 3 (study7-10, 14 Dec 2026; docs/dividend-swing.md part 3 + docs/sector-rotation.md): KSE-100 point-in-time
  proxy (`research/dividend_swing/kse.py`, top 100 by market value, Rs 1m+/day). v2 = 6-12 MONTH hold, not a swing
  trade: fresh entries -0.79% at 5 sessions (t -3.5), +5.5% at 252 (t 3.1); monthly v2 inside the KSE-100 30.7%/yr,
  worst -33.5% vs members 22.4 / 20.7%. Exit at the anchor (fixed +10-20% targets earn ~+1%); enter after a close
  above the 20-day average. Sector momentum (top 3 vs bottom 3 by past 3 months) +1.63 pts next month (t 3.56, 14/16
  yrs) but lasts ~2 months; lead-lag, NCCPL sector flows, dip buying: no edge. v2 in sectors ahead (6m) +9.0% vs
  +3.4%; buy-ahead + sell-when-sector-behind portfolio 31-35%/yr, worst -12..-15% but ~5 stocks, 40% T-bills.
  Rate cycle: first cut -> cement +26.5% (3/3), chemicals -24.5% (0/4); first hike the reverse. Not live.
- PART 4 (study11-12, 15 Dec 2026; docs/dividend-swing.md part 4): EVERY model on the same KSE-100 proxy yardstick.
  Open entries are now compared with members bought at the same open (`kse.open_bench`: members open +0.24% above the
  previous close). Under a month nothing beats the ~0.5% round-trip cost. 1 month: above own 200-day +1.24 (t 4.7),
  all-in-one walk-forward model +1.25 (t 4.0), sector momentum, results signals; 3-6 months: earnings growth, all-in-one,
  dividend v2; 12 months: dividend v2. Avoid: all-in-one bottom fifth -1.08/month (1/12 yrs). Portfolios 2015-26 (index
  16.3%, -46%): dividend v2 above its 200-day 24.0% / -25%; all-in-one top 10 25.8% / -48%; half + half 25.5% / -29.7%,
  excess 90% +3.5..+11.6; 2012-26 dividend(200d) + sector momentum halves 34.0% / -32%. Income vs growth sleeves
  uncorrelated (0.05). The KSE-100 trend rule cost ~6%/yr inside the KSE-100 (helped mid/small caps). Not live.

## Two-engine portfolio (built 15 Dec 2026) - `engines.py`, `positions.py`, `docs/two-engine.md` (guide + justification)
- Umer: "a proper card for the 2-engine portfolio, daily calls, tracked; same call again acknowledging the earlier one
  and its performance; selling date; when I say I bought it, remind me when to sell". Private, bot chat.
- Rules (study13, KSE-100, 2015-26: 25.5%/yr, worst -27.4%, extra +7.3%/yr 90% +3.6..+11.3, P 100%; KSE-100 16.3% /
  -46.3%; Rs 10 lac -> 1.48 crore): half INCOME = v2 dividend payers (paid both years, yield >= 10%, power/chemical
  only when raised) above their 200-day average, sold at a month-end close at yield <= 8% (anchor dps12 / 0.08) or a
  dividend stop or leaving the KSE-100, max 20% of the engine, rest T-bills; half GROWTH = live prediction model's 8
  inputs ranked AMONG KSE-100 members (predict.table raw -> pct ranks -> model weights), top 10 bought, kept while
  top 20. Decisions on month-end sessions (moneysys.month_end_session) after the close, traded at the next open; first
  run decides at once. Back to 50/50 at each trade; 0.25% a side.
- Live dividends (`div_table`): ex-dates = prices.adjust `exf` < 0.997, dps = prev close x (1 - exf), matched to a
  cash dividend announced 75 days before (no bonus in it) and a face value (FACES 4%); other gaps snap to an announced
  bonus (120 days) or a split ratio and scale earlier dividends; dps12 / prev over 365 / 730 days; 200-day average
  of bonus-adjusted closes. Members from psx.index_table('KSE100') (last good list kept 45 days).
- Calls (state/engines.json, swing cache + encrypted swing-data): buy -> open (entry open, KSE-100 open) -> sell ->
  closed (exit open); returns from today's adjusted ao/ac (dividends counted). A repeated call says how the last one
  ended. Card (custom grid): Act at the open (BUY/SELL, engine(s), share of the whole portfolio, why), income table
  (sells at Rs anchor and distance), growth table (rank now), watch (near anchor, out of top 20, qualifiers, v2 below
  the 200-day, Avoid = bottom fifth), how it works, paper record. 'Bought X' / 'Sold X' buttons (callback ep|b|SYM|d).
- Positions (news loop): /bought SYM [qty] [@ px], /sold SYM [@ px], /positions; state my_pos / my_pos_closed /
  pos_alerts (PRIVATE, sealed). callwatch.build exports engine calls (+ engine_next) to the encrypted calls file;
  callwatch.plan 09:05 adds engine BUY/SELL at the open + '(you hold it)' + still-to-sell; positions.reminders each
  pass: SELL call for a held stock -> once at once; model already sold -> 'you still hold it' from 11:00 that day and
  each morning after. swing._positions() reads my_pos from the state branch's sealed part for '*' marks on the card.
- Hooked in swing.scan before callwatch.export; menu `swing --engines` = only this card + calls file (no repeat of
  the other scan messages). record.py line. Self-test `engines_tests` (dividends with a bonus in between 12 / 8,
  chemical without a raise refused, income / growth decisions, weights, cost, call life cycle +50% vs +3%, repeated
  call text, month ends, parser, reminders once / 11:00 / after selling, card draws). LESSON: earnings.load_all with
  a few symbols overwrites data/results.csv.gz (fetch_all writes the cache): always pass the full list.
- IMPROVEMENT TEST (study14, 15 Dec 2026; data rebuilt in a fresh container: history_2010 482 stocks, results 22,401,
  meta shares from psx.index_table('ALLSHR'); baseline reproduced 30.0% income / 25.6% two engines): yield-weighted
  Income (weights(names, ys): by yield, same total as equal weights, max 20%) +0.4%/yr, both halves, worst -21% vs -25%
  -> APPLIED (pending carries inc_y). Sector-ahead buy filter -1.0..-1.8%/yr (the 200-day check already covers it);
  sector sell halves the worst fall (-12.5%) but -1.4..-2.1%/yr, ~4 names, 50% cash -> not applied. Teacher's ex-date
  dip as the entry: -0.7..-3.8% a call vs the open -> rejected. Table in docs/two-engine.md.
- REAL-MONEY TEST (study15, 15 Dec 2026): Rs 5 lac 1 Dec 2023 - 15 Dec 2026, whole shares, 0.25%, 15% WHT, 15% CGT:
  15.41 lac (44.8%/yr, worst -22%) vs KSE-100 price 13.79 lac, KSE-100 + dividends (no cost / tax) 15.95 lac; ideal 17.57.
  1,124 trades (Rs 58k costs, Rs 124k CGT); a 5% trim band cuts trades to 408 for ~-1%/yr (not applied). 100-share
  blocks 11.67 lac (small capital hurts if a broker forces round lots). Table + blind spots in docs/two-engine.md.
- TRIM BAND APPLIED (15 Dec 2026, Umer): `engines.TRIM_BAND` / config two_engine.trim_band 0.05: `_trade` leaves a held
  stock alone when its target is < 5% of the whole portfolio (10% of its half) away; card line tells the owner the same.

- TEACHER'S RULES LIVE (15 Dec 2026, Umer; study16-17): Income engine buy = v2 (10x dividend, trap rule) WITHOUT the
  200-day check; sell = last year's peak (adj close >= 0.98 x 250-session high, `div_table` at_peak / hi250) and no
  raise, or yield 8%, or dividend stop; a stock still qualifying the same month is kept (as the study's sell-then-buy).
  2012-26 32.2%/yr worst -28% vs 30.6% / -21% (old). Ex-date swing tested as real money (study16, fixed bug: shares
  bought back ON the ex-date got the dividend): rules + swing 15.2 lac vs 15.5 lac without, Rs 5 lac 2023-26.

## Dividend cycle cards (built 16 Dec 2026) - `cycle.py`, private, bot chat (Umer: "swing trade cards by my teacher")
- Teacher's cycle: buy after a cash ex-date drop, sell when the price is back at the close before the ex-date, hold
  for the next dividend if stuck. study18 (862 KSE-100 ex-dates 2012-26): back 96% (banks 98%), median 8-9 sessions,
  +2.9% a trade; holding earned a little more; 4% stuck lost ~30%; rotated capital only 8-19%/yr (Income engine 32%).
- Live in swing.scan after the two engines: `engines.div_table` now carries `cyc` per stock (`_cycle_stats`: 5-year
  ex-dates, back rate, median sessions, gap between ex-dates, last ex-date dps / pre-ex close, split-adjusted, not
  dividend-adjusted); `engines.LAST` shares the table. Call = KSE-100 member, paid both years, Rs 10m/day, ex-date
  0-7 sessions ago, price 1%+ under the pre-ex close, own record >= 3 events and >= 80% back. Entry next open
  (opened at/above target = 'missed'), exit first high >= target, 60 sessions = stuck (hold for next dividend).
  Swing state `cycle`; card + caption to the admin chat on new calls / closes / Fridays. Held stock ex-date within
  10 days -> line "sell before and buy back lost money in the test". Config `dividend_cycle`. Self-test `cycle_tests`.
  Replay 1 Sep - 15 Dec 2026: 40 calls, 31 closed (29 made money, avg +2.2%, median 2 sessions), 9 open, 3 stuck.

## Position levels (built 16 Dec 2026) - `positions.levels_check`, private, bot chat
- Umer: "make a system which tracks this too" (when to sell FFC / BAFL, new highs). The evening swing job exports
  per stock (callwatch file `levels`, from engines.LAST div table): close, dps12 / prev, raised, anchor (12.5x),
  250-session closing high, 200-day average, price before the last dividend, month-end close under the 200-day.
- News loop, every pass, for each /bought stock (any stock, not only model calls), once each: back at the pre-dividend
  price (crossing only), 12.5x reached = SELL 1/3, last year's peak = SELL 1/3 when the dividend was not raised (raise
  = hold, +8.2% tested), new 1-year high = tested odds (678 KSE-100 payers 2011-26: not raised +6.8% / 3 months, 58%
  up, 72% dipped 5%+ within 6 months; raised +11.4%, 67%), dividend raised = new levels, month-end close under the
  200-day = SELL the rest. Thirds in shares when the quantity is known. `/sold FFC 10 @ 620` = part sale.
  /positions and /bought show the plan line. Config `position_levels.enabled`. Self-test in engines_tests.

## My portfolio (built 17 Dec 2026) - `myportfolio.py`, private, bot chat
- Umer: "add my portfolio, remember prices, special updates what to do / when to sell / buy / watch, in the background".
  `/myportfolio` + one stock per line `SYM QTY @ PRICE [sell a b c] [add x y] [stop z [monthly]]` replaces the saved
  list (state my_pos, PRIVATE/sealed; src 'myportfolio', sells / adds / stop / monthly / done). `/myportfolio` alone
  = the list; `/myreport` = report now. Holdings are never committed to the repo (public).
- News loop (runner, after position levels): `check` = sell level reached (shares = qty / number of levels, marked
  done), buy step reached, trading under the exit line (counts on the close); after 15:40 a close under it = EXIT
  (monthly stops only on a month-end session). `report` once a trading day from `my_portfolio.report_at` 16:45:
  value / cost / today vs KSE-100, each stock vs next sell and exit line, What to do (levels within 2-3%, board
  meetings, ex-dates via holdwatch._events); Fridays the sector mix + warning above 30%. positions.levels_check skips
  its own SELL-1/3 events for stocks with custom sells; holdwatch uses my_pos when no /portfolio is saved.
  Config `my_portfolio`. Self-test `myportfolio_tests`.
- EX-DATE CHECK (`myportfolio.ex_check` / `ex_advice`, 17 Dec 2026, Umer): a held stock with a CASH ex-date within 7 days
  (scstrade book_closures, dividend % x snapshot face value) -> one message: SELL before the ex-date when the price is
  already at the next own sell level (else the system's 12.5x anchor / last-year peak when not raised), else HOLD and
  take the dividend (raised = hold); a SELL gets a "LAST DAY" reminder the session before (Friday for Monday).
  Expected ex-date drop 0.89x the dividend (study). Config my_portfolio.ex_check. Self-test in myportfolio_tests.

## IPO watch (built 20 Dec 2026) - `ipowatch.py`, private, bot chat
- Umer asked for an alert on LSE SPAC-III (PSX approved the draft prospectus 2 Dec 2026; SECP approval and subscription
  dates pending). Config `ipo_watch.names` (name, match regex, Google News query, owner note): every 60 min Google
  News (3 days); a headline naming the IPO is sorted into listing / ballot / subscription / approval (first match;
  "listing application" counts as approval) and each stage is sent once (state `ipo_watch.seen`, 90 days).
  Self-test `ipowatch_tests`. SPAC-III terms (draft): 49m shares at Rs 10 (39m pre-IPO, 10m public, min 500
  shares), 90% in escrow (Rs 441m, government securities), Rs 49m expenses, LSE Capital 32% post-issue, sponsor
  locked 1 year, vote-no refund (rule 90%, company promises 100% less tax), no deal in 3 years = escrow refund +
  winding up. SPAC1 (listed 12 May, last trade 19 Oct 21.06) and SPAC2 (13 Jul, 15.50) both offered at Rs 10.

## Audit fixes + agreement score (24 Dec 2026) - `agree.py`, `factors.py`, `research/model2/`
- PRIVACY: `/myportfolio` examples and tests had held Umer's real share counts and prices: now made-up numbers. NEVER
  use his real holdings as examples in code, tests, docs or commits.
- SOTD backup was 83 MB (GitHub refuses 100): `sotd._prune` keeps cover + PDF after 14 days, previews 3 days, all page
  images shrunk to 96 colours (`_shrink`); stock.yml leaves previews and pages 2+ out of the backup (13 MB) and fails at 90 MB.
- PSX (dps.psx.com.pk) dropped our connections for most of the sessions of 22-24 Dec: ~20 company pages a minute, 8 at a
  time, each failure retried twice. Now 5 rotation pages + a third of the top 10 per light pass, 3 at a time, no
  automatic retries; state `psx_health` (asked / answered per day) and an empty 11:00 price probe are in the 23:45 audit.
- ONE PLAN gives instructions: the two engines. Core 20 `chat: "off"` and trade cards `send: false` are still decided /
  logged / scored silently (15 of 15 closed cards stopped, -7%); cards sent before keep their alerts; /trade works. The
  engine card says when the KSE-100 is under its 10-month average and that the plan stays invested.
- INCOME CATCH-UP: `engines.RULES` = date of the income rules; when it changes the income half re-decides at the next
  scan (growth waits for the month end). Bank cap TESTED, not applied: 30% cap -1.4%/yr, worst fall unchanged.
- MODEL CONTEST (models.py, robust.py, v2.py; walk-forward 2015-26, next open, 0.5% a side): 47 inputs, straight-line,
  boosted trees, random trees, blends. Rank skill 0.099 -> 0.11-0.12, but the 8 + 7 inputs model coded exactly as it
  would run live gained only +2.1%/yr (t 1.0) in the KSE-100 and nothing on the 150 most traded: NOT adopted.
- AGREEMENT SCORE (agree.py, agree2.py): six proven yes/no checks (model top fifth, 10x dividend rule, strong result with a
  rise, sector top third, above 200-day, calm). Beat the middle KSE-100 stock over 3 months: 0 of 6 42%, 1 46%, 2 50%,
  3 56%, 4 61%, 5-6 70%; made money 42% ... 69%. Same steps outside the KSE-100; holds leaving any check out. Month-by-month
  1-month extra: 4+ +1.3% (t 3.7), 0 of 6 -1.1% (t -3.6); holding the 0 group -1.6%/yr (worst -75%). High scores were much
  weaker in 2015-20 beyond one month (4+ 57% / 2021-26 67%). Checks were found on the same history: judge live.
- GROWTH ORDER (filter.py): checks first, then model score: two engines 23.0 -> 25.0%/yr, worst -31 -> -29%, 9 of 12 years,
  t 2.0, also with 5 and 15 stocks. Live since 24 Dec (`two_engine.agreement_rank`; false = old order); old top 10 logged
  in state `shadow`. Scores in state/agree.json (swing cache), log at month ends scored at 21 / 63 sessions
  (`agree.record_line` in record.py); shown on the engine card, /predict, /trade and /myreport (k from the calls file).

## On-request cards: how fresh (30 Dec 2026) - `levelwatch.price_now`, `now_line`
- Umer: do the bot commands run code or send saved data? Every command runs when sent. Live price: /fair, /trade, /zones, /levels, /calls, /positions, /myreport,
  /lp, a ticker, /broker. /predict and /report are worked out on the last completed close (tested that way) and now also give the price at that moment.
  Stored by design: the evening's levels and zones (they change once a day), /mytrades, the saved holdings of /myportfolio.

## Brokers' active calls (30 Dec 2026) - `brokercalls.active`, `compiled_targets`, `active_card`
- Umer: "it also need to check current latest calls made by brokers active ones". Before: only JS's daily picks and SCS were current; the newest AHL and IGI
  targets were from Feb 2026 and Dec 2025. Now 413 live targets from 18 brokers + open short-term picks. Rules in `docs/broker-track-record.md`.
- Found while building: NATF's 5-for-1 split (14 Dec) made older targets look like +600%: `active` moves the target with the split. The JS card ran past its
  footer (card height now follows the content). (The -13% below was measured without dividends; corrected to -7% on 26 Dec.)

## Broker track record (24 Dec 2026) - `brokercalls.py`, `docs/broker-track-record.md`, private, bot chat
- Umer: "broker research PDFs, and the image of that broker before, what was their call, because most brokers are giving
  false calls". Calls read from the brokers' own published notes: JS Global technical outlook (Karachi Stocks archive, 598 notes
  since Jun 2024), AHL + IGI recommendation tables, company notes with a target, SCS analysts' notes. Seed
  `pipeline/broker_calls.csv.gz` (facts only), new calls `state/lab/broker_calls.csv` (Lab cache, encrypted backup).
- Found: 2026 Buy lists promised +30%, delivered -13% (KSE-100 -1%); in 2025 +29% promised, +95% delivered (KSE-100 +85%). Their
  stock choice was not worse than other liquid stocks; the target size is what fails. JS picks = coin flip (1,046, 50 / 50, -0.3% a
  trade before costs). No Dec 2026 index target (203,000-263,800) was reached.
- Live: `collect()` after the evening Lab run, overview card Fridays; `/broker`, `/broker JS`, `/broker FFC`; a PDF sent to the bot
  chat -> `commands._broker_pdfs` -> lab.yml `portfolio` input "enc:" + /brokerpdf (file ids encrypted) -> `brokercalls.read_pdf`.
  Unknown layouts: Gemini, every number must be printed in the report. Under 20 picks = no verdict. Never public without his OK.
- Traps: a 15% cash dividend (NBP) is not a split (`splits` counts cuts of 20%+); a table row without a target must not take the
  next row's numbers (FFBL / FFC); JS notes are bought at the same morning's open, others at the next open. INDEX_TARGETS: add
  the new year's targets each December / January. Self-test `brokercalls_tests`.
- HOLDINGS (Umer, 24 Dec): "don't remove my holdings from public, make it private but keep it there": they stay saved, sealed
  (encrypted with the bot token) in the state branch; checked 24 Dec: no private key readable there. Do not rewrite the
  git history without his clear yes.

## Why our calls fail (25 Dec 2026) - `research/why_calls_fail/`, `docs/why-calls-fail.md`, research only
- KSE-100 2011-2026. Rank link of profit growth with a stock's return over the SAME time: 1 month 0.08, 3 months 0.15, 12 months
  0.33, 3 years 0.48. Even with next year's profit KNOWN, the best fifth beat the middle stock only 70% of the time over 12 months.
- Good company alone (profit up, 5-year ROE 15%+, no price rule) = coin flip: 52% beat, 27% lost 15%+ in 12 months. The PRICE rule
  (income, 10x dividend) = 68% beat, 79% made money; + last quarter's profit not falling 73% / 80%. At 5 sessions the same calls made
  money 45%. 2012-18: 57-59% beat, no extra return over the average stock.
- SAME stocks, same entry: stop 7% / target 10% = +2.4% a call; held 252 sessions = +45%. Handling, not only choice, loses the money.
- Candidate, NOT live: income buys only when the last quarter is not below a year ago: +2.7% a year (t 1.3, both halves).
- Trap: `ep` in the model2 panel is annual (EPS moves with price): use the announced results for profit studies.

## Value swing calls (built 25 Dec 2026) - `swingcall.py`, `docs/swing-calls.md`, `research/swing_finder/`, private, bot chat
- Umer: "find the way to give calls that work, less risky swing trades that make money". 160 setup x exit combinations as 8-slot
  accounts; exits chosen on 2012-19, read on 2020-26. Winner: KSE-100 + income v2 (10x dividend) + last quarter's profit not below a
  year ago (result <= 150 days old) + above own 200-day; sell +15% / -15% on a CLOSE / 120 sessions, next open. 195 calls: 76% made
  money (77 / 76% by half), +10.4% a call, 23.1% a year, worst fall -11% (KSE-100 20.8%, -51%); random stocks same exits 59%, +3.7%.
- Hooked in swing.scan after the engines (uses engines.LAST inc / mem / res; div_table now returns `shares` = bonus / split factors by
  date), max 8 open, highest yield first; state swing `swing_calls`; callwatch kind 'swing' (09:05 plan buys / sells, live +15% / -15%
  alerts); record.py line. Menu `swing --calls`. News risk is shown as a caution, never blocks (not tested). Self-test `swingcall_tests`.
- First calls: 24 Dec 2026 close POL, BAFL, APL (entry 28 Dec open).

## Split dividend fix (25 Dec 2026)
- BAFL's first dividend after its 2-for-1 split (5 May 2026) came from scstrade as Rs 3.00; the bank paid Rs 1.50 (Business
  Recorder, bank notice). `engines.div_table` now compares the face value implied by the dividend with the one before the
  split and halves it (a 100% bonus keeps the face value: no change). BAFL: Rs 6.00 a year, yield 10.3% at 58.30, 12.5x
  level Rs 75 (was 7.50 / 12.9% / 93.75). No other stock changed. The total-return series (`prices.adjust`) still
  carries the Rs 3.00 for that one day. `real_money.py` with the correction: Rs 5.27 lac instead of 5.24.

## Instagram reels (25-26 Dec 2026) - `docs/instagram.md` (tracker, style rules, how a reel is made), `reels3d/`, `reels/`
- @pakistaninvestor: Urdu voice, Roman Urdu text, three 3D characters (Abdullah asks, Umer explains, the girl raises the risk). Read
  docs/instagram.md before making or logging a post. Designs are locked in `reels3d/designs.enc`: never commit them in the clear.

## Bot check (26 Dec 2026) - replayed failures of 23-25 December
- Captions: `telegram.clip` cuts by visible length at whole lines and closes tags. Before, raw text was cut at 1,000 characters,
  sometimes inside a tag, and Telegram refused the album (25 Dec 08:30; the cards went out one by one instead).
- 25 Dec (PSX holiday): `fast_window` is False on `marketcal.holiday` (22,063 PSX page requests that day); `unusual_volume` needs
  `view_session == "today"` (SSGC was reported as 'today' from the 24 Dec table). Eid closures are not in the fixed list.
- PSX load: results-due names that already reported are dropped, small ones checked a third at a time in light passes. PSX
  refused our connections for most of 22-24 Dec: no live small-cap prices, no Stock of the Day on 23 Dec (third try now 21:30).
- Fuel: prices that change before PSO's page date get the real day ('from 24 Dec' was posted for the 25 Dec price); a
  date-only change sends nothing. Same company's second material notice within 2 h -> owner's 17:30 list.
- Editor: a second top story (materiality 5) on a topic within `burst_top_minutes` (30) is held (air strikes 09:32 + 09:42).
- Bot chat: Telegram's '/' menu (`commands.set_menu`), stock on the next line works, /myreport uses last closes for small
  caps outside market hours and says 'last session'. Broker Views needs 3 notes a day; only 2 are public now (KSE Alert 403).
- Self-test `botfix_tests`.

## Two-engine safety rules (26 Dec 2026, Umer: "Yep add") - first used at the 31 Dec 2026 decision
- `engines.targets` (max 10% of the whole money in one stock over both halves; cut money waits in T-bills), `buy_block` (new buys
  only at Rs 5m+ a day; income buys only when the last quarter is not below a year ago, `swingcall.profit`), `safety` (a table that covers
  under half of the KSE-100 = check skipped, never "stop buying"), `over_cap` + "TRIM" lines. Held stocks are not sold by the buy checks.
  RULES date left unchanged on purpose: nothing re-decides before the month end. Config two_engine.stock_cap / min_adtv / profit_check.
- Test `research/why_calls_fail/three_rules.py`: all three 26.3% a year, worst -26.4%, vs 25.2% / -28.6% (t 0.6). The cap costs 0.3% a
  year, not zero; the +2.7% of the profit check is for the income half alone (+1.3% on the whole plan).

## Quieter chats (26 Dec 2026, Umer: "Yep do it")
- Bot chat: stories kept off the channel (`runner.hold`, about 31 single messages a day) now join `admin_feed` = the two-hourly
  "Headlines" message, important ones first with their reason (`editor.KEPT`). Nothing 23:00-07:00; one last message at 22:00
  (flag `feed_night:`). `raw_news_admin_digest_minutes: 0` = single messages again.
- Channel: `editor.max_per_story_day` 2 posts per 24 h on one story (`story_count`: same topic + same amount or 3 same title words; the
  whole topic for `story_topics` = conflicts, unless the titles name different countries); score 10 and real turns (`_MAJOR`: ceasefire,
  declared war, airspace closed, nuclear) exempt, because conflict news always scores 9. Replay of 14-26 Dec: only the third Afghan strikes post is held.
- Channel: material / results notices of companies outside the KSE-100 trading under `filings_channel_min_value` (Rs 10m a day)
  go to the owner's 17:30 list (`watchers._rarely_traded`); the results card with EPS still posts for every company.

## Research-note cards (26 Dec 2026) - `notecard.py`, `brand.style: v3`
- Umer: cards must not look AI-made; "A for daily cards and B for a big pick" (canvas claude.ai/artifact/BFDHDVRMyYTsfknhkDYxQX).
  A = `Note` (white page, green masthead, headline that says what happened, numbered exhibits, ruled tables, source line, page
  number); B = `poster` (one huge number): SBP rate change, KSE-100 alert of 2%+, first page of the closing album on a 2%+ day.
- Avoid: cream background, rounded boxes, coloured pills, number tiles, two-tone capital headlines, Inter font. No fake awards, analyst names
  or licence numbers. Fonts Libre Franklin + Barlow Condensed (assets/fonts, OFL). QR codes only on an album's last page / single cards.
- Headlines are rules, never AI (`market_headline`: a sector is named only with 40%+ of the net move; `streak`, `market_lead`). Drawn with
  Pillow at 2x, every text measured. `cards._note_style` routes the public cards; a failure falls back to the old drawing. Older `Card` users
  (Lab, engines, swing) get the same colours, font and ruled panels through the v3 branches in `Card`; `pkprices` uses `notecard.prices`.
- `briefs._sector_ctx` adds sector points; `_auction_card` passes raw yields (`auction`); alert specs may carry `big` (poster).
  Self-test `notecard_tests`. Switch back: `brand.style: v2`.

## Community calls (26 Dec 2026) - `callcards.py`, `swingcall.py`, `research/public_calls/`, docs/swing-calls.md (public version)
- **EXITS CHANGED 26 Dec 2026 (`research/full_method/`, docs/swing-calls.md)**: same picks, target = just under the nearest old high (`near_target`, 5.5-14.5%),
  exit 20% down (`NEW_STOP`), 120 sessions: 84% won (was 75%), +9.1% a call, same yearly return. `checklist` = grade A label (all company checks, 2+ dividend, 5+
  chart: 88% in the test). Calls store `tg` / `st`; calls without them keep +15% / -15%. Numbers on cards: research/full_method/card_numbers.out.
- Umer: "communities love getting calls... design a system, stress test on short windows, then give me those cards"; no mention of a licence on
  the cards (his wish; he says they are licensed). SECP's Jan 2026 research analyst rules cover social media: he must check what a recommendation
  has to show. Cards say "We may hold shares in the companies named here" (never reveal his holdings) and "For information only".
- Rule: the value swing rule + buying limit (close + 2%, opens higher = withdrawn) + target / exit fixed in rupees from the call-day close + max 3 a
  sector. 10-year back-test 152 calls, 75%, +10.1%, losers -12% (KSE-100 same days +7.5%). Holds of 5-20 sessions = coin flip: never offer them.
- `swingcall._send`: one BUY / SELL card per call with a WhatsApp text (flags `carded` / `sell_carded`, retried when a send fails); Fridays or
  `swing --calls`: scoreboard (winners AND losers) + stay-away list (profit down 30%+, below 200-day; a warning, not a sell call). Bot chat only:
  he forwards them. Numbers on the cards = callcards.TEST / AVOID: change only with a new test.
- `/calls` in the bot chat (`commands.swing_calls`, `swingcall.book_text`): every call ever made, running ones with live prices, closed ones with
  results, KSE-100 over the same days (`mark_index`: k0 / k1 from official closes). Full book travels in the encrypted calls file (`swing_book`).

## The KSE-100 already includes dividends (found and corrected 26 Dec 2026) - `research/index_check.py`
- PSX adjusts the KSE-100 for cash dividends (total return); the price-only version is KSE100PR (since 30 June 2025). Proof in our data: member
  basket with dividends 17.5% a year in 2012-19, the index 17.4%. NEVER add dividends to it, never call it a price index, and compare it only
  with returns that count dividends. Older notes above that say "price" for the KSE-100 mean the index as published.
- Right yardsticks to Dec 2026: 10 years 13.9% a year, since 2010 18.8%, since 2008 14.1%, 3 years 37.0%. Our member basket (`lev`, `uni_cw`)
  runs about 1 point a year above the index. Public swing calls: KSE-100 same days +6.8% (was +7.5%).
- Fixed: portfolio review (beta, alpha, capture, stress, charts now total return), broker scoring (dividends in: 2026 Buy lists -7 / -8%, not
  -13%), docs. Known small gap: Lab / scan / level scores over 5-20 sessions use stock prices without dividends (slightly too strict).

## Big-dividend swing alert (27 Dec 2026) - `myportfolio.ex_advice` / `swing_back`, `research/cycle_claim/`, `research/flat_market/`
- One dividend of 10%+ of the price on a stock in /myportfolio: note within 7 days, LAST DAY note the session before the ex-date, buy-back note at
  14:00 on the 5th session after it with the price that still beats holding (`back_limit`: 15% CGT against 15% dividend tax, 0.4% cost). Tested
  +1.5% over holding, 63% of 103 cases; smaller payouts did not pay. State `ex_swing` (PRIVATE).
- Buying after one ex-date and selling before the next was no better than holding (docs/dividend-swing.md). How PSX moves and what wins in flat
  markets: docs/flat-market.md (whole market 32% of a share's monthly move, sector 3%, company 65%).
- 27 Dec check: no /myportfolio list had ever been saved (the bot is silent then). Ask for the message before assuming alerts run.

## Holdings watch (27 Dec 2026) - `mywatch.py`, private, bot chat (Umer: "monitoring system and announcements and everything")
- For the /myportfolio list, every pass: `filings` (PSX pages of the holdings every 5 min, weekdays 08:30-20:30, one plain line on what the notice
  is, first look silent), `results` (scstrade rows + `earnings.assess`, `verdict` for a holder), `moves` (4% steps in the session, reason, rupees,
  KSE-100), `record_day` / `score_lines` (daily changes of the book against the KSE-100, shown in the Friday report). State `my_watch` (PRIVATE).
- `runner` wraps every portfolio function in `mywatch.masked`: holdings never appear in the public run log. `holdwatch` now uses the /myportfolio
  list first, the old /portfolio file only when there is none. Config my_portfolio.watch / filings_minutes / move_pct. Self-test `mywatch_tests`.
- LOCK IN AND BUY BACK (27 Dec 2026, `research/lock_gains/`, docs/lock-gains.md): `lock_new` / `lock_watch` / `order_lines`. Only one situation beat
  holding (falling profit + 10% bounce under the 200-day: +1.3%, 62%, n 505); selling at old highs, RSI 70+, 20% run-ups did not. Never add those.

## Long plan (built 27 Dec 2026) - `longplan.py`, private, bot chat (Umer: "every single notification ... so I never miss out")
- The dividend plan of docs/dividend-20.md with its own list, separate from /myportfolio: `/lp` + lines sets or changes it, `/lp` = report, `/lpbuy`, `/lpsell`, `/lpdiv` record what was done.
  State key `long_plan` is PRIVATE (sealed). NEVER write its names with amounts, or whose account it is, into the repo, commits or logs.
- Buy = net yield 9%+ (price limit = dividends of the last four results x (1 - tax) / 9%), dividend in both years, quarter not below a year ago, payout under 80% (one-off quarter at its normal
  level). Sell = no dividend 12 months, loss over four quarters, two quarters in a row below a year ago. 15% cap, trim at 22.5%. `filer no` doubles the dividend tax, so limits drop.
- Runner hook `longplan.run`: facts after 18:05 (and right after /lp), results re-check, buy alerts 09:40-15:25 (daily while due; near = 3%), dates (parts, T-bill auctions, maturities, ex-dates, dividends
  that should have arrived, board meetings, MPC, reviews, gold, tax return), warnings (reserves, rupee, policy rate), announcements / moves / bad news through `_View`, report on Fridays 17:15.
- Fair value here = the plan's own two formulas (`fair`), information only. Self-test `longplan_tests`. Comparison with funds, bonds and property: research/dividend20/alternatives.py.

## Value Watch (28 Dec 2026) - `valuewatch.py`, PUBLIC, main channel (Umer: "not for me, we run a community so we need all kind of updates")
- Large shares (top 110 by market value, Rs 5m+ a day) 25%+ below OUR fair value (docs/fair-value-formula.md), each with the reason it is cheap: profit direction, 200-day trend, normal year's profit, dividend cover, refinery note.
  Weekly from the Friday Lab run (or after 7 days without a post), and at once when a share newly passes every check. Reuses `underdog.radar` snapshots; state `state/lab/value.json` (listed, left, last, weekly).
- Post says what is new, what left and why, and the price move since listing against the KSE-100. Fixed wording, no buy / sell words, holding disclosure in every post. Manual: `lab --value [--preview]`. Self-test `valuewatch_tests`.
- Numbers quoted in the post (81%, 91% of 64 cases) come from research/fair_value: change them only with a new test. The "normal year" check is a caution, not proven.
- Never mention the owner's holdings or the long plan in public posts.

## One voice + foundations (28 Dec 2026, Umer: "Apply fixs" to steps 1 and 2 of the audit plan)
- Audit evidence: 300 runs 18-27 Dec, 2 failures; PSX pages 3,920 requests on Sunday 27 Dec, 29 of 251 answered that night; blue-chip AI
  right 27% of 60 at 20 sessions (scstrade signal 78%, momentum 53%) while `ai_guard` could not fire (2 Underperform calls);
  buy-zone alerts 39, 46% right, 0.0%; trade cards 15 of 15 stopped; about 10 systems named shares; 177 of 400 stories held for source only.
- `houseview.py` (see its docstring) + switches; `lab --night` = plan for the next session (what to do at the open, open calls, warnings,
  news on our own shares); `lab --morning` = the same by hand on the day; chart buy zones and the pre-open card removed.
- The stay-away list (members get it) is never shortened because of our own calls: it says so in the text; plan-only shares are told to the owner.
- `research/house_view/block.py`: value swing calls made against a warning did as well as the rest, so warnings never block a call.
- `watchers.filings_gap`: company pages every pass only 08:30-18:45 on trading days, every 30 min to 22:00, every 3 h by day at weekends
  and holidays, none at night. `lab.ai_votes`, second reason in `lab.ai_guard`. `check.yml` also runs on `claude/**` branches.
- Silent from now on (still logged and scored): blue-chip and scan AI cards, daily scan ideas, underdog watch and radar, Swing Radar ideas,
  Top 20 + same-month list. (Dividend cycle cards were off for a few hours; Umer wanted them back the same night: `dividend_cycle.send`
  true, part of the house view and the 22:00 plan, menu `swing --cycle` = that card now.) Calls sent earlier still get their exit message. `swing.QUIET_FROM`.

## Dividend Watch (28 Dec 2026, `dividendwatch.py`)
Public weekly post after Wednesday's close (Thursday if Wednesday is a holiday): well traded shares yielding 7%+ split into those passing
all four checks and those failing one, with the reason; dividends announced since the last post against a year ago; ex-dates of two weeks.
It replaced the Sunday "payouts coming up" card. Menu: `swing --dividends --preview` (bot chat) / `swing --dividends` (channel).
- **Test** (`research/dividend_watch/`, quarter ends 2013 to 2025, 1,170 cases with all inputs): all four checks -> 80%+ of the dividend paid again
  in 82% of 323 cases (70% to 2019, 86% since; worst start year 2019, 50%), nothing in 5%; three -> 71%; two or fewer -> 56%; yield 15%+ -> 55%.
  Only shares still listed; quarters overlap, so the number of independent cases is much smaller. The test is about the dividend, not the price.
- The test counted a paid year from scstrade alone; live a "skipped" year also needs Karachi Stocks to show nothing. Found while building: scstrade
  has no dividend for HUBC FY22, but Rs 6.50 went ex on 31 January 2022. `divrecord.fill` now also corrects /report and Stock of the Day.
- `KNOWN` holds large risks the checks cannot see, with an end date (INDU customs claims, 2026 annual report): review it when annual reports come out.
- After tax: 15%, independent power producers 7.5% (tax filers). T-bill yield from the State Bank page, left out when it cannot be read.

## 28 Dec 2026: Market Compass and six tested lessons
- `marketcompass.py`: weekly post after the Sunday cards: phase of the market, what followed before, P/E and yields, index levels as a map,
  12-month returns of the KSE-100, gold, dollar and T-bills. Bot chat only until `market_compass.public` is true. No share names.
- Six lessons added to `learn.py` (support levels, holding periods, T-bill yields, best days, waiting for dips, 200-day average).
- Swing call messages say it when the market is in the weak phase (69% of 36 past calls won, against 86%).
- Tests and limits: `docs/market-compass.md`, scripts in `research/market_compass/`.
- **29 Dec 2026, two news rules:** (1) `editor.official_covered` held "inflation projected at 9.75-10.25% despite falling fuel prices" as a
  fuel price story: titles about inflation / CPI are now exempt. (2) `watchers._urgent_filing`: plant or unit stops, restarts and closures
  (`PLANT_NEWS`) leave at once even when the notice is not called "Material Information" (Agritech, "Suspension of RLNG Supply to Urea Plant").
  Small, rarely traded companies still go to the owner's evening list. Tests in the self-test.

## 29 Dec 2026: one fair value and the right price to buy (`rightprice.py`)
- Owner's request: "What is the right price of buying the share? So we never pay the premium." Replaces the "returns stay / returns fade" pair
  on every card (Lab, levels, trade card, prediction, report, deep dive, note, Stock of the Day, portfolio review) and in Value Watch.
- Method and margin by sector (`rightprice.RULES`), tests: `research/fair_value/by_sector.py`, `banks.py`, `buy_price.py`. No value for other sectors,
  for a loss, for a payout under 25% where dividends are the method, or when the figures fail a check.
- `/fair FFC, MEBL` answers in the bot chat within a minute (up to 5 shares). New row "Right price" on /trade.
- Profit 25%+ above its usual level (5-year return on book) or one unusual latest quarter: the price on usual profit is shown too.
- `sources/groupeps.py`: second source for quarterly group profit. A row our first source calls consolidated but that mixes in parent quarters is
  replaced when the totals are within 25%; further apart, nothing is replaced and no value is shown. Checked on 95 KSE-100 companies.
- Unchanged: the ranking of the daily scan, the logged systems and the long plan (`longplan.fair` keeps its own formula).
- Value Watch: shares in sectors without a working method leave the list once with one line that says why.

## 30 Dec 2026: the stored fair value model and accumulation zones (`rightprice.py`, `fairmodel.json` v1.0)
- Owner's request: a fair value that does not keep changing, for every sector and share, stored, plus accumulation zones. Rulebook: `docs/fair-value-model.md`.
- **Fault found first:** the test panel (`data/model2_v2.pkl`) held one yearly P/E and P/B for 12 months, so profit and book moved with the price. All fair value tests of 27 and 29 Dec
  used it; their numbers are withdrawn. New panel from reported quarters and yearly statements (`get_books.py`, `panel.py`): 17,923 months, 253 companies.
- Placebo (`model_luck.py`): random values pass in about 15 method-and-sector pairs, the real ones in 25, so choosing the best method per sector is mostly luck. Hence ONE rule for all
  (half profit, half dividends; dividends alone for fertilizer) and a grade per sector instead of a method per sector.
- Price or policy rate no longer enter the value. `fair_log` (sealed state) keeps every value given; same company figures give the same value, a change is explained.
- `parity.py`: live code = tested code within 1% in 90% of 11,178 cases; the rest because the live code counts a dividend only up to the profit.
- Value Watch, cards and `/fair` use it; the long plan keeps its own formula and limits.
- **Accumulation zone alerts (`zonewatch.py`):** the Lab keeps the stored value of every large share it can value (`state/lab/zones.json`; renewed when a company's figures change, or weekly) and the news loop
  sends a card when a share comes into its zone (85% of value or less for 4 minutes), a line at the second and third buying step, when new figures move the value, when fair value is reached or after a year.
  Silent when: the table is old (said once), a result came out today, the price does not fit yesterday's close (bonus, split), at night. The evening's closing prices catch a missed alert. `/zones` = list and record.
  Test of the exact rule (`research/fair_value/zone_alert.py`, bought at the next close): 190 entries, 73 companies: 75% made money in a year (76% / 74% in the two halves), middle +28%, 13% lost 20%+, middle fall
  after entry -8%, one in four -21%+, 59% reached value; 2017-18: 2 of 13. Profit direction, usual profit and dividend cover did not separate good entries from bad (shown as facts, not used as a filter).
  First evening: one list card. Bot chat (`zone_watch.chat`). `lab --zones` stores the table by hand.
- **30 Dec, "Yield 10%+" mark** on the accumulation cards, the first list and `/zones`; list card shows the date the prices belong to; a share below the whole zone is called "below", not "in".
- **2 Jan 2027, profit growth on one basis** (`groupfix.py`): scstrade's results rows are the parent company's profit for some groups and the whole group's for others, and can switch in mid-year. SYS 3Q26 showed 1.98
  against 1.36 (+46%); the company's own report says 1.98 against 1.90 (+4%). Scan of the 300 most traded companies (`research/fair_value/group_growth*.py`, second source `groupeps`, 259 with figures): 34 latest results
  mixed the two bases, 29 more matched on neither year. Rule: this year matches the group and last year does not = last year's group figure is used; sources tell a different story = no growth, class n/a, and calls leave the
  share out (never the quarter before it). Result on the latest quarter of 264 companies: 20 corrected, 35 withheld; 16 "strong results" were not confirmed. On 1 Jan 21 shares lose the "profit not lower" pass of the swing and
  Income buying rule, one gains it; growth scores: NCL and ASL leave the first 12. Unchanged: announced EPS, 12-month profit, fair values, back-tests. Limit: a company that switches basis in the very result just announced, before the
  second source has it, shows no growth until the next day or later. Pages are kept in `state/group_eps.json` and read again only after a new result.

## 2 Jan 2027: war news the channel missed, and how PSX traded the 2026 Iran war
- **Missed news:** at 04:19 the loop read "US, Israel launch fresh strikes on Iran" (materiality 5) and held it as "same event" as the day's "Trump weighs fresh strikes".
  Now `editor.began`: an attack that happened is never the same event as a threat, and `_first_attack` lets the first attack report through the topic and story
  limits. The AI prompt says the same. Self-tests: threat then attack posts; attack then attack, and threat then threat, stay held.
- **Study (`research/iran_war/`, 125+ most traded shares, prices to 1 Jan 2027):** 2 Mar 2026 (first session of the war): KSE-100 -9.6%, 99 of 111 shares closed at the
  lower limit, low on 9 Mar (-12.8% from before the war). From the 2 Mar close: +2.3% after 20 sessions, +12.5% after 60. From the 8 Jul close (ceasefire collapse): -7.4% after 60.
  Refineries: -11.0% on day one, then +34.8% in 60 sessions; after 14 days of Brent +5% or more they beat the index 11 times next session (avg +1.6% against -0.2%);
  -16.3% in November after the petrol levy was put on them. Buying in 3 parts against one go over six shocks: about equal. One war: a small sample.
- **Do charts warn before an attack? (`early_signs.py`, 2011-26):** nine signs (breakdowns, heavy selling days, Brent, S&P, VIX, gold). A normal day is followed by a 5% fall within
  10 sessions 10% of the time; after a sign 8-20% (best: 5+ heavy selling days in 20, 20% of 41 cases, so 80% false alarms). 3 of 8 war shocks had no sign at all the day before.
  Weekly close under the 52-week low (11 cases since 2002 data): much deeper falls in 2008, but since 2017 higher after 13 weeks in 5 of 8. Not a predictor: context only.
