# Dividends, the 20-day average and "price magnets" (tested 8 Dec 2026)

Umer asked: add the 20-day moving average, dividend skipped and dividend growth to the research, and find "the price
a share always tries to reach, like a magnet". Scripts: `research/dividends_magnets/` (`dl.py` downloads the price
history to `data/history_2010.csv.gz`; `magnet.py`, `divma.py`; outputs `*.out`).

Method: 2010-2026, liquid stocks (Rs 2m+ a day), entry at the next session's open (skipped if locked at the upper
limit), outcome after 20 and 60 sessions minus same-size liquid stocks bought and sold the same days, before costs
(about 0.75% a round trip). Both halves (2010-17 / 2018-26) and the years positive are shown.

## Is there a "magnet price"?

No. For every candidate level 2-15% away (20/50/200-day averages, the volume-at-price peak, the 52-week VWAP, round
numbers, unfilled gaps) the control is a level at the SAME distance on the other side of the price, same stock,
same day. A magnet would be touched more often than its mirror.

| level | touched within 20 sessions | mirror | return toward it |
|---|---|---|---|
| 20-day average | 59.0% | 62.9% | -0.3% |
| 50-day average | 49.7% | 54.6% | -0.5% |
| 200-day average | 41.6% | 45.1% | -0.4% |
| volume peak (POC) | 47.2% | 50.8% | -0.6% |
| 52-week VWAP | 42.5% | 45.9% | -0.3% |
| round numbers | 59.9% | 59.8% | +0.1% |
| unfilled gap ABOVE | 55.3% | 48.1% (14 of 17 years) | -0.3% |

Every average was reached LESS often than its mirror: prices drift away from them (trends persist). The only
real effect is that gaps above get filled a bit more often, and buying for it earned nothing. Over years, the
anchor is earnings power: the fair value. Live: `ta.MAGNET` / `MAGNET_SHORT` on Lab cards, the note and the AI dossier.

## 20-day average

Above a RISING 20-day: +0.7% vs similar stocks over 3 months (51,949 stock-weeks, 14 of 17 years, t 5.8); below a
FALLING one -0.6% (3 of 17 years). Reliable, but smaller than trading costs: trend information, not a signal.
20%+ below the 20-day: +3.1% but halves -5.6 / +5.3 (not reliable). Live: `ta.read` -> sma20 / sma20_up, `ta.lines`.

## Dividends (`pipeline/divrecord.py`)

Cash dividend % of face value summed per fiscal year (interims + final), year counted once its FY/CY result is out.
| status | n | 60 sessions vs similar | halves | verdict |
|---|---|---|---|---|
| raised 10%+ | 412 | +2.5% (median -0.8%, t 2.4) | +2.5 / +2.6, 11 of 16 yrs | small edge, ~+1.7% after costs |
| raised 3 years in a row | 114 | +2.2% (median +1.9%, 56% beat) | +1.6 / +2.7 | weak |
| skipped | 113 | +2.4% | -11.2 / +3.2 | NOT reliable: the bad year is priced in first |
| no dividend two years running | 454 | -2.3% (t -2.0) | -3.7 / -2.3, 4 of 12 yrs | weak warning |
| cut below 2/3 | 120 | -1.5% | +2.0 / -2.5 | not reliable |
| interim skipped | 235 | +1.6% | +3.2 / +1.1 | not a sell signal |

Growth per ORIGINAL share counts bonus issues (later dividends x (1 + bonus %)). Live: Lab dossier + card panel
"Dividends and deals", Stock of the Day analysis page.
