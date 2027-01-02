# Never-skipped dividend list (27 Dec 2026)
Scripts: `research/dividend20/` (order: s1 screen, s3 statements, ver third-source check, tt 12-month profit, out ranking, write files; paths point to a scratch folder).
- 482 stocks -> 83 regular payers trading Rs 2m+ a day -> 45 paid in each of the last 10 years -> 20 in Tier A or B (Engro Powergen Qadirpur left out as a trap).
- Tier A (never cut): MEBL, HINOON, COLG. Only POL is at its buy price (Rs 708 for 10% net); with a 6% risk premium it is Rs 655, so above.
- Karachi Stocks shows 0 for some paid years (APL 2023, SPEL 2023, SNGP 2023-25, NPL 2021): check results announcements and PSX's ex-date price adjustment before calling a year skipped.
- NICL is Nimir Industrial Chemicals, not an insurer. NATF's Rs 18 (Oct 2025) included about Rs 15 one-time.
- Splits in 2025-26: LCI and SYS 5:1, UBL 2:1, MTL 2:1, SRVI 10:1, NATF 5:1.
- Ten-year total return, 15% dividend tax, reinvested (`total_return.py`, checked by `total_return2.py`): FFC 30.7% a year, UBL 22.1%, HMB 22.2%; the three equally 25.6% against
  13.6% for the KSE-100 and 11.3% inflation. Past 5-year winners did NOT repeat (rank link -0.12 and -0.07 on liquid stocks): never project past returns forward.
- Stagnant test (`stagnant.py`, 24 May 2017 to 30 June 2023, KSE-100 -22% with dividends, T-bills 8.6% a year after tax): dividends alone beat T-bills at
  EFERT 17.7%, POL 12.8%, DCR 10.1%, FFC 9.3%, MEBL 9.0% of the starting price; HMB 8.2% just missed. On 24 Dec 2026 only POL (12.1% net) beats the safe rate (11.0%).
- All phases (`all_phases.py`, 7 market phases and rolling windows 2010 to 2026, dividends after tax, against T-bills): no stock won all 7. MEBL and POL won 6. MEBL beat T-bills in
  every rolling 5-year window. Beating T-bills often before mid-2018 did NOT predict it afterwards (rank link about 0), so this is a record, not a forecast.
- Mix against inflation (`beat_inflation.py`): shares 40% / T-bills 45% / gold 15%, rebalanced yearly. With the KSE-100 as the share part since 2008: 13.7% a year, worst fall -20%, beat
  inflation in 76% of 5-year windows. With the dividend rule since 2015: 83%, worst 5 years 2.4% a year below inflation. In 2021-23 (prices +57%) only gold kept up. No mix is guaranteed.
- Tax: an INDIVIDUAL filer pays 15% on government securities (20% is for others).
- More risk (`more_risk.py`): with the plain KSE-100 more shares hardly paid (since 2008: 40% shares 13.7% a year, 70% 14.6%, 100% 12.9%; worst fall -20 / -42 / -65%). With our monthly
  rule-picked shares since 2015: 18.9 / 23.7 / 26.4%, but 2015-22 alone the 80% mix made 11.9% (inflation 9.7%). Best balance 70 / 15 / 15. Never quote 20%+ as an expectation.
- The four yield picks checked (`four.py`): POL never skipped, 1 cut (2025), DPS +13.0% a year; APL never skipped, 5 cuts, +8.7%; INDU never skipped, 4 cuts, +6.0%, free cash 0.5x of dividends;
  BAFL skipped 2016, then raised steadily. APL and INDU grew slower than inflation (11.3%). HMB: profit down on a year ago in each of the last six quarters.
- Five years only (`five_years.py`, `old_companies.py`): 70 / 15 / 15 beat inflation in 69% of 5-year windows with the KSE-100, 88% with the rule since 2015. Moving shares to T-bills in the last
  18 months, or locking in gains early, did not improve the odds. Of 25 old companies only MEBL beat inflation in every 5-year window; 13 did so less than 60% of the time.
- How often to review (`review_often.py`, 2015 to 2026): monthly 27.4% a year with 44 new names a year, every 3 months 25.1% / 28, every 6 months 22.8% / 18, yearly 19.7% / 11.
- Review frequency: a frozen split reviewed every 3 months was chosen over monthly changes.
- The plan split (`yield_growth.py`): dividends and profit about 7.1% a year after tax on Rs 40 lakh (shares alone 7.6%). Price growth of today's 13 names: about 8% a year over 10 years, 22% over
  5. Together about 13% with 8% price growth, 16% needs about 12%. Income alone does not beat 8% inflation.
