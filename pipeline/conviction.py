"""Conviction Stack (6 Dec 2026): a call only when several TESTED signals line up on a results reaction day.

Umer: "a call, an opportunity catcher; use our data and advantages properly". The stack is built only from
pieces that were already tested on their own (results momentum, chart confirmation, the size of the reaction,
the run-up before results) and was then tested AS A WHOLE (scratch stack_test.py / stack2.py / stack3.py,
6 Dec 2026): PSX 2010-2026 (data/history_long), results history (data/results.csv.gz), mid and small caps,
liquid Rs 2m+ a day, entry at the NEXT OPEN (skipped when locked at the upper limit all day), held 60 sessions,
after tier costs, minus same-size liquid stocks bought and sold on the same days.

  Grade A (all four):  1. GOOD result: quarterly EPS up 50%+ on a year earlier, or back to profit
                       2. the stock closed 5%+ up on its reaction day
                       3. chart confirms: stage 2 uptrend or relative strength in the top 30% of liquid stocks
                       4. calm before: not up more than 15% over the 10 sessions to the reaction close
     -> +14.6% vs similar stocks over 60 sessions (74 cases), median +7.1%, 64% beat, 11 of 13 years positive,
        2010-17 +23.9% / 2018-22 +5.5% / 2023-26 +19.1%; 1 in 10 lagged by 20%+. About 4-5 a year.
        Every neighbouring threshold (RS 0.6-0.8, reaction 4-6%, run-up 10-20%) gave +10% to +19%; without the five
        best cases +6.3% (median +5.9%). At Rs 10m+ liquidity +12.8% (50 cases).
  Grade B (good result + up 3%, two of the three extra checks): +2.1% (176), no edge. One or none: -1.0%.
  Results + up 3% alone (mid/small): +3.0% (428). Stage 4 on the day: -4.0% (22), never a call.
  NOT confirmed: price at or below 1.2x book did not add anything in 2021-2026 (+4.6% vs +8.0% above): no vote.
  Buying at the reaction CLOSE was not better than the next open once locked stocks are excluded: entry = open.
  Exits: targets halved the edge and stops barely helped (scratch resultslevels2.py): hold 60 sessions.

Market trend (12 Dec 2026, research/system/asym_setups.py + asym_stops.py, 2011-2026, all sizes Rs 2m+): the same
setup (+ stock above its 200-day) with the KSE-100 above its 200-day average: 147 cases, average +21.3% after costs,
median +10.4%, 67% made money, 16% lost 10% or more, +10.1% vs similar stocks (t 3.0, both halves +11 / +10); with
the KSE-100 below its 200-day the results-momentum edge was gone (+1.0% vs similar, 34% lost 10%+). So an A in a
falling market is logged, not sent ('A-market'). Exits on the best setup: fixed stops of 8-12% and trailing stops
cut the average to +12-16% (whipsaw); selling when the KSE-100 closes under its 200-day kept the average (+19.8%)
and cut the worst trade from -38% to -25% and the worst tenth from -16% to -13% -> the market-trend exit alert.

Live: swing.scan calls scan() after the close (swing.yml). Grade A -> card + WhatsApp-ready text (config
conviction.chat: admin = bot chat, channel = main channel); fresh negative company / sector news (newsrisk)
holds a call back (logged, not sent: news risk is not back-tested). Every A and B is logged in the swing state
'conviction' and followed exactly like the test (swing._track: next open, 60 sessions, same-size liquid stocks,
after costs); guard: 40+ closed A calls averaging -1% or worse vs similar stocks -> paused (still logged).
"""
from __future__ import annotations

import time
from datetime import datetime
from statistics import mean, median

import pandas as pd

from .common import esc, log

