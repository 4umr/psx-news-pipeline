# Dividend swing and the 10x-dividend rule (study, 14 Dec 2026)

Umer's teacher (a swing trader) trades bank and other dividend stocks like this:
1. Prices peak before the dividend meeting; after the ex-date they fall MORE than the dividend (Rs 10 dividend, Rs 15-20 fall).
2. So sell before the ex-date and buy back on the dip, then sell again near the old peak. Take the dividend only if no dip comes.
3. Value anchor = 10x the annual dividend (MCB Rs 36 -> Rs 360, UBL Rs 32 -> Rs 320). Buy at or below it in tranches, more on
   bad news. Sell at last year's peak if the dividend was not raised and nothing changed in the business.
4. Swing the range several times a quarter. Pre-open orders placed at night.

Scripts: `research/dividend_swing/study.py` (ex-date, windows, strategies, yield buckets, rule as trades),
`study2.py` (pre-announcement run-up, portfolio, dividend traps, bank dip swings), `study3.py` (fixed market yardstick,
sell-and-rebuy at ex+20, today's list). Outputs `study.out`, `study2.out`, `study3.out`.

Data: `data/history_2010.csv.gz` (adjusted via PSX reference price: daily total return = c / ref - 1), `data/results.csv.gz`.
Cash dividend events 2011-2026 matched to announcements (no bonus in the same event), liquid (20-day median value traded
>= Rs 10m), dividend >= 1% of the price: 1,027 events, 149 stocks. Yardstick = equal-weight liquid market. Costs 0.25% a side,
dividend withholding tax 15%. Old dividends are divided by later bonus / split factors (BAFL 2026 bonus) so the trailing
dividend is per share of today.

## Verdicts

| Claim | Result | Verdict |
|---|---|---|
| Falls more than the dividend on the ex-date | Close falls 0.89x the dividend (median 0.94x); open 0.70x; only the intraday LOW is 1.45x. Banks 0.86x | FALSE at the close |
| Falls 3-4 dividends after the ex-date | Peak before to trough after = 4.4x the dividend, but the same window 60 sessions earlier (no dividend) = 3.8x | Normal volatility, not a dividend effect |
| Price runs up before the dividend | +2.2% in the 20 sessions before the announcement, but only in hindsight (events selected because a dividend came). Tradeable test (expected payers, buy 5 sessions before): -0.5% to the announcement, +0.2% to the last cum day | Not tradeable |
| Sell before, buy back after | Sell last cum day, buy back at the ex-day close -0.07%; buy back at ex+5 +0.2%; limit order 1.5 dividends lower (else ex+20) wins 80% of the time but -0.67% on average (t -3.0); sell at the announcement -1.8%; sell last cum day and rebuy at ex+20 -1.3% (banks -0.2%, before 2019 +1.3%, since 2019 -1.0%) | Costs money on average. Only exception: after a 5%+ run into the ex-date, sell the last cum day and buy back at the ex close +0.4% (t 2.3), small |
| Short swings in banks (buy 5% under the 20-day average) | +0.28% (t 1.1) vs random entries +0.09% | No edge |
| **10x dividend anchor (yield >= 10%)** | Consistent payers, next 12 months vs the market: yield < 4% -1.7%, 6-8% +3.9%, 10-12% +6.9%, 12-15% +11.3%, 15%+ +16.0% (11 of 15 years) | **TRUE: the real edge** |
| Sell at last year's peak if the dividend was not raised | At the 52-week high, not raised: -0.7% over 12 months (t -0.3). At the high WITH a raise: +8.2% (t 4.8) | Half true: do NOT sell at the high when the dividend was raised |

## The rule as money (monthly, 2012-02 to 2026-11, 20% cap a stock, cash at the policy rate, costs)

Buy consistent payers (paid in each of the last 2 years) at yield >= 10%; sell at the 52-week high without a dividend raise,
or when the yield falls to 8%.

| Portfolio | CAGR | Volatility | Worst fall | Rs 1m becomes |
|---|---|---|---|---|
| Yield >= 10% (avg 8.5 names) | 27.6% | 19.9% | -32.6% | Rs 37m |
| Yield >= 12% | 26.0% | 18.9% | -31.3% | Rs 31m |
| Banks only, yield >= 10% (avg 2.6 names) | 25.0% | 16.6% | -18.8% | Rs 27m |
| All consistent payers, no rule | 21.0% | 24.0% | -59.8% | Rs 17m |
| Liquid market, equal weight, total return | 19.5% | 27.6% | -59.8% | Rs 14m |
| KSE-100, price only (add ~5% a year for dividends) | 20.0% | 20.3% | -42.2% | Rs 15m |
| T-bills | 11.3% | | | Rs 5m |

By period: 2012-18 the rule made 21.3% vs liquid market 24.5% and KSE-100 17.9% (price): it LAGGED the market there
(banks only 11.7%). 2019-26: 33.3% vs 15.3% / 21.8% (banks only 38.0%). The edge is mostly from the high-rate years and the
2023-25 re-rating of cheap dividend stocks. Rule as single trades: yield >= 10% +16.6% vs the market per trade (t 4.4,
9 months), entries 2011-18 +2.9%, 2019-26 +23.2%.

Why it feels like "never in loss": the rule portfolio was never more than 13 months under its old high (KSE-100 price: 76
months, May 2017 - 2023); 12-month periods with a loss 7% vs 27%. Worst 12 months -30% (KSE-100 -29%).

Dividend cuts: yields of 15%+ were cut by 20%+ within a year in 44% of cases (still +7.1% when cut, +27.4% when kept);
10-15% yields cut in 23% (-0.4% when cut, +12.9% kept). Profit covering the dividend 1.2x+ +15.3% (2011-18 +0.5%).

## Limits
- Regime: weak 2011-18. Survivorship: only stocks listed today. Overlapping 12-month windows (fewer independent tests).
- Tranches and "buy more on bad news" were NOT tested.
- KSE-100 comparison is price only.

## Today (panel 7 Dec 2026, trailing 12-month cash dividend per share of today)
Yield >= 10%: NBP 19.9% (profit covers 0.92x), POL 15.0%, BAFL 13.2%, KAPCO 11.1% (not raised), INDU 10.9%, APL 10.6%,
BOP 10.3%. Just below: UBL 9.8%, HUBC 9.5%, MCB 9.3%, BAHL 9.2%, AHCL 8.9%, NCL 8.8%, FFC 8.7%, HBL 8.3%.
None at the 52-week high. Teacher's anchors: MCB 10x = 360 vs 386 (7% above), UBL 320 vs 327.7 (at the anchor).