- Dividend payers only (`income_only.py`, `few_payers.py`): 28.7% a year with a 3-month review against 25.1% for both halves (2015-26), worst fall -26%; 2015-20 only 12.9%. Yearly review drops it to
  22.9%. Yield floor 8.5% instead of 10%: 26.6%.
- Dividends since Dec 2021 as a yearly share of the price then (`cost_yield.py`): UBL 28%, FFC 25%, BAFL 23%, HUBC 23%, POL 20%, EFERT 19%, HMB 18%, MCB 18%; inflation about 14% a year.
- Do high-dividend shares keep paying in a crash? (`crash_income.py`, `five_income.py`): shares yielding 10%+ paid LESS over the next 12 months in 13 of 14 years since 2012 (-76% into the covid year). But
  POL, APL, BAFL, MCB and FFC together (chosen with hindsight) paid more every year from May 2017 to May 2023 (5.2% of the price rising to 9.8%) while their price fell 28%.
- All in dividend shares against 15% gold: typical 5 years Rs 79 lakh against 85, worst 53 against 59 (3-month review).
- Plan POL, BAFL, HUBC, MCB, APL, FFC, gold through every phase (`final_phases.py`, names picked with hindsight): yield 10.6% before tax, 9.1% after (8.2% on the whole). Beat inflation in 4 of
  7 phases and 76% of 5-year windows; worst 5 years Rs 40 -> 50 lakh, typical 86. Lost years 2017-23: +52% against inflation of +119%.
- Wide screen (`wide_yield.py`) and swaps (`swaps.py`): OLPL yields 11.2% net, paid every year, profit up 3 quarters, but trades only Rs 1.3m a day (hidden by the Rs 5m filter). HUBC, MCB and APL dragged in
  slumps. Mix (MCB and HUBC out: neither passes the 10% rule; APL does).
- 2017-19 bust (`bust.py`): only 6 of 81 liquid shares rose; EFERT +28%, FFC +10%, BAHL +12%; refineries -82%, steel -79%, cement -77%. STPL's series is broken.
- Scenarios (`scenarios.py`, starts since mid-2016, hindsight names): Rs 40 lakh after 5 years worst 58, middle 84, best 223; bull Jan 2023 to Jan 2026 +67% a year. Pushing the net yield to 10.5% (POL, BAFL,
  APL, OLPL) made every slump worse and the 10 years 18.4% instead of 22.8%: weights stay. Yield on cost passes 10% in year 3 if dividends grow 8% a year.
- Formula check of the six (`six_checks.py`): yield plus fundable growth = APL 17%, BAFL 17%, POL 16%, FFC 15%, OLPL 14%, DCR 9%; plan about 14% a year. FFC is above its fair value (538 / 323), DCR's dividend
  model value is far below its price (book value Rs 38). Buy zones and fair values are from 24 Dec 2026.
- Sideways (`sideways.py`): with prices flat but dividends growing 6 to 8% and reinvested the plan makes about 9.6 to 10% a year over 5 years (Rs 63 to 65 lakh), T-bills at a constant 11% Rs 67 lakh, T-bills
  with rates falling to 10% Rs 62 lakh. Real flat years 2017-23: plan +80%, T-bills +68%, but the shares alone +52%; gold made the difference.
- 2026 (`year2026.py`, 31 Dec 2025 to 24 Dec 2026): KSE-100 -3.9%, the six shares +13.5% (price +4.0%, dividends 8.9% after tax), gold -17.1%, plan +10.4% (Rs 40 -> 44.16 lakh). BAFL's 5 May dividend is Rs 1.50, not
  the Rs 3.00 in scstrade's reference price; Yahoo's PKR=X was wrong in late December 2026 (267 against SBP 276).
- Audit before locking (`audit.py`, `lock_mix.py`): prices and last-12-month dividends of all shares match PSX and the ex-date drops (except BAFL's 5 May). DCR replaced by HUBC on fundamentals (HUBC 8.9% net, P/E 5.3,
  fair value 227 to 261; DCR 5.7% + 3.5% growth is below T-bills), though DCR was steadier in slumps. Mix = 9.6% net now, 10% at about 4% lower prices.
