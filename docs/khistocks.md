# Karachi Stocks (Business Recorder) as a research source

Mapped and built on 7 Dec 2026. Site: https://www.khistocks.com/ (Business Recorder's market-data site).
The reader is `pipeline/sources/khi.py`. Every figure taken from it is credited as "Karachi Stocks (Business Recorder)".

## How the site works

- It runs on CodeIgniter behind Cloudflare. Plain `requests` works (tested from the dev container, not yet from GitHub's
  servers). The data pages are empty shells: each table is filled by a background POST to an `ajax/...` endpoint.
- Table endpoints are DataTables: POST `draw=1&start=0&length=-1` (-1 means all rows), plus `from` / `to` as
  YYYY-MM-DD and the page's filters. **The trick:** each filter's "everything" value is `all`, for example
  `symbol=all`, `index=all`, `sectorname=all`, `id=all`, `comid=all`. So one request returns the whole market
  instead of 500 per-stock calls.
- Chart endpoints answer `[{rate, dt}]`. Headers needed: `X-Requested-With: XMLHttpRequest` and a `Referer`.
- Guards in `khi.py`:
  - `common.BREAKER` key `khistocks`: 3 failures pause the site for 30 min; a 403 (Cloudflare) pauses it for 6 h.
  - A polite 0.8 s gap between requests, under a lock.
  - A memo with a time-to-live per endpoint; failures are never cached.
  - Sanity checks on every parser.
- Company figures are the company's OWN (standalone). scstrade uses group (consolidated) figures where a company has
  subsidiaries. Cards say which basis they use, and group names skip the comparisons.

## Sections, endpoints and what we use

| Section | Endpoint (POST unless noted) | Fields | Fresh | Used by |
|---|---|---|---|---|
| Research reports | `ajax/getresearchreport` (date) | broker, title, PDF | daily | Broker Views card, Lab, Street View (`brokers.reports` merges with KSE Alert) |
| Leverage summary | `ajax/leverageMarket` (HTML) | MTS / MFS / futures open interest Rs bn, top 5 each | daily | AI market context, archive |
| MTS by stock | `ajax/mts_rates` (symbol, from, to) | net amount financed, % of the MTS book, rate | daily | Lab panel, trade card "Leverage" row, archive |
| MFS by stock | `ajax/mfs_rates` | net value, % of free float | daily | Lab panel, archive |
| Futures open interest | `ajax/future_open_rates` | contract, OI Rs, % of free float | daily | Lab panel, trade card, archive |
| Clearing and settlement | `ajax/clearance_settlmnt/` (index=all), `clearance_settlement/chartdata` | delivered share of volume | 1-2 day lag | Lab panel ("Delivered"), archive |
| Index P/E | `ajax/index_pe` (Brindex100 / Brindex30) | close, trailing P/E, daily since Aug 2020 | daily | AI context ("P/E vs its own median"), Lab, archive |
| Market breadth | `ajax/exchange_statistics/` | advancers, decliners, volume, value | daily | AI context, archive |
| Sector summary | `ajax/sectors_companies/` (GET) | sector rows | live | reader only |
| BRIndex weights | `ajax/weightage_beta` | weight, beta | daily | reader only |
| Company info | `company/getcompinfo/SYM` | brcode, face value, CEO, ... | static | SOTD face value when PSX lacks it |
| Yearly statements | `company/financial_data_br` | ~60 lines, 10+ years (P&L, balance sheet, cash flow, ratios) | yearly | Lab long-record lines, SOTD statements table when the annual report gives none |
| Cumulative EPS | `company/getcompeps/SYM` | 3m / 6m / 9m / Yr | quarterly | single quarters, EPS cross-check |
| Dividends | `ajax/dividend_data/` | cash %, bonus %, rights %, since 1999 | per payout | Lab and SOTD dividend line |
| Announcements | `ajax/announcements` | date, time, title | live | fallback when the PSX filings page fails (Lab, SOTD) |
| Beta | `ajax/getBeta/` (GET) | beta vs index | daily | reader only (we compute our own) |
| Annual reports, briefs | `annual_reports/get_company_report`, `company/get_companybriefs_*`, `ajax/cbriefs_rsection` | links, Business Recorder briefs | yearly / daily | SOTD (link on the analysis page) |
| Daily prices | `ajax/getDailyChart` | OHLC, average, turnover, LDCP | daily | reader only (third price source if needed) |
| Market at a glance, ticker | `ajax/call/?v[]=status&v[]=glance`, `ajax/myticker` | index levels, quotes | live | reader only |
| Index constituents | `kse_indices/getconst/KSE100` (GET) | live quote WITH volume | live | probe `khi_probe` (is it truly live?) |
| Intraday ticks | `company/getintra/SYM` (GET) | price, cumulative volume, bid / ask and sizes | live | trade card "Order flow today" row |
| FIPI / LIPI by sector | `ajax/fipi_sectors`, `ajax/lipi_sectors/` | net buy/sell by sector and investor type | daily | reader only (scstrade already feeds flows) |
| KIBOR, PKRV, interbank | `ajax/kibor_home_rates`, `ajax/pkrv_rates`, `ajax/interbank_rates` | rates by tenor | daily | AI context; 10-year PKRV = fair-value fallback when SBP's 10-year PIB yield is missing |
| Economic indicators | `ajax/geteconomicsindicatorsrates` | 19 series | monthly | reader only |
| Commodities, grain, cotton | `ajax/commodity/` (id=all), `ajax/grainmarketall/` (comid=all), `ajax/cotton_spot_rates` | prices | daily | AI context (USD / cents units only), archive |
| Mutual funds | `ajax/mutualfunds/` (date) | NAV, YTD, 30 / 365 days, 3 years, ~280 funds | daily | archive (fund comparisons later) |

