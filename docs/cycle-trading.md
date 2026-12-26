# Cycle trading on PSX: what people do, and what beat holding (27 Dec 2026)
Scripts `research/cycle_methods/` (test, robust). KSE-100 members trading Rs 5m+ a day, 10 slots, next open, 0.5% a side, idle cash in T-bills, 15% CGT and
dividend tax. Holding the KSE-100 over 2012-26 after 15% CGT at the end: 19.6% a year, worst fall -51%.
| Method | A year | Worst | Trades won |
|---|---|---|---|
| Range: buy near the 1-year low, sell near the high | 10.7% | -54% | 71% |
| Range, only when profit is not falling | 11.1% | -46% | 68% |
| Trend: above / below the 200-day | 17.0% | -63% | 32% |
| 10% dividend yield + profit not falling, sell at 8% yield | 18.6% | -19% | 65% |
| Cement and autos only while SBP cuts, T-bills while it hikes | 24.6% | -40% | 92% |
| Cyclicals while SBP hikes (the reverse) | 4.6% | -67% | 47% |
- Rate cycle checks: the same shares always held 23.1% / -67%, so the timing mostly cut the fall; acting 60 sessions late 23.4%, 120 late 14.1%; banks while
  cutting 21.4% / -23%; the KSE-100 only while cutting 22.5% before tax against 20.8% always held. Only four full cutting phases; in 2024-26 cement and autos
  (+106%) lagged the KSE-100 (+146%).
- Buying the KSE-100 only after a 10 / 20 / 30% fall: 10.4 / 7.1 / 8.3% a year before tax against 20.8% held.
- Listed-today shares only, sectors chosen after seeing history. Not live.