- Why 5-year periods lost to inflation (`why_failed.py`, final six, starts 2011 to 2021): every failure started between 2015 and early 2019, at high prices and low yields, and most ran into 2021-23 inflation.
  Starting yield under 6%: beat inflation 0% of the time (11 starts); 6 to 7.5%: 50%; 7.5 to 9%: 63%; 9%+: 100% (70 starts, but overlapping, really 2 or 3 separate periods, and names picked with hindsight).
- ENTRY RULE tested on every payer among KSE-100 members, not only our picks (`buy_rule.py`, 2011+, 6,853 stock-months, overlapping): net yield 9%+, paid both years, latest quarter's profit not below a year ago,
  payout under 80% -> beat inflation over 5 years 92% (all payers 36%), over 3 years 82%, lost money over 3 years 9%. 252 cases, 31 companies, starts bunched in 2012-14 and 2020-23 (over half beat in 4 of 7 start years).
  Yield under 4%: 30%. Payout over 100%: 48%. Yield minus T-bill rate did not help.
- Season (`season_low.py`): KSE-100 February up in only 25% of years, March -3.8% average since 2019; April, July, November strong. Waiting for a dip from the high did not improve the next 12 months.
- FFC fails the rule (7.4%, buy price Rs 472): it waits. UBL fails on profit (-13%) and has the FinCEN proposal of 2 Dec 2026; BAFL preferred.
- CORRECTION: second, independent test of the entry rule (`rule_second.py`, `rule_second_read.py`: quarter ends 2012-2026, dividends from ex-date drops, every liquid payer still listed): 5 years beat inflation 76% (45 cases, 21 companies),
  3 years 76% (95), all payers 39 / 45%. The 92% of `buy_rule.py` had 59 overlapping cases in 13 companies, starts 2015-21 only: do not quote it. 2015-18 starts 33%. Cut-offs 8-10% yield and 70-100% payout: 73 to 85% (`rule_robust.py`).
- Run as a portfolio (`plan_as_run.py`, max 20% a share, sell on no dividend, loss or two weaker quarters): 21.7% a year against KSE-100 18.5%, worst quarter-end fall -48%, beat inflation in 55% of 5-year periods; max 10%: 18.2%, -20%, 57%.
  It did not beat the swing rule (23%, -11%). `final_mix.py` takes the weights on the command line: never store the owner's amounts here.
- Two outside reviews of the plan (`review_points.py`, same engine, 2012-2026): max 15% a share and cut back above 22.5% = 20.0% a year, worst quarter-end fall -29%, 57% of 5-year periods beat inflation (20% limit: 21.7%, -48%, 55%); 10%: 18.2%, -20%, 57%;
  a 35% sector cap on top of 15% lowered the return (20.3 to 18.6%) without lowering the fall (30% cap on the 20% version: 18.6%, -42%); 15% tax on gains costs about 1.8 points a year. Before 2019 only 8 of 15 passing cases beat inflation.
- INDU: the 2026 annual report shows possible customs duty of Rs 73.3bn in all (13.7 + 12 + 19.7 + 27.9, no provision; about Rs 930 a share). The Rs 19.7bn quoted earlier was one year. IPP dividend tax 7.5% confirmed (FBR rate card 2027).
- Every phase since January 2008 (`phases_final.py`, `phases_value.py`; five shares plus a third in T-bills, reset yearly, names picked with hindsight): 18.0% a year against KSE-100 14.2%, T-bills 9.5%, inflation 10.2%; worst fall -46% (KSE-100 -69%).
  2008 -41% / -69%, 2017-19 -16% / -46%, COVID -27% / -37%, 2021-23 +14% / -21% (inflation 39%), bull 2023-26 +250% / +393%, 2026 +5% / -12%. 5-year windows since 2008 beat inflation 78% (starts since 2016 only 51%), never lost money.
- Valuation then and now (basket P/E, yield after tax): May 2017 8.1 / 5.8%, Aug 2019 5.3 / 8.9%, Mar 2020 4.2 / 10.3%, Jun 2021 5.4 / 8.2%, Jan 2023 2.5 / 18.5%, Jan 2026 7.3 / 7.1%, 24 Dec 2026 5.3 / 9.9% (normal APL profit). Median P/E of liquid shares: 13.7, 4.5, 6.6, 12.8, 4.2, 11.3, 7.2.
  At today's profits the Aug 2019 multiples would mean shares +3%, Mar 2020 -18%, Jan 2023 -48%. 2008 valuations not verified (source prices may be adjusted).