RULE = {"react": 0.05, "rs": 0.70, "runup": 0.15, "base_react": 0.03, "tiers": ("Mid", "Small"), "min_adtv": 2e6}
H = 60
TESTED = ("Tested on PSX 2010-2026 (74 cases): +14.6% vs similar stocks over 60 sessions after costs, median "
          "+7.1%, 64% beat them, 11 of 13 years positive; 1 in 10 lagged by 20% or more.")
TESTED_SHORT = "tested +14.6% vs similar stocks over 3 months (74 cases, 64% beat)"
MARKET = ("Market trend: with the KSE-100 above its 200-day average this setup averaged +21% in 3 months after costs "
          "(67% made money, 16% lost 10%+; 2011-2026); below it the edge was gone. Exit early only if the KSE-100 "
          "closes under its 200-day average (tested: same average, worst loss -38% -> -25%).")
B_NOTE = "two of the three extra checks only: tested +2.1% vs similar stocks, no real edge"
GOOD = ("big_up", "turnaround")


def grade(cls: str | None, react: float, stage2: bool, rs: float | None, runup: float | None, stage4: bool,
          tier: str | None, liquid: bool) -> tuple[str, list[tuple[str, bool, str]]]:
    """('A' | 'B' | 'C' | '', checks). '' = not a results-momentum case at all (not good, not up 3%, wrong size)."""
    if cls not in GOOD or react is None or react < RULE["base_react"] or tier not in RULE["tiers"] or not liquid:
        return "", []
    rs_ok = rs is not None and rs == rs
    chart = bool(stage2) or (rs_ok and rs >= RULE["rs"])
    calm = runup is not None and runup == runup and runup <= RULE["runup"]
    checks = [
        ("Result", True, "EPS up 50%+ on a year earlier" if cls == "big_up" else "back to profit"),
        ("Reaction", react >= RULE["react"], f"{react * 100:+.{2 if 0.0495 <= react < 0.05 else 1}f}% on the reaction day"
                     + ("" if react >= RULE["react"] else " (needs +5% or more)")),
        ("Chart", chart, "stage 2 uptrend" if stage2 else (f"relative strength top {max(1, round(100 - rs * 100))}%"
                                                           if rs_ok and rs >= RULE["rs"] else
                                                           f"not confirmed (relative strength {'top ' + str(round(100 - rs * 100)) + '%' if rs_ok else 'unknown'}, needs top 30% or stage 2)")),
        ("Calm before", calm, (f"{runup * 100:+.1f}% over the 10 sessions to the close" if runup == runup and runup is not None
                               else "run-up unknown") + ("" if calm else " (more than 15%: already priced in)")),
    ]
    if stage4:
        checks.append(("Downtrend", False, "stage 4 downtrend on the day (tested -4.0%): never a call"))
        return "C", checks
    n = sum(ok for _, ok, _ in checks[1:])
    return ("A" if n == 3 else "B" if n == 2 else "C"), checks


def _reaction_day(d: pd.Timestamp, after_hours: bool, sessions: list[pd.Timestamp]) -> pd.Timestamp | None:
    return next((s for s in sessions if (s > d if after_hours else s >= d)), None)


def result_on(sym: str, sess: pd.Timestamp, sessions: list[pd.Timestamp], company=None) -> dict | None:
    """The results announcement whose reaction session is `sess` (classified, split-adjusted: earnings.company)."""
    from . import earnings
    h = (company or earnings.company)(sym)
    if h is None or h.empty:
        return None
    h = h[(h["date"] >= sess - pd.Timedelta(days=10)) & (h["date"] <= sess)]
    for _, r in h.sort_values("date", ascending=False).iterrows():
        if _reaction_day(pd.Timestamp(r["date"]), bool(r.get("after_hours")), sessions) == sess:
            return r.to_dict()
    return None


def _line(r: dict) -> str:
    from . import earnings
    q, ly = r.get("eps_q"), r.get("eps_q_ly")
    which = "fourth-quarter" if r.get("kind") in ("FY", "CY") else "quarterly"
    if q is not None and q == q and ly is not None and ly == ly:
        return f"{which} EPS {q:.2f} vs {ly:.2f} a year ago{earnings.change_word(q, ly)}"
    return ""


