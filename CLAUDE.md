# PSX News Pipeline: short guide (read me first)

Owner: **Umer**, financial analyst, runs the community **PAKISTAN INVESTORS** (PSX investors). Not a developer: explain in plain
language, do the technical work yourself, keep replies short. Public repo `4umr/psx-news-pipeline`; the live system runs from `main`.

**Details live elsewhere, do not load them all:** `docs/history.md` = every build, test and fix with numbers (grep a module name
or date there before changing something); `docs/*.md` = one file per study; module docstrings = how each part works.
Keep THIS file under 25,000 characters: it is loaded into every chat. New detail goes to `docs/history.md`, only the rule goes here.

## Rules that must not be broken
- **Never** print or echo secrets, tokens or chat ids: Actions logs are public. Never ask him to paste tokens in chat.
- His holdings, `/lp` plan, amounts, family details, trade log: private. They live only in encrypted state (`state.PRIVATE`, sealed
  with the bot token). Never use them as examples in code, tests, docs, commits or config; log lines never name his stocks
  (`mywatch.masked`, `pf._Mask`). New private state keys must be added to `state.PRIVATE`.
- Private calls, portfolio messages and broker records go to the bot chat only, never the main channel, without his yes.
  Approved for the channel: news, data cards, briefs, Stock of the Day, Value Watch, Dividend Watch, monthly scorecard, trend card.
- Do not rewrite git history or change the repo's visibility without his clear yes.
- Photos, voice recordings and documents of people are never committed. Character designs only encrypted (`reels3d/designs.enc`).
- Commits: no Co-Authored-By or session trailers, nothing AI-sounding in outputs. No emojis or long dashes in posts; visible links.
- Free tools only. Do not touch the Oracle VM `n8n-host` (his own).
- Every number must be checked against the source or our data. A failed check means the item is not shown. Say what is tested,
  what is an estimate and what is unknown. When a plan changes: what changed, why, what it costs.
- He dislikes changing lists and extra noise: do not add a new system that names shares (see "One voice").
- Never copy a broker's poster or another brand's design; credit brokers; never invent track records, awards or licence numbers.
- The KSE-100 is a TOTAL RETURN index (dividends included): never add dividends to it, compare it with total returns.
- Data sources that refuse (403) are not worked around: SBP pages from some hosts, SECP, IMF, MUFAP, NCCPL, PSX announcements POST.

## How it runs (GitHub Actions, free)
- `pipeline.yml` = the news loop, always on: `python -m pipeline auto` -> `runner.run_loop`, 100-minute chunks that start the next
  job. Market hours (Mon-Fri 08:30-18:45, not PSX holidays): light pass every 60 s, full pass every 5th; else every 10 min.
  `.github/run_watchdog.sh` restarts a frozen pass; `check.yml` tests every push (work branches AND main).
- State `state/state.json`: Actions cache + public branch `state` (private keys sealed). Swing state: cache `psx-swing-v1` +
  encrypted branch `swing-data`. Lab: `psx-lab-v1` + `lab-data`. Stock of the Day: `psx-sotd-v1` + `sotd-data`. Open calls for the
  news loop: encrypted branch `calls`. Data archive: releases `archive` and `intraday`.
- The loop starts the other jobs on time (`config.start_workflows`): swing 17:40, Stock of the Day 18:00 (20:00, 21:30 retries), Lab
  18:20, AI trial 19:30 (`lab --wide`, logged only), next-session plan 22:00 Sun-Thu (`lab --night`), Sheets 23:50, weekly
  cards Sunday 18:00, re-test Saturday 10:00. GitHub's own cron is hours late: only a backstop.
- Oracle server `psx-pipeline` = standby (`lease.py`, branch `lease`); it takes over when GitHub stops for 10 minutes.
- Secrets: TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID (channel), TELEGRAM_ADMIN_CHAT_ID (his bot chat), GEMINI_API_KEY; not set yet:
  GOOGLE_SERVICE_ACCOUNT (Sheets), HEARTBEAT_URL (healthchecks.io).