## What each feature gets now

- **AI market context** (`context.py`): every 2 hours, `runner._refresh_khi_market` stores snap `khi_market`.
  It covers BRIndex100 and BRIndex30 P/E against their own history, leverage, breadth, yields, KIBOR and commodities.
- **Broker Views and Street View**: research notes from both KSE Alert and Karachi Stocks, deduplicated by title.
  When KSE Alert's Cloudflare blocks GitHub, the card still has notes.
- **Research Lab** (`lab.dossier`, `labcard`): a "Long record and positioning" panel, also fed to the AI dossier. It shows:
  - 10-year ROE range, profit growth and loss years;
  - cash from operations against profit;
  - borrowings (interest-bearing only) over equity;
  - dividends since 1999;
  - margin trading financed, futures open interest, margin financing and delivered share;
  - book value.
  scstrade's yearly EPS is cross-checked against the company figures (3%); differences become data-check notes.
- **Stock of the Day** (`sotd.collect`, `deepdive.fin_from_khi`, `note.py`):
  - When the annual report gives no statements table, an 8-year table comes from the site. It is shown only if profit
    and sales match PSX within 3% and equity, gross profit and current assets pass their checks.
  - A long-record bullet list.
  - The Business Recorder brief link.
  - Face value.
  - Announcements as a fallback.
- **Fair value** (`fairvalue.with_market_rf`): the 10-year PKRV stands in only when SBP's 10-year PIB yield is
  missing, and it is labelled "PKRV". SBP's own figure is never overridden.
- **Portfolio review and plan** (`pf/engine.py`, `pf/cma.py`): use the same rate fallback.
- **Trade card** (`tradecard.khi_rows`): a "Leverage" row (MTS Rs m financed over 10 days, futures OI % of free float)
  and, during the session, an "Order flow today" row (VWAP, buyer-initiated share by the quote rule, last bid / ask
  sizes). It is information only, not tested.
- **Daily archive** (`archive.khi_rows`): `archive-khi-YYYY-MM-DD.csv.gz` (kind, sym, date, key, value), uploaded to
  the public release `archive` on weekdays. It holds MTS, MFS, futures OI, settlement, leverage, index P/E, breadth,
  PKRV, KIBOR, commodities, grain, fund NAVs and research titles. This is history that is not kept anywhere else
  (MTS and futures by stock), for future tests.

## Deliberately not used (and why)

- **Rupee gold and silver prices**: sources disagree and our rule is that gold per tola is never shown. Commodity lines
  keep USD / cents units only.
- **The site's "Debt to Equity"**: it counts every liability (FFC 223%). We use borrowings over equity instead (FFC 59%).
- **The site's beta**: we compute our own one-year beta everywhere (one definition on every card).
- **Live constituents' volume as an intraday source**: `khi_probe` first records whether the prices are truly live.
  The site would only replace the stale scstrade all-stock table after the probe shows it agrees with the live view.
- **Order flow and leverage as signals**: none of them has been back-tested. They are shown as information. The archive
  is collecting their history so they can be tested later (about 6 months of data needed).
- **FIPI / LIPI by sector, economic indicators, sector summary**: scstrade, SBP and PBS already feed these; kept as a
  reader for cross-checks.

## Switches

In `config.yaml`, `khistocks:` holds `enabled` plus one switch per use: brokers, context, lab, sotd, fair_value, trade,
archive. Setting one to `false` turns that use off; a missing switch counts as on.

## If the site stops answering

- A 403 pauses it for 6 hours, other failures for 30 minutes. Every feature falls back to what it did before.
- KSE Alert's Cloudflare started refusing GitHub on ~28 Nov. If Karachi Stocks does the same, the daily 23:45 audit
  lists it as a paused source.

## What the site's data does and does not give as an EDGE (tested 9 Dec 2026)
Script `research/khistocks/market_timing.py` (+ `.out`): the stock-level footprints added up for the WHOLE market
(189 stocks' delivered share since 2016, 102 stocks' margin financing and 123 stocks' futures open interest since 2021)
and the BRIndex100 P/E (since Aug 2020), bucketed by their own trailing-250-session percentile, against the KSE-100's
next 20 / 60 / 120 sessions (sampled every 20th session; halves shown).
- Delivered share (market, 20-day): high minus low +1.5% over 60 sessions, t 0.5. No timing signal.
- Margin financing (MTS) 20-day change: high minus low -1.1%, t -0.3. None.
- Futures open interest in days of value traded: high minus low +3.4%, t 0.8. None (opposite of a warning).
- Index P/E: percentile buckets contradict each other (low +0.9%, mid +16.5%, high +8.7%); absolute bands 0-6 gave +8% over
  60 sessions vs +4.7% at 8+, on only 5.6 years that include one boom. Not an edge. (Today 7.2.)
- Broker research: the site's archive starts about 2022-23 and holds sector, macro, technical and daily notes (6 'company'
  notes in two weeks, all sector reports from JS Global / AHL / Next Capital): no stock-level call history to test.
=> The site's value is DEPTH and ACCURACY (20-year statements for the fair-value and five-year studies, payout history,
cross-checks of scstrade, stock-level trap warnings), not a market-timing signal. Untested still: intraday order flow
(needs ~6 months of the archive) and a KSE-100 rebalancing preview (needs PSX's index rules and past constituents).