def candidates(f: pd.DataFrame, sess: pd.Timestamp, company=None) -> list[dict]:
    """f = ta.features(signals.features(...)). Every liquid mid / small cap up 3%+ today with a GOOD result whose
    reaction session is today, graded."""
    g = f.groupby("sym", sort=False)["ac"]
    f = f.assign(runup=f["ac"] / g.shift(10) - 1)
    day = f[f["date"] == sess]
    day = day[(day["chg"] >= RULE["base_react"]) & day["tier"].isin(RULE["tiers"]) & (day["adtv20"] >= RULE["min_adtv"])]
    sessions = sorted(pd.Timestamp(x) for x in f["date"].unique())
    out = []
    for _, r in day.iterrows():
        try:
            res = result_on(r["sym"], sess, sessions, company)
        except Exception:  # noqa: BLE001
            log.exception("conviction: results history failed for %s", r["sym"])
            continue
        if not res:
            continue
        rs = r.get("rs_rank")
        gr, checks = grade(res.get("cls"), float(r["chg"]), bool(r.get("stage2")), None if pd.isna(rs) else float(rs),
                           None if pd.isna(r.get("runup")) else float(r["runup"]), bool(r.get("stage4")),
                           r["tier"], True)
        if not gr:
            continue
        out.append({"sym": r["sym"], "grade": gr, "checks": checks, "label": res.get("label", ""),
                    "line": _line(res), "cls": res.get("cls"), "close": float(r["c"]), "chg": float(r["chg"]),
                    "tier": r["tier"], "adtv": float(r["adtv20"]), "rs": None if pd.isna(rs) else float(rs),
                    "stage2": bool(r.get("stage2")), "runup": None if pd.isna(r.get("runup")) else float(r["runup"]),
                    "locked": bool(r.get("lock_up"))})
    return sorted(out, key=lambda c: (c["grade"], -c["chg"]))


def _exit_guess(sess: pd.Timestamp) -> str:
    return f"{(sess + pd.offsets.BDay(H + 3)):%B %Y}"  # 60 sessions + a few holidays


def spec(c: dict, name: str, sess: pd.Timestamp, news: dict | None = None) -> dict:
    from . import newsrisk
    rows = [(lab, txt, "", 1 if ok else -1) for lab, ok, txt in c["checks"]]
    if c.get("line"):
        rows.insert(1, ("Figures", f"{c['label']}: {c['line']}", "", None))
    rows += [("Entry", "Buy at the next open (the tested entry). Locked at the upper limit all day = no fill: "
              "the test skipped those.", "", None),
             ("Hold", f"About 60 sessions (3 months), to around {_exit_guess(sess)}. No profit target: in tests "
              "targets cut this edge by half. Exit early only if the KSE-100 closes under its 200-day average "
              "(a message will come).", "", None),
             ("Size", "Equal amounts, many calls, never one big bet: about 1 in 3 lagged similar stocks and the "
              "average comes from the bigger winners.", "", None)]
    if news and news.get("negative"):
        rows.append(("News risk", newsrisk.line(news["negative"][0], 110), "", -1))
    elif news and news.get("items"):
        rows.append(("Recent news", newsrisk.line(news["items"][0], 110), "", None))
    if c.get("locked"):
        rows.append(("Note", "Closed at the upper limit: shares may be hard to get at the open.", "", None))
    return {"theme": "psx", "kicker": "Conviction Stack · tested call",
            "title": f"{name} ({c['sym']}): all four tested checks passed",
            "stats": [("Close", f"Rs {c['close']:,.2f}", None, f"{c['chg'] * 100:+.1f}% on results"),
                      ("Tested edge", "+14.6%", 1, "vs similar stocks, 3 months"),
                      ("Beat rate", "64%", None, "74 cases, 2010-2026")],
            "rows_title": "Why it qualifies", "rows": rows,
            "why": ("A call only when strong results, a strong reaction, a confirming chart and no big run-up "
                    "line up. Past results on PSX, not a promise: individual cases ranged widely."),
            "extra_title": "How this kind of call has done", "extra": [TESTED, MARKET],
            "source": f"PSX closing prices {sess:%d %b %Y}, scstrade results, own calculation"}