## One voice (28 Dec 2026, `houseview.py`)
Only these SPEAK about shares: the two-engine plan, value swing calls, Conviction results calls, the teacher's dividend cycle
(kept on his request, private), and warnings (lower-limit closes,
futures rallies, Avoid 20, stay-away list, sell setups, heavy buying after weak results), and the accumulation zone cards
(`zonewatch.py`, his request of 30 Dec; bot chat, `zone_watch.chat: channel` only with his yes). Everything else is worked out, logged and
scored but sends nothing: trade cards, Core 20, Top 20, daily-scan ideas, AI views, underdog watch, model
portfolios, Money System. Switches: `lab.evening_ideas`, `swing.send_ideas`, `dividend_cycle.send`, `predict.send_top`,
`trade_cards.send`, `core20.chat`, `level_alerts.events_off`, `conviction.near_misses`.
- A call and a warning on one share: the CALL STANDS until its own exit and the message says both (tested: warnings did not
  separate good swing calls from bad, `research/house_view/`).
- On-request cards (/trade, /predict, /report, a ticker) always go out and end with the house view.
- AI views never vote in a setup until `lab.ai_votes` (100+ scored calls, 15+ stocks, better than both free yardsticks); `lab.ai_guard`
  hides them when they are 10+ points worse than both.
- **Review end of March 2027:** any system that has not beaten the KSE-100 live is switched off. Read the record with
  `lab --record` (lab.yml menu); the monthly scorecard is public.

## Code map (`pipeline/`)
- `__main__.py` CLI · `runner.py` one pass / loop · `common.py` http, BREAKER (pauses failing sources) · `state.py` · `telegram.py` Sender
- News: `sources/news.py`, `scoring.py`, `editor.py` (trust, topic and story limits), `analysis.py` (Gemini, number checks), `impact.py`,
  `context.py`, `street.py`, `expectations.py`
- Data alerts: `watchers.py` (SBP, results, filings, KSE moves, PBS, global), `official.py` (fuel, remittances, BoP, autos, trade, NEPRA,
  OGRA), `pkprices.py`, `quickresults.py`, `season.py`, `marketcal.py`, `intraday.py`, `archive.py`, `eventstats.py`, `ipowatch.py`
- Briefs and cards: `briefs.py`, `notecard.py` (current style v3), `cards.py` (older drawing + routing), `callcards.py`, `learn.py`, `scorecard.py`
- Calls: `engines.py`, `swingcall.py`, `conviction.py`, `callwatch.py` (09:05 plan + live alerts), `houseview.py`, `levelwatch.py`,
  `swing.py` (evening scan that runs them all), `zonewatch.py` (accumulation zones), `smartmoney.py`, `smartflow.py`, `cycle.py`, `tradecard.py`, `core20.py`, `agree.py`
- Research: `lab.py`, `levels.py`, `ta.py`, `patterns.py`, `scan.py`, `underdog.py`, `fairvalue.py`, `rightprice.py`, `checks.py`, `valuewatch.py` (public, weekly),
  `dividendwatch.py` (public, Wednesday), `marketcompass.py` (Sunday; public only with `market_compass.public`),
  `longterm.py`, `distress.py`, `predict.py`, `sectorview.py`, `nowcast.py`, `analogs.py`, `brokercalls.py`, `record.py`, `trials.py`
- Company reports: `sotd.py`, `reader.py`, `note.py`, `deepdive.py`, `deepreport.py`, `stocknews.py`, `newsrisk.py`, `deals.py`, `divrecord.py`
- His money (private): `myportfolio.py` (/myportfolio), `mywatch.py`, `holdwatch.py`, `positions.py` (/bought), `longplan.py` (/lp), `pf/` (/portfolio, /plan)
- Prices and tests: `prices.py`, `earnings.py`, `signals.py`, `backtest.py`, `research.py`, `edge.py`, `selftest.py`
- `sources/`: `scs.py`, `scs_deep.py` (scstrade), `psx.py`, `psxfile.py` (official closing file), `khi.py` (Karachi Stocks), `sbp.py`, `pbs.py`, `reports.py`
- Reels: `reels3d/`, `reels/`, `pipeline/khata*.py`, `voice.yml`; read `docs/instagram.md` first. Website: `site.py`.

## Bot commands (his private chat only)
ticker, /trade, /predict, /report, /note, /calls, /levels, /broker, /fair, /zones, /myportfolio, /myreport, /holdings, /bought, /sold, /positions,
/lp (/lpbuy /lpsell /lpdiv), /portfolio, /plan, /mytrades, /status, /help. Code: `commands.py`.

