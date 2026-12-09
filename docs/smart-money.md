# Smart money on PSX: what the data shows (tested 8 Dec 2026)

Umer: "smart money traps individuals' money; track smart money so we never get trapped; research how this
actually works in the market and start alerts". Scripts: `research/smart_money/` (`dlflows.py` -> data/flows_by_type
.csv.gz; `dlstock.py` -> data/khi_stock/SYM.json; `flowtest.py`, `stocktest.py` + `.out`). Live: `pipeline/
smartmoney.py`, run after the close in swing.yml (`swing.scan`), config `smart_money`.

## 1. Who is "smart"? (NCCPL weekly flows by investor type and sector, 2019-2026, 411 weeks)
Nine investor types (foreign, individuals, mutual funds, insurance, banks/DFIs, companies, brokers' own trading,
NBFCs, other organisations) x 10 sectors. 4-week net / gross per type.
- Sector level (most bought minus most sold sectors, next 12 weeks vs all liquid stocks): no type reliable.
  Foreign +3.4 / -5.5 by half; institutions combined +1.2 / +0.7, 3 of 8 years; companies +3.0% (7/8 years, t 1.3,
  weak); banks -1.3%; individuals -0.2%.
- "Trap": individuals buying (top 30%) while institutions sell (bottom 30%), same sector-week: +0.8% over 12 weeks,
  median -0.6% (n 644) = NOT a trap. The reverse +1.5%, median -0.8% = no edge either.
- Market level (all sectors, next 12 weeks, equal-weight liquid market): after heavy FOREIGN selling +9.3% vs +3.4%
  after heavy foreign buying (correlation -0.31 / -0.14 in the halves); institutions combined +8.6% after selling
  vs +6.5% after buying; individuals +9.6% after heavy buying vs +5.7% after selling.
=> On PSX, following foreigners or institutions has not worked. Foreigners were if anything contrarian.

## 2. Stock-level footprints (Karachi Stocks: MTS, futures OI since Apr 2021, delivered % since 2016; 194 stocks)
Weekly samples, liquid Rs 2m+, next open, vs same-size liquid stocks, 60 sessions; halves 2021-23 / 2024-26.
| footprint | n | 3 months | halves | verdict |
|---|---|---|---|---|
| up 15%+ in 20 sessions (yardstick) | 5,428 | +1.0% | +0.7 / +1.1 | |
| up 15%+ and margin (MTS) shares +0.4 days of volume | 335 | +0.6% (median -4.5%) | -0.1 / +1.3 | not a warning |
| MTS build-up top 10% + up 15%+ | 279 | +1.6% | +0.3 / +2.5 | not a warning |
| **up 15%+ and futures OI +0.5 days of value traded** | 951 (99 stocks) | **-1.3%** (median -6.0%, 37% beat) | -1.9 / -0.9 | weak warning (live rule) |
| futures OI build-up top 10% + up 15%+ | 568 | -1.6% (median -6.1%) | -1.6 / -1.6, 2/6 yrs | weak warning |
| lowest delivered share (bottom 20%: day-trader stocks) | 8,015 | -1.3% (median -4.8%) | -2.5 / -0.4, 1/6 yrs | weak warning |
| highest delivered share (top 20%) | 8,220 | +1.9% | +3.3 / +0.8 | weak, not used |
| rally + delivery falling ("speculative") | 2,786 | +1.2% | | not a warning |
| rally + delivery rising ("accumulation") | 839 | +0.3% | | no edge |
An early read on 120 stocks showed MTS + rally at -1.8% / 20 sessions; with all 194 stocks it vanished: small
samples mislead. Futures rule by year: 2021 -1.7, 2022 -2.6, 2023 -1.7, 2024 -2.8, 2025 0.0, 2026 +1.1.

## Live (swing.yml, after the close)
- Liquid stocks up 15%+ in 20 sessions -> Karachi Stocks futures OI + MTS for each (40 days) -> flagged when futures
  OI rose by 0.5+ days of 20-day value traded; MTS shown as context. One open alert per stock; logged in the swing
  state `smart` and scored after 20 sessions against similar stocks (`swing._track`), record line in each message.
- Fridays: who bought and sold over the last 4 weeks by investor type (NCCPL via scstrade), with the tested facts.
- Never a sell / short call; information only.

## Daily smart-money note (built 9 Dec 2026) - `pipeline/smartflow.py`
- Umer: "trap alerts, smart money buying and exiting, daily, the moment it happens". Private note to the bot chat once
  a trading day, as soon as NCCPL's investor-type data is out (about 17:00-19:00 PKT; no free source shows who
  trades DURING the session: PSX publishes no client-wise or order-book data).
- Source: scstrade `FIPILIPI.aspx/loadfipisector` (every investor type by sector, USD m). SHARES ONLY: the same table
  holds the bond market ("Debt Market"), where funds and banks trade billions with each other (8 Dec: funds -Rs 4.4bn,
  banks +Rs 5.1bn was this, not shares), so that sector is left out.
- ENTRY / EXIT = a smart type (mutual funds, banks / DFI, insurers, brokers' own trading, foreigners) buying or selling
  $1.8m+ (about Rs 0.5bn) for 3 sessions in a row, or $7m+ in one day. TURN = sign change after 3+ sessions the other
  way. Names the sectors involved, shows every type's net, a retail-in / institutions-out line, foreigners by sector.
  History (20 sessions, backfilled at first run) in state `smart_flow` (public data).
- The tested result is printed on every note: following these groups did not work on PSX. Information only.
- Trap alerts at stock level (rally + futures open interest build-up) stay in `smartmoney.py`, after the close.

