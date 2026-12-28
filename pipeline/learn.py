"""Weekly "Learn" card (Pipeline 2.0): one short lesson from our own tested PSX research.

Every number below comes from the back-tests recorded in CLAUDE.md (PSX prices 2010-2026, results history,
returns measured against similar stocks bought the same day, after costs where stated). Nothing is new or
estimated here: a lesson is only added after its test is done. Lessons rotate (state `learn_i`), one a week.
Information only: past results, not a recommendation.
"""
from __future__ import annotations

from .common import esc, now_pkt
from .state import State
from .style import footer, header

SRC = "PAKISTAN INVESTORS research: PSX prices and company results, 2010-2026"

# (title, kicker line, stats [(label, value, number for colour)], rows [(label, text, value, number)], lesson)
LESSONS = [
    ("A volume spike on its own is not a buy signal",
     [("Stocks with a volume burst", "-1.3%", -1.3), ("Years it beat similar stocks", "0 of 19", None)],
     [("Burst", "3x normal value traded and up 3% on the day: 60 sessions later vs similar stocks", "-1.3%", -1.3),
      ("Weak results", "Same burst within 90 days of weak results", "-3.9%", -3.9),
      ("Backed", "Burst + good results + price at or below 1.2x book value (small sample, 20 sessions)", "+4.7%", 4.7)],
     "Heavy volume often comes with news. Check the filing and the latest results before reading anything into it."),
    ("Good results plus a strong price reaction",
     [("Beat similar stocks by", "+4%", 4.0), ("Years it beat, 2013-2026", "10 of 14", None)],
     [("The rule", "Profit per share up 50%+ (or back to profit) and the stock up 3%+ on results day", "", None),
      ("2011 to 2026", "Average vs similar mid and small caps, 60 sessions, after costs (about +5-6% in 2018-26)", "+4%", 4.0),
      ("2011 to 2017", "The earlier years, which the rule was not designed on", "no edge", None),
      ("But", "Fewer than half of the cases beat similar stocks; the median case is slightly negative", "45%", None)],
     "The average is lifted by a few big winners and was weak before 2018. It works as a group of stocks, not as a sure thing on one."),
    ("Chart patterns alone did not beat the market",
     [("Double bottom", "about 0%", None), ("Head and shoulders top", "-3.8%", -3.8)],
     [("2x bottom", "60 sessions after the pattern, vs similar stocks", "~0%", None),
      ("Triangle up", "Ascending triangle, test", "-1.4%", -1.4),
      ("Cup", "Cup and handle, same test", "-0.5%", -0.5),
      ("H&S top", "Head and shoulders top, a real warning: worked in only 2 of 12 years", "-3.8%", -3.8)],
     "On PSX, popular bullish patterns gave no edge after costs. Some bearish ones were useful warnings."),
    ("Strong quarters tend to repeat",
     [("Strong after strong", "41%", None), ("Strong for any company", "23%", None)],
     [("After strong", "Chance the next one is strong too", "41%", None),
      ("Any company", "Normal chance of a strong quarter", "23%", None),
      ("After weak", "Chance the next one is weak too", "36%", None)],
     "Earnings momentum is real: the last result tells you something about the next one, but far from all."),
    # research/market_compass (28 Dec 2026): KSE-100 daily since May 2002, T-bill yields since 2006
    ("Old support levels did not hold better than chance",
     [("At an old support", "49%", None), ("After any similar dip", "51%", None)],
     [("Old support", "KSE-100 back at an old low or high: rose 4% before it fell 4% (71 cases)", "49%", None),
      ("Any dip", "The same after dips of 2%+ with no such level near (248 cases)", "51%", None),
      ("Old resistance", "Rising into an old high or low: rose another 4% first (105 cases)", "62%", None),
      ("Any rise", "The same after rises of 2%+ with no such level near (427 cases)", "63%", None)],
     "Levels help to describe where the index is. On their own they did not tell where it goes next."),
    ("How long you hold decides how often you lose",
     [("Lost money, 1 year", "24%", None), ("Lost money, 7 years", "0%", None)],
     [("1 year", "KSE-100 bought at a month start: ended lower (284 starts)", "24%", None),
      ("3 years", "Ended lower (260 starts)", "20%", None),
      ("5 years", "Ended lower (236 starts); the worst lost 2.9% a year", "6%", None),
      ("7 years", "Ended lower (212 starts); the worst made 1.6% a year", "0%", None),
      ("10 years", "Beat T-bills (132 starts since 2006)", "83%", None)],
     "Money needed within three years carried a real risk of loss. The starts overlap, so these are a few market cycles, not hundreds."),
    ("Falling T-bill yields came before the best periods",
     [("KSE-100 after falling yields", "+21%", 21.0), ("After rising yields in a down-trend", "-4%", -4.0)],
     [("Yields down", "3-month T-bill yield half a point lower than six months earlier: KSE-100 over the next six months, middle", "+21%", 21.0),
      ("Separate cases", "Ended higher, 19 cases since 2006", "19 of 19", None),
      ("Yields up", "Half a point higher, with the KSE-100 under its 200-day average", "-4%", -4.0),
      ("Separate cases", "Beat T-bills over the next six months", "3 of 11", None)],
     "Watch T-bill yields as closely as the index. There were few separate cases, so these are odds, not a rule."),
    ("The best days often come when things look worst",
     [("Always invested", "14.5% a yr", None), ("Without the best 20 days", "8.8% a yr", None)],
     [("All days", "KSE-100 since 2006, a year", "14.5%", None),
      ("Miss 10", "Without its 10 best days", "11.1%", None),
      ("Miss 20", "Without its 20 best days", "8.8%", None),
      ("Miss 40", "Without its 40 best days", "4.8%", None),
      ("Timing", "Of the best 20 days, those that came under the 200-day average", "60%", None)],
     "Jumping in and out risks missing a handful of days that made much of the return. Nobody misses only the best days, so read it as a warning, not a forecast."),
    ("Waiting for a dip did not pay",
     [("Every month", "Rs 1.99 crore", None), ("Waiting for 10% dips", "Rs 1.98 crore", None)],
     [("Every month", "Rs 10,000 a month in the KSE-100 since 2006", "Rs 1.99 crore", None),
      ("Waiting", "The same money kept in T-bills until the index was 10% under its high", "Rs 1.98 crore", None),
      ("Paid in", "Total put in over 21 years", "Rs 25.2 lakh", None)],
     "Both ways ended in the same place. The habit of investing every month mattered, the clever entry did not. Before tax and costs."),
    ("After a big fall, look at the 200-day average",
     [("Still above it", "+22%", 22.0), ("Under it", "+11%", 11.0)],
     [("Above", "KSE-100 10-20% under its one-year high but above its 200-day average: next 12 months, middle (12 cases)", "+22.0%", 22.0),
      ("Under", "The same fall, but under the average (12 cases)", "+10.6%", 10.6),
      ("3 months", "Under the average: middle result after three months (31 cases)", "+0.3%", 0.3),
      ("Bigger falls", "20-30% under the high: next 12 months, middle (8 cases)", "+26.1%", 26.1)],
     "A fall of 10-20% was not a bargain by itself. Under the average, the recovery usually took longer."),
    ("Gold as a cushion for PSX investors",
     [("Gold in PKR, a year", "16.8%", None), ("Worst fall, gold", "-34%", -34)],
     [("KSE-100", "With dividends, 2008-2026, a year; worst fall -64%", "14.3%", None),
      ("Gold (PKR)", "2008-2026, a year; worst fall -34%", "16.8%", None),
      ("T-bills", "2008-2026, a year", "11.2%", None),
      ("Bad months", "Gold in the KSE-100's worst 15% of months, on average", "+3.2%", 3.2)],
     "Gold and PSX often move apart, so a small gold share has softened the worst stock market falls."),
    ("Which stock-picking styles worked on PSX",
     [("Earnings growth", "+8.8% a yr", 8.8), ("Cheap P/E", "+1.2% a yr", 1.2)],
     [("Growth", "Earnings growth, best fifth vs all liquid stocks; 14 of 16 years positive", "+8.8%", 8.8),
      ("Momentum", "Best 12-month risers (skipping the last month)", "+4.7%", 4.7),
      ("Cheap P/E", "Not reliable across years", "+1.2%", 1.2),
      ("Low swings", "Low volatility: similar return, much smaller falls (-34% to -39% vs -57%)", "~0%", None)],
     "Growing profits mattered most. A low P/E on its own was not enough on PSX in 2010-2026."),
    ("A stop-loss can cost more than it saves",
     [("Without a stop", "18.1% a yr", None), ("With a -15% stop", "14.8% a yr", None)],
     [("Test", "10-stock results-based portfolio, 2018-2026", "", None),
      ("No stop", "Return a year", "18.1%", None),
      ("Stop -15%", "Return a year: many stocks recovered after being sold", "14.8%", None)],
     "Sizing each position and spreading across stocks protected better than a fixed stop in this test."),
    ("Prices do not fall by the full dividend",
     [("Collect the dividend", "+0.4%", 0.4), ("Years positive", "7 of 9", None)],
     [("Ex-date", "Bought before the ex-date: return including the dividend vs similar stocks", "+0.4%", 0.4),
      ("After costs", "Below a typical 0.75% trading cost", "", None)],
     "A small, steady effect, but not enough to trade on after brokerage, taxes and spreads."),
    ("Falling stocks keep falling more often than not",
     [("Entering a downtrend", "-1.1%", -1.1), ("False bounce (spring)", "-1.5%", -1.5)],
     [("Downtrend", "Stage 4: price under a falling 30-week average, 60 sessions later", "-1.1%", -1.1),
      ("Large caps", "Large caps in a downtrend", "-1.6%", -1.6),
      ("Spring", "A dip below support that snaps back, 20 sessions later; 0 of 15 years positive", "-1.5%", -1.5)],
     "Buying a stock because it has fallen a lot has, on average, been early rather than cheap."),
    # eventstats.py study (5 Dec 2026): KSE-100 and PSX prices 2008-2026, SBP policy rate history
    ("Rate cuts and PSX: the first cut is different",
     [("KSE-100 after later cuts", "+4.5%", 4.5), ("Rose", "83% of the time", None)],
     [("Later cuts", "Cuts that continue a run: KSE-100 over the next 20 sessions (23 cuts)", "+4.5%", 4.5),
      ("First cut", "First cut after hikes, often in a crisis (2009, 2011, 2020): next 20 sessions, 5 cases", "-3.4%", -3.4),
      ("60 sessions", "After later cuts, vs +4.2% for any 60 sessions", "+9.2%", 9.2),
      ("Autos", "Beat other liquid stocks over 60 sessions after cuts (19 cuts)", "+11.4%", 11.4),
      ("Cement", "Beat other liquid stocks over 60 sessions after cuts (25 cuts)", "+5.2%", 5.2),
      ("Hikes", "Hikes that continue a run: KSE-100 over the next 60 sessions", "-2.4%", -2.4)],
     "Rate cuts helped most once a cutting cycle was under way; the first cut often came when the economy was in "
     "trouble. Cuts within one cycle overlap, so these are a handful of cycles, not dozens of independent cases."),
    ("Oil and rupee shocks: less than the headlines suggest",
     [("Any 60 sessions", "+4.2%", 4.2), ("After a 15% oil jump", "+5.3%", 5.3)],
     [("Oil up 15%+", "Brent up 15%+ in a month: KSE-100 over the next 60 sessions (29 cases)", "+5.3%", 5.3),
      ("Oil down 15%+", "Brent down 15%+ in a month, often during global sell-offs (24 cases)", "+1.5%", 1.5),
      ("Rupee down 4%+", "Rupee 4%+ weaker in a month (21 cases)", "+2.8%", 2.8),
      ("Sectors", "No sector story (exporters, OMCs, E&P) held reliably in both halves of the history", "", None)],
     "Big oil and rupee moves make the news, but on their own they said little about where PSX went next. The "
     "SBP's rate path mattered more."),
]


def build(cfg: dict, state: State, mk: dict, view=None):
    """(text for WhatsApp, [card], caption). Rotates through LESSONS."""
    from . import cards
    now = now_pkt()
    i = int(state.data.get("learn_i", 0)) % len(LESSONS)
    title, stats, rows, lesson = LESSONS[i]
    spec = {"theme": "economy", "kicker": "Learn · tested on PSX data", "title": title,
            "stats": [(a, b, c) for a, b, c in stats], "rows_title": "What we found", "rows": rows,
            "why": lesson + " Past results, not a promise of future returns.", "source": SRC}
    png = cards.alert_card(cfg, spec, now, None)
    lines = [header("📘", f"Learn: {title}", "Tested on PSX data")]
    for label, text, value, _ in rows:
        lines.append(f"• <b>{esc(label)}</b>: {esc(text)}" + (f" ({esc(value)})" if value else ""))
    lines += ["", f"<b>The lesson</b>: {esc(lesson)}"]
    text = "\n".join(lines) + footer(cfg)
    state.data["learn_i"] = i + 1
    return text, [png], text