def caption(c: dict, name: str, sess: pd.Timestamp, news: dict | None = None) -> str:
    from . import newsrisk
    lines = [f"<b>Conviction call: {esc(c['sym'])}</b> | {esc(name)}",
             f"{esc(c['label'])} results: {esc(c['line'] or 'strong')}",
             f"Reaction {c['chg'] * 100:+.1f}% to Rs {c['close']:,.2f} ({sess:%d %b})",
             "Chart: " + esc(next(t for lab, _, t in c["checks"] if lab == "Chart")),
             "Plan: buy at the next open, hold about 3 months, equal size, no target; exit early only if the KSE-100 "
             "closes under its 200-day average",
             f"Record: {TESTED_SHORT}"]
    if news and news.get("negative"):
        lines.append(f"News risk: {esc(newsrisk.line(news['negative'][0]))}")
    lines.append("<i>Info only, not investment advice.</i>")
    return "\n".join(lines)


def _entry_locked(df: pd.DataFrame, e: dict) -> bool | None:
    """True = the session after the call opened and stayed at the upper limit (no fill); None = not yet known."""
    g = df[(df["sym"] == e["sym"]) & (df["date"] > pd.Timestamp(e["date"]))].sort_values("date")
    if g.empty:
        return None
    r = g.iloc[0]
    ref = r["c"] / (1 + r["chg"]) if r["chg"] > -1 else r["c"]
    return bool(r["o"] >= ref * (1 + r["limit"] - 0.006) and r["h"] <= r["l"])


def follow(book: list[dict], df: pd.DataFrame) -> list[str]:
    """Move every open call forward (swing._track: next open, same-size liquid stocks, after costs)."""
    from .swing import _track
    out = []
    for e in book:
        if e["status"] == "open" and "entry_date" not in e and _entry_locked(df, e):
            e["status"] = "missed"
            out.append(f"{e['sym']} ({e['grade']}): locked at the upper limit all day after the call, no fill "
                       "(the test skipped these too).")
    closed = _track({"log": book}, df, RULE["min_adtv"])
    for e in closed:
        out.append(f"{e['sym']} ({e['grade']}, {e['date']}) finished: {e['ret'] * 100:+.1f}%, "
                   f"{e['edge'] * 100:+.1f}% vs similar stocks after costs.")
    return out


def record(book: list[dict]) -> str:
    parts = []
    for gr, nm in (("A", "A calls"), ("A-held", "held back for news"), ("A-market", "held back, market under its 200-day"),
                   ("B", "B (no edge expected)")):
        es = [e for e in book if e.get("grade") == gr]
        if not es:
            continue
        done = [e["edge"] for e in es if e["status"] == "closed" and e.get("edge") is not None]
        open_ = [e["edge"] for e in es if e["status"] == "open" and e.get("edge") is not None]
        s = f"{nm}: {len(es)}"
        if done:
            s += (f"; finished {len(done)}: avg {mean(done) * 100:+.1f}%, median {median(done) * 100:+.1f}% vs similar "
                  f"stocks, {sum(x > 0 for x in done) / len(done) * 100:.0f}% beat")
        if open_:
            s += f"; open {len(open_)}: {mean(open_) * 100:+.1f}% so far"
        parts.append(s)
    return ("Conviction Stack live record (from 7 Dec 2026): " + ("; ".join(parts) if parts else "no calls yet")
            + f". Back-test: {TESTED_SHORT}.")