- Gold's job (`gold_job.py`, Comex x USD/PKR since January 2008, 8 broken Yahoo dollar rates removed): 2008 crash +23%, 2017-19 bust +86%, COVID crash +9%, 2021-23 slide +50% (inflation 39%), 2026 fall -28%. KSE-100's worst 15% of months: gold +3.3%, up 68%. Rupee down 3%+ in a month: +5.5%, up 79%.
  It rises through the dollar, not by itself: October 2012 to December 2015 -34%, 2026 -17%, when world gold fell and the rupee held. A tenth in gold taken from T-bills: 17.9 to 18.8% a year since 2008, 2017-19 bust -14 to -7%, 5-year windows beating inflation 78 to 81%; hardly helps in a 2008 (-40 to -38%).
- T-bill maturity (`tbill.py`, `tbill_test.py`, PKRV curve since 2006, after 15% tax, 239 monthly starts): one 12-month bill beat rolling 3-month bills in only 33% of years; 75% when SBP cut 1+ point in the next year, 16% when flat, 1% when it raised.
  A 5-year bond beat rolling 12-month bills in 89% of starts with the policy rate at 11%+ (62 overlapping starts), 43% below 11%. 24 Dec 2026: 12M minus 3M 0.41 points, outlook split (Topline 12% to June then 11%, Standard Chartered 13% by June).
  FBR card 2027: 15% on government securities for individual filers. Non-competitive bids get the weighted average (23 Dec: 12.21 / 12.40 / 12.59 / 12.80), not the cut-off.
- Against everything else (`alternatives.py`, 27 Dec 2026). Same windows to 23 Dec 2026, 1 / 3 / 10 years: the rules run as a portfolio +2 / +197 / +482%, KSE-100 -2 / +171 / +259%,
  T-bills after tax +10 / +44 / +171%, inflation +10 / +24 / +193%. Funds (Karachi Stocks table, 23 Dec): median of 24 equity funds -8 / +138%, only 4 of 24 beat the KSE-100 over 3 years; index ETFs
  over 3 years UBL +227%, NIT +196%, NBP +180%. Rs 100 after 5 years, taxes and dealing costs off: bank TFC 162-166, sukuk 170, 5-year PIB 167, money market fund 149, house rented out
  132 / 159 / 185 at price growth 3 / 8 / 12%, plot built and rented 124 / 151 / 175, empty plot 106 / 130 / 153, inflation at 8% 147. Zameen asking prices since Dec 2010: Karachi 10.8%,
  Islamabad 11.3%, Lahore 11.6% a year (asking prices, not sales). Rent about 5.7% of price before costs (Global Property Guide, Lahore Q1 2026).
