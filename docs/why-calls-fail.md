# Why our calls fail, and what a dependable call looks like (25 Dec 2026)
Scripts and full output: `research/why_calls_fail/` (rules, same_stocks, accounts). KSE-100 members at each month end (point-in-time
proxy), 2011-2026, bought at the next open, dividends included, 1% round trip. Limits: failed companies are missing from the price
file; the income rule was chosen on this same history; monthly calls overlap, so 12-month results hold only ~14 independent years.

1. **Time.** Profit growth and price move together only slowly: link 0.08 over 1 month, 0.33 over 12, 0.48 over 3 years.
2. **Ceiling.** Knowing next year's profit exactly, the best fifth still failed to beat the middle stock 30% of the time.
3. **Price paid.** Rising profit + 15% ROE without a price rule: 52% beat the middle stock. Dividend rule: 68%. With profit not falling: 73%.
4. **Handling.** The same 1,765 calls: 7% stop / 10% target +2.4% each (59% made money); held 12 months +45% (79%).
5. **Basket.** 4+ stocks held 12 months made money in 87% of start months (income) and 89% (profit not falling, 65 start months).
6. **Weak period.** 2012-2018: made money 72%, but no better than the average stock.
7. **Accounts 2015-2026** (0.5% a side): income 24.7% a year, worst -29%; two engines 25.0%, -29%; KSE-100 (dividends in) 14.4%, -49% (our member basket 16.3%, -46%);
   T-bills 11.4%. Two engines: 12-month windows made money 85%, beat T-bills 69%, beat the KSE-100 83%.
8. **Candidate:** profit check on income buys 28.2% against 24.7% (t 1.3), better in both halves; with growth 26.8% against 25.0%.