def guard(book: list[dict]) -> str:
    """'' = on. 40+ finished A calls averaging -1% or worse vs similar stocks -> paused (still logged)."""
    done = [e["edge"] for e in book if e.get("grade") == "A" and e["status"] == "closed" and e.get("edge") is not None]
    if len(done) >= 40 and mean(done) <= -0.01:
        return f"paused: live record {mean(done) * 100:+.1f}% vs similar stocks over {len(done)} finished calls"
    return ""


def market(kse: pd.Series | None, sess: pd.Timestamp) -> dict | None:
    """KSE-100 close vs its 200-session average at `sess` (and the session before): {'up', 'close', 'avg', 'was_up'}."""
    if kse is None:
        return None
    k = kse[~kse.index.duplicated(keep="last")].sort_index().dropna()
    k = k[k.index <= sess]
    if len(k) < 201:
        return None
    avg = k.rolling(200).mean()
    return {"up": bool(k.iloc[-1] > avg.iloc[-1]), "close": float(k.iloc[-1]), "avg": float(avg.iloc[-1]),
            "was_up": bool(k.iloc[-2] > avg.iloc[-2]), "date": f"{k.index[-1]:%Y-%m-%d}"}


def market_exit(book: list[dict], mk: dict | None, df: pd.DataFrame, sess: pd.Timestamp) -> list[str]:
    """The day the KSE-100 closes under its 200-day average: one exit note per open A call (stored as 'mx')."""
    if not mk or mk["up"] or not mk["was_up"] or mk["date"] != f"{sess:%Y-%m-%d}":
        return []
    last = df[df["date"] == sess].set_index("sym")["c"] if "c" in df else pd.Series(dtype=float)
    out = []
    for e in book:
        if e.get("status") != "open" or e.get("grade") != "A" or e.get("mx"):
            continue
        px = last.get(e["sym"])
        e["mx"] = {"date": f"{sess:%Y-%m-%d}", "close": round(float(px), 2) if px == px and px is not None else None}
        chg = f" ({(px / e['close'] - 1) * 100:+.1f}% since the call's close)" if px == px and px and e.get("close") else ""
        out.append(f"{e['sym']} (called {pd.Timestamp(e['date']):%d %b}): market-trend exit at the next open{chg}.")
    if out:
        out.insert(0, f"KSE-100 closed at {mk['close']:,.0f}, under its 200-day average {mk['avg']:,.0f}: the tested "
                      "exit for results calls (it cut the worst losses; same average return).")
    return out