## What the tests say (keep claims in line with these)
- Two engines 2012-26: about 25-26% a year, worst fall about -27%; value swing calls: 84% won, +9.1% a call (10-year back-test);
  Conviction A +14.6% vs similar shares over 3 months (about 4-5 calls a year). Live records started Dec 2026: too young to judge.
- No edge on their own: chart levels, patterns, volume bursts, magnets, holding 5-20 sessions, stop-loss tightening, following
  foreigners, buying one ex-date and selling before the next, 45+ inputs instead of 8 in the model.
- Reliable warnings: stage 4 downtrend, lower-limit close, heavy buying after bad results, profit down 30%+ below the 200-day.
- Survivorship flatters every back-test (only shares still listed). About 20 independent live calls are needed even for a big edge.
- Market phase (`docs/market-compass.md`): T-bill yields falling = KSE-100 up in 19 of 19 cases; down-trend with yields rising = beat
  T-bills in 4 of 12. Index support and resistance: no edge. Do not stop swing calls by phase.
- Fair value = the STORED model: `rightprice.py` + `fairmodel.json` (v1.0), rules and record in `docs/fair-value-model.md`. When he asks for a fair value,
  run `/fair` (`rightprice.message`), never another formula. It has no price or policy rate in it, so it moves only with new company figures. Buy at 85% of
  value or less, accumulation zone 70-85%: 82% of 1,653 cases made money in a year (any share 67%), 24% in 2018. Cement, technology, food, pharma and
  chemicals: failed, guide number only. New rule = new test + new version. Profit is checked with a second source (`sources/groupeps.py`).
  Never test on `data/model2_v2.pkl` profit or book columns (they move with the price): use `research/fair_value/panel.py`.

## Traps
- scstrade's all-stock table is YESTERDAY's until about 16:15 (`scs.activity_is_today`); `watchers.view_session` decides today / holiday.
- PSX company pages: `watchers.filings_gap` (every pass only Mon-Fri 08:30-18:45). PSX refuses us when asked too often: never add
  loops over company pages; use `psx.live_screener` for prices.
- scstrade misses some dividends (HUBC, January 2022): call a year "skipped" only after `divrecord.fill` (second source).
- EPS mixes share counts around splits and bonuses (`earnings.share_events`); use `eps_q` / checked `trailing()` figures. Never call
  `earnings.load_all` with a few symbols (it overwrites the results file).
- scstrade results rows mix parent and whole-group profit (SYS 3Q26 +46% was really +4%). Live code uses `earnings.current()` / `earnings.company()`,
  checked by `groupfix.py`; `basis == "unclear"` = no growth shown, no call. Back-tests keep `classify(load_all())`.
- Never write `state.data["flags"]` directly: use `state.set_flag` (14 Dec crash).
- `lab.run` runs the self-test first: a failing self-test stops the evening research.
- A local `from . import x` later in a function makes `x` local for the whole function (8 Dec Stock of the Day bug).
- Telegram: 4,096 characters a message (`lab.chunks`), captions about 1,000 visible (`telegram.clip`), 10 photos an album.
- Public wording: `houseview`, `valuewatch` and `callcards` texts use fixed sentences; test numbers change only with a new test.

## Working on it
- Develop on the session's `claude/...` branch, wait for the green "Code check" on the branch, then PR and merge when he says so.
- Before pushing: `python -m compileall -q pipeline`, `python -m pyflakes`, `python -m pipeline selftest`; try outputs with `--dry-run`
  (writes to `out/`). Every new rule gets a hand-worked self-test.
- Run anything on GitHub from the workflow menus (`lab.yml`, `swing.yml`, `stock.yml`, `pipeline.yml`); `rehearse.yml` = the live state, posts to the bot chat.
- Research data in `data/` is local and not in git; scripts in `research/<topic>/` say how to rebuild it.

## Open items
- From him: healthchecks.io ping address, Google Sheets key (or drop the job), logo as PNG, SECP January 2026 rules check, weekly member numbers.
- Community posts agreed in the plan, not built: Results Watch (February), Economy Watch, Warning Watch.
- `brokercalls.INDEX_TARGETS`: add the next year each December. KSE-100 rebalancing preview stays off until the March 2027 notice.