- Live tracker: `pipeline/longplan.py`, `/lp` in the bot chat.
- Every PSX ETF since its first trading day (`etfs.py`, `etfs.out`, 27 Dec 2026; Karachi Stocks daily prices, dividends from the exchange's reference price after 15% tax, duplicates and a unit merger repaired;
  before-tax 3-year returns sit 2 to 18 points under the funds' published NAV returns because units trade away from NAV). A year since listing, ETF / the rules / KSE-100: UBL 27.7 / 37.9 / 29.6, NIT 29.0 / 37.9 / 29.6,
  Meezan 16.5 / 38.5 / 26.3, NBP 24.4 / 38.5 / 26.3, JS Momentum 22.5 / 42.0 / 30.1, Alfalah Consumer 12.3 / 41.6 / 30.1, HBL Treasury 12.5, JS Banking 67.6 / 54.9 / 48.7, Mahaana 28.4 / 45.9 / 39.8.
  By phase (UBL, NIT / rules / five chosen shares with T-bills and gold / KSE): recovery 2020-21 +41, +44 / +53 / +28 / +67; slide 2021-23 -23, -12 / 0 / +18 / -21; bull +425, +378 / +491 / +265 / +393; 2026 fall
  -14, -12 / -3 / +2 / -12. Before ETFs: 2012-17 bull rules +181 vs KSE +284, 2017-19 bust -37 vs -46, COVID crash -22 vs -37. The rules were written after seeing this history and use only shares still listed.
- House, plot or the dividend mix on Rs 150 lakh (`house_vs_plan.py`, 28 Dec 2026; estimates, sold at the end, tax and costs off, rent 5.7% of price, property +8% a year). 5 years: mix 284 (flat prices 247,
  slump 207), T-bills 252, house rented out 239, inflation 220, plot 195. Someone who needs a home: own it 188, mix and pay rent 222 (flat prices 189, slump 152). A rented house equals the mix only at property
  growth of 12.7% a year. Rules checked: 15% tax on property gains bought after 1 July 2024 for filers, rent taxed inside total income after a one-fifth repair allowance (8% assumed), section 7E removed July 2026.
- Final stress test (30 Dec 2026, monthly starts since 2008, after dividend tax, names picked with hindsight): past winners do not repeat (top 10 of the past 5 years +11% the next year, top 10 dividend payers +24%, rank link about 0).
  Weak phase (index under its 200-day average, 3-month yield up half a point): six dividend shares made +6% in the next 6 months against T-bills +5% (ahead in 53%), but the 15 highest payers chosen WITHOUT hindsight -5% (ahead in 23%);
  over 24 months the six were ahead in 70%. Buying in 6 monthly parts beat all at once in 65% of weak-phase starts (12 parts 70%), only 34% of all starts. Few separate cases (2008, 2018-19, 2021-23).
  A lower yield limit in `review_points.run` (6% instead of 9%) = 22.1% a year against 20.0%, worst fall -49% against -29%.
- A part for fast growers (`growers.py`, `grower_engine.py`, quarter ends March 2015 to December 2026, before tax on gains). Rule fixed in advance: KSE-100 member, profit +15% a year over 3 years, ROE 20%+, P/E up to 10,
  latest quarter not weaker, 5 names: 14.8% a year, worst fall -47%, against 19.8% / -29% for the dividend rule and 15.7% / -39% for the KSE-100. Twelve other versions: 10.5 to 17.1%, none beat the dividend rule. Mix 75/0/15/10
  (dividend/growers/T-bills/gold) 19.1%, 50/25/15/10 18.2%. The live growth engine reviewed every 6 months instead: 19.7% alone, mix 19.3%, 17 new names a year: no real gain. Five-year periods of the 75/0/15/10 mix:
  worst 3.8% a year, middle 11.8%, best 37.9%, 16%+ in 46% (28 overlapping periods). So 16 to 20% is a good-market result, not a target to promise.
- Why not just add the ten-year winners (`four_winners.py`, 30 Dec 2016 to 24 Dec 2026, after dividend tax): 82 KSE-100 members of that day with full history: 10 made 20%+ a year, median 6.4%, 56 below inflation (11.4%).
  FFC was 75th of 76 on the five years before, then first; the eight stars of 2012-16 made 3.7% a year together. FFC 8.5% to Dec 2021 then 58%, UBL -4% then 54%, BAFL 6.5% then 45%. The six plan shares 21.5%.
  The dividend rule would not have bought FFC, UBL or BAFL at the end of 2016 either.
- Against every index, ETF and fund (`versus_indices.py`, to 24 Dec 2026, a year; plan = the rules with 75% shares, 15% T-bills, 10% gold, after dividend tax and trading cost, before tax on gains):
  10 / 5 / 3 / 1 years: plan 19.6 / 36.6 / 37.0 / -0.1%, KSE-100 13.6 / 30.5 / 39.4 / -2.1, KMI-30 11.9 / 28.1 / 33.2 / 0.9. Worst fall in 10 years: plan -24%, KSE-100 -49%, KMI-30 -55%.
  Published KSE-30 leaves dividends out in practice (it drops behind on heavy ex-dividend days), KMI-30 includes them. PSX Dividend 20: real level 10,000 on 29 Oct 2020 to 77,913 = 39.5% a year, AHEAD of the plan (34.3%), no tax or cost
  in it; our copy from the rulebook gave 33.6% there, so earlier years are an estimate (10 years about 20 to 21.5%, worst fall -41%). Equity funds to 11 Dec 2026: plan ahead of 25 of 31 over 3 years and 31 of 32 over 2 years.
- Data trap: `scs.index_history` returns the KSE-100 for any index name it does not know (only KSE 100, KSE 30 and KMI 30 have their own history).