def scan(cfg: dict, df: pd.DataFrame, sess: pd.Timestamp, sender, st: dict, force: bool = False,
         company=None, news_fn=None, name_fn=None, kse: pd.Series | None = None) -> list[dict]:
    """After the close (swing.scan). Returns today's graded candidates (tests use the keyword stand-ins)."""
    from . import cards, ta
    cv = cfg.get("conviction") or {}
    if not cv.get("enabled", True):
        return []
    book = st.setdefault("conviction", [])
    day_s = f"{sess:%Y-%m-%d}"
    changes = follow(book, df)
    if st.get("cv_day") == day_s and not force:
        return []
    if kse is None:
        try:
            from . import prices
            kse = prices.index_history((sess - pd.Timedelta(days=420)).to_pydatetime())
        except Exception:  # noqa: BLE001
            log.exception("conviction: KSE-100 history failed")
    mk = market(kse, sess)
    exits = market_exit(book, mk, df, sess)
    f = ta.features(df.copy())
    cands = candidates(f, sess, company)
    paused = guard(book)
    ids = {e["id"] for e in book}
    sent, held, others = [], [], []
    if name_fn is None:
        from .tradecard import _name as name_fn
    for c in cands:
        cid = f"conviction:{c['sym']}:{day_s}"
        if cid in ids:
            continue
        entry = {"id": cid, "sig": "conviction", "kind": "long", "h": H, "sym": c["sym"], "date": day_s,
                 "close": round(c["close"], 2), "chg": round(c["chg"], 4), "tier": c["tier"], "grade": c["grade"],
                 "label": c["label"], "rs": c["rs"], "runup": c["runup"], "status": "open", "ts": int(time.time())}
        if c["grade"] == "A":
            name = name_fn(c["sym"])
            news = None
            try:
                if news_fn:
                    news = news_fn(c["sym"], name, day_s)
                else:
                    from . import newsrisk
                    sector, peers = newsrisk.sector_of(c["sym"])
                    news = newsrisk.check(c["sym"], name, sector, peers, None, today=day_s)
            except Exception:  # noqa: BLE001
                log.exception("conviction: news check failed for %s", c["sym"])
            if news and news.get("risk"):
                entry["grade"] = "A-held"
                held.append((c, name, news))
            elif mk is not None and not mk["up"]:
                entry["grade"] = "A-market"
                held.append((c, name, {"market": mk}))
            elif paused:
                held.append((c, name, {"paused": paused}))
            else:
                sent.append((c, name, news))
        elif c["grade"] == "B":
            others.append(c)
        else:
            others.append(c)
            continue  # C grades are not logged: the test found -1% for them
        book.append(entry)
    to_channel = cv.get("chat") == "channel"
    when = datetime.now()
    for c, name, news in sent:
        png = cards.alert_card(cfg, spec(c, name, sess, news), when)
        if to_channel:
            sender.send_photo(png, caption(c, name, sess, news), name=f"conviction_{c['sym']}")
        else:
            from .commands import log_buttons
            sender.send_admin_photo(png, caption(c, name, sess, news), name=f"conviction_{c['sym']}",
                                    buttons=log_buttons("cv", c["sym"], sess))
    lines = []
    if sent:
        lines.append("<b>Conviction Stack</b> · " + f"{sess:%a %d %b}: " + ", ".join(c["sym"] for c, _, _ in sent)
                     + " passed all four tested checks (cards above).")
    for c, name, news in held:
        if news.get("paused"):
            lines.append(f"{esc(c['sym'])} passed all four checks, but the Conviction Stack is {esc(news['paused'])}.")
        elif news.get("market"):
            m = news["market"]
            lines.append(f"{esc(c['sym'])} passed all four checks, but the KSE-100 ({m['close']:,.0f}) is under its 200-day "
                         f"average ({m['avg']:,.0f}): tested, results calls in a falling market earned about the market and "
                         "a third lost 10%+. Logged, not a call.")
        else:
            from . import newsrisk
            lines.append(f"{esc(c['sym'])} passed all four checks but is HELD BACK for fresh negative news: "
                         f"{esc(newsrisk.line(news['negative'][0]))}. Logged to learn whether the news check helps.")
    if others and (lines or (cv.get("near_misses", True))):
        lines.append("Good results and up 3%+ today, not a call:")
        for c in others:
            miss = "; ".join(t for lab, ok, t in c["checks"][1:] if not ok)
            lines.append(f"  {esc(c['sym'])} ({c['grade']}): {esc(miss)}" + (f" ({B_NOTE})" if c["grade"] == "B" else ""))
    if exits:
        lines += ["", "<b>Conviction calls: market-trend exit</b>"] + [esc(x) for x in exits]
    if changes:
        lines += ["", "<b>Conviction calls: follow-up</b>"] + [esc(x) for x in changes]
    if lines or (sess.dayofweek == 4 and book):
        if not lines:
            lines.append("<b>Conviction Stack</b>: no new call today.")
        sender.send_admin("\n".join(lines + ["", esc(record(book))]))
    st["conviction"] = [e for e in book if e["status"] == "open" or e["date"] >= f"{sess - pd.Timedelta(days=800):%Y-%m-%d}"]
    st["cv_day"] = day_s
    log.info("conviction: %d candidates, %d A sent, %d held, %d other, %d follow-up changes",
             len(cands), len(sent), len(held), len(others), len(changes))
    return cands
