"""The editor in front of the main channel: which important news is worth an infographic post.

Evidence from the first live day (10 Nov 2026): 14 news posts reached the channel and only about 4 were
worth it. The rest were the same event from a second outlet, weak websites (blogs, Indian sites, daily
price pages), speculation ("petrol to drop tonight"), ceremonial statements, and an index level from an
old article. So every candidate now passes these gates, in order:

  1. source      trusted outlet or official release (config editor.trusted_sources)
  2. facts       a KSE-100 level in the headline must be close to the real index
  3. topic cap   at most editor.max_per_topic_day posts on one topic per day
  4. AI editor   materiality 1-5, confirmed or not, same event as an earlier post (analysis.analyse)
  5. no AI       if Gemini is unavailable: only official items or trusted score-10 news, and no second
                 post on a topic within editor.topic_gap_hours

Everything held back goes to the admin chat with the reason, and every decision is logged in
state.data["news_log"] (public state branch) so the rules can be reviewed with real data.
"""
from __future__ import annotations

import re
import time
from collections import Counter

from .common import NewsItem, esc, log

_clock = time.time  # the replay test (review.py) moves the clock to each historical item

# data alerts -> topic, so news about an event already shown as a data card is recognised
ALERT_TOPIC = {"sbp:pr": "monetary_policy", "sbp:res": "reserves_external", "sbp:mtb": "govt_securities",
               "sbp:pib": "govt_securities", "cpi": "inflation", "spi": "inflation", "fuel": "fuel_prices",
               "remit": "reserves_external", "bop": "external_trade", "trade": "external_trade", "autos": "sector_data",
               "kse": "market_shock", "results": "psx_corporate", "mpc": "monetary_policy"}
_INDEX_WORDS = re.compile(r"\b(kse[- ]?100|kse|psx|index|benchmark|bourse|stock exchange)\b", re.I)
_FORECAST = re.compile(r"\b(target|could|may|might|expected|expects?|forecast|projected?|projection|estimate[sd]?|"
                       r"by (june|december|year[- ]end)|year[- ]end|outlook|eyes|aims?)\b", re.I)
_LEVEL = re.compile(r"(?<![\d.])(\d{2,3},\d{3}|\d{5,6})(?![\d.,])")


def _cfg(cfg: dict) -> dict:
    return cfg.get("editor") or {}


def trusted(it: NewsItem, cfg: dict) -> bool:
    if it.official:
        return True
    pat = _cfg(cfg).get("trusted_sources")
    return bool(pat and re.search(pat, it.source or "", re.I))


def index_conflict(it: NewsItem, levels: list[float], tol: float) -> str:
    """'' or a reason: the headline gives a KSE-100 level far from today's real index (old article resurfacing)."""
    text = it.title
    if not levels or not _INDEX_WORDS.search(text) or _FORECAST.search(text):
        return ""
    nums = [float(m.replace(",", "")) for m in _LEVEL.findall(text)]
    nums = [n for n in nums if 20_000 <= n <= 1_000_000]
    if not nums:
        return ""
    if any(min(abs(n / lv - 1) for lv in levels) <= tol for n in nums):
        return ""
    return f"index level {nums[0]:,.0f} in the headline is far from the real KSE-100 ({levels[0]:,.0f})"


def index_levels(state, view: list[dict]) -> list[float]:
    out = []
    if view and view[0].get("CurrentIndex"):
        out += [view[0]["CurrentIndex"], view[0].get("PreIndex") or view[0]["CurrentIndex"]]
    closes = list((state.data.get("kse_closes") or {}).values())
    out += closes[-5:]
    return [x for x in out if x]


# ---------------------------------------------------------------- what the main channel already carried
def recent_posts(state, hours: float = 24) -> list[dict]:
    cut = _clock() - hours * 3600
    return [p for p in state.data.get("posted", []) if p["ts"] >= cut]


def record_post(state, title: str, topic: str, kind: str = "news") -> None:
    posted = state.data.setdefault("posted", [])
    posted.append({"ts": int(_clock()), "t": re.sub(r"<[^>]+>", "", title)[:200], "topic": topic, "kind": kind})
    cut = _clock() - 3 * 86400
    state.data["posted"] = [p for p in posted if p["ts"] >= cut][-200:]


def record_alert(state, key: str, title: str) -> None:
    prefix = re.split(r"[:]", key or "", maxsplit=1)[0]
    two = ":".join((key or "").split(":")[:2])
    topic = ALERT_TOPIC.get(two) or ALERT_TOPIC.get(prefix) or "data"
    record_post(state, title, topic, "data")


def posted_list(state, hours: float = 24, limit: int = 25) -> list[str]:
    """For the AI prompt: 'HH:MM [topic] title' of recent main-channel posts, newest last."""
    from datetime import datetime

    from .common import now_pkt
    tz = now_pkt().tzinfo
    return [f"{datetime.fromtimestamp(p['ts'], tz):%H:%M} [{p['topic']}] {p['t']}" for p in recent_posts(state, hours)[-limit:]]


def topic_count(state, topic: str, hours: float = 24) -> int:
    return sum(1 for p in recent_posts(state, hours) if p["topic"] == topic and p["kind"] == "news")


_SIDES = {"india": r"\bindian?\b|new delhi|modi\b", "afghanistan": r"afghan|taliban|kabul|\bttp\b", "iran": r"\biran|tehran",
          "israel": r"israel|gaza", "us": r"\bu\.?s\.?\b|trump|washington"}
# a real turn in a conflict: always worth another post, whatever was posted before
_MAJOR = re.compile(r"\b(declares? war|full[- ]scale|war breaks out|cease-?fire|truce|nuclear|airspace (closed|closure|shut)|"
                    r"closes? (its )?airspace|state of emergency|trading (halted|suspended)|peace (deal|agreement))\b", re.I)


# an attack that HAS happened, and a threat, plan or warning of one
_ATTACK = re.compile(r"\b(launch(es|ed)?|carr(y|ies|ied) out|resumes?d?|begins?|began|conducts?|conducted|hits?|struck|pounds?|bombs?|bombed|attack(s|ed)|"
                     r"fires?|fired|explosions?|blasts?|kill(s|ed))\b", re.I)
_THREAT = re.compile(r"\b(weigh(s|ing)?|consider(s|ing)?|ready (for|to)|prepar(es?|ed|ing)|threat(s|ens?|ened)?|warn(s|ed|ing)?|may|might|could|would|"
                     r"will|plans?|planning|mulls?|vows?|if|fears?|ahead of|possible|likely|braces?|urges?)\b", re.I)


def began(new: str, old: str) -> bool:
    """`new` reports an attack that happened, `old` only a threat or plan. 2 Jan 2027: the AI called 'US, Israel launch fresh
    strikes on Iran' the same event as 'Iran ready for war as Trump weighs fresh strikes', and the channel missed the attack."""
    return bool(_ATTACK.search(new) and not _THREAT.search(new) and _THREAT.search(old))


def _first_attack(state, it: NewsItem) -> bool:
    """The first report of an attack after a day in which the channel only carried threats on that conflict."""
    if not _ATTACK.search(it.title) or _THREAT.search(it.title):
        return False
    old = [p for p in recent_posts(state) if p["kind"] == "news" and p["topic"] == it.topic and _same_conflict(it.title, p["t"])]
    return bool(old) and all(_THREAT.search(p["t"]) for p in old)


def _sides(t: str) -> set[str]:
    return {k for k, rx in _SIDES.items() if re.search(rx, t, re.I if k != "us" else 0)}


def _same_conflict(a: str, b: str) -> bool:
    """Two conflict headlines are one story unless they name different countries (India after Afghanistan)."""
    x, y = _sides(a), _sides(b)
    return not x or not y or bool(x & y)


def story_count(state, it: NewsItem, running: set[str]) -> int:
    """News posts of the last 24 hours on the same STORY: the same topic, and either a topic that is one running story
    (`editor.story_topics`: a conflict) or the same amount or three of the same words in the title."""
    w, a = _words(it.title), _amounts(it.title)
    return sum(1 for p in recent_posts(state) if p["kind"] == "news" and p["topic"] == it.topic
               and ((it.topic in running and _same_conflict(it.title, p["t"])) or a & _amounts(p["t"]) or len(w & _words(p["t"])) >= 3))


def topic_gap_ok(state, topic: str, hours: float) -> bool:
    return not any(p["topic"] == topic for p in recent_posts(state, hours))


# ---------------------------------------------------------------- gates
_STOP = set("the a an of to in on for and with by from as at is are be was were has have its it this that pakistan "
            "pakistan's says said after over amid new more".split())


def _words(t: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9$.]+", (t or "").lower()) if len(w) > 2 and w not in _STOP}


_AMOUNT = re.compile(r"\$?\d[\d,]*(?:\.\d+)?\s?(?:bn|billion|mn|million|tr|trillion|b|m|%|pc)?\b%?", re.I)


def _amounts(t: str) -> set[str]:
    """Money amounts in one form: '$1.2bn' = 'US$1.2 billion'."""
    return {f"{float(n.replace(',', '')):g}{u[0].lower()}"
            for n, u in re.findall(r"(\d[\d,]*(?:\.\d+)?)\s?(bn|billion|mn|mln|million|m|tr|trillion)\b", t, re.I)}


def corroborate_queries(title: str) -> list[str]:
    """Two Google News searches: (1) the names and amounts in the headline (Saudi, IMF, $3 billion), the parts
    every outlet repeats; (2) the four most specific words. Six AND-ed words (the old query) found nothing even
    when the story existed under a different wording."""
    raw = re.findall(r"[A-Za-z][A-Za-z'.-]*", title)
    caps = [w for w in raw if w[0].isupper()]
    title_case = len(caps) > 0.6 * max(1, len(raw))
    names = [] if title_case else [w for w in raw if w[0].isupper() and re.sub(r"'s$", "", w.lower()) not in _STOP]
    names += [w for w in raw if len(w) >= 2 and w.isupper() and w not in names]  # IMF, SBP, ADB
    amounts = [m.group(0).strip() for m in _AMOUNT.finditer(title) if re.search(r"\d", m.group(0))][:2]
    longest = sorted(_words(title) - {w.lower() for w in names}, key=len, reverse=True)
    q1 = " ".join(dict.fromkeys(names[:3] + amounts + longest[:max(0, 2 - len(names))] + ["Pakistan"]))
    q2 = " ".join(sorted(_words(title), key=len, reverse=True)[:4])
    return [q for q in dict.fromkeys((q1, q2)) if len(q.split()) >= 3]


def corroborate(it: NewsItem, cfg: dict, state, days: int = 2) -> NewsItem | None:
    """An important story seen only on an untrusted site: look for the same story from a trusted outlet (Google
    News, last 2 days). Found -> that trusted article replaces it (the AI then reads the trusted version).
    12 Nov 2026: 'Saudi Arabia rolls over $3 billion deposit to Pakistan' was dropped this way (OrissaPOST only).
    At most `editor.corroborate_per_hour` searches an hour."""
    import time as _t

    import feedparser

    from .common import clean_ws, http
    ed = _cfg(cfg)
    log_ = state.data.setdefault("corroborate", [])
    now = _t.time()
    log_[:] = [x for x in log_ if now - x < 3600]
    if len(log_) >= int(ed.get("corroborate_per_hour", 12)):
        return None
    log_.append(now)
    words = _words(it.title)
    nums = set(re.findall(r"\d+(?:\.\d+)?", it.title))
    if len(words) < 3:
        return None
    from urllib.parse import quote_plus
    entries, seen_links = [], set()
    for q in corroborate_queries(it.title):
        url = f"https://news.google.com/rss/search?q={quote_plus(q + f' when:{days}d')}&hl=en-PK&gl=PK&ceid=PK:en"
        try:
            for e in feedparser.parse(http().get(url, timeout=20).content).entries[:15]:
                if e.get("link") not in seen_links:
                    seen_links.add(e.get("link"))
                    entries.append(e)
        except Exception as e:  # noqa: BLE001
            log.info("corroboration search failed: %s", e)
    for e in entries:
        src = (e.get("source") or {}).get("title", "") if isinstance(e.get("source"), dict) else ""
        title = re.sub(r"\s+-\s+[^-]{2,60}$", "", clean_ws(e.get("title", "")))
        cand = NewsItem(title=title, url=e.get("link", ""), source=src, published=it.published, summary="", pk=it.pk)
        if not trusted(cand, cfg):
            continue
        w2 = _words(title)
        overlap = len(words & w2) / max(1, min(len(words), len(w2)))
        if overlap >= 0.5 and (not nums or nums & set(re.findall(r"\d+(?:\.\d+)?", title))):
            cand.score, cand.topic, cand.label, cand.why = it.score, it.topic, it.label, it.why
            return cand
    return None


_FUEL = re.compile(r"\b(petrol|diesel|hsd|kerosene|fuel)\b", re.I)
_FUEL_MOVE = re.compile(r"\b(price|prices|rate|rates|cheaper|costlier|per lit(re|er)|litre|liter|reduc\w*|cut\w*|hike\w*|"
                        r"increase\w*|fixed|down|up|drop\w*|fall\w*|fell|rise\w*|rose|lower\w*|rais\w*|slash\w*|"
                        r"unchanged|revis\w*|relief)\b|\bRs\.?\s?\d", re.I)
_BOP = re.compile(r"\bcurrent account\b", re.I)
_REMIT = re.compile(r"\bremittances?\b", re.I)
# monthly goods trade (PBS card); sector exports (textile, IT, rice) stay news
_TRADE = re.compile(r"\b(trade deficit|trade gap|merchandise trade|goods trade|exports? and imports?|"
                    r"imports? and exports?)\b", re.I)
_TRADE_KEEP = re.compile(r"\b(textile|apparel|IT|software|rice|services|seafood|surgical|sports|leather)\b")
# not a price change: fuel sales / imports / subsidies / levies, and forecasts, stay news
_FUEL_KEEP = re.compile(r"\b(sales|demand|import\w*|consumption|bill|levy|subsid\w*|smuggl\w*|shortage|stock\w*)\b", re.I)
_INFL = re.compile(r"\b(inflation|cpi)\b", re.I)   # "Inflation projected at 9.75-10.25% despite falling fuel prices" (29 Dec 2026)
_OUTLOOK = re.compile(r"\b(expect\w*|forecast\w*|project\w*|target\w*|likely|estimat\w*|may|could|to reach)\b", re.I)
_FIGURE = re.compile(r"\$\s?\d|\d\s?(m|mn|bn|b|million|billion)\b|\d+(\.\d+)?\s?(%|pc|percent)", re.I)


# Monthly sector figures that move listed stocks; no publisher's site gives them to us (APCMA has no data
# page, NFDC is unreachable, OCAC posts two months late), so the trusted news report is the source.
SECTOR_DATA = (
    ("oil", re.compile(r"\b(OMCs?|oil|petroleum|POL)\b[^.]{0,40}\bsales\b|\bsales\b[^.]{0,30}\b(OMCs?|petroleum)\b", re.I)),
    ("cement", re.compile(r"\bcement\b[^.]{0,40}\b(despatch\w*|dispatch\w*|sales|offtake)|"
                          r"\b(despatch\w*|dispatch\w*)\b[^.]{0,30}\bcement\b", re.I)),
    ("fertilizer", re.compile(r"\b(urea|DAP|fertili[sz]er)\b[^.]{0,40}\b(offtake|sales)\b", re.I)),
    ("power", re.compile(r"\b(power|electricity)\b[^.]{0,30}\bgeneration\b", re.I)),
    ("textile", re.compile(r"\btextile\b[^.]{0,30}\bexports?\b", re.I)),
)
_MONTH_WORD = re.compile(r"\b(January|February|March|April|May|June|July|August|September|October|November|December|"
                         r"Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec|MoM|YoY|monthly|\dMFY\d\d|FY\d\d)\b")


def sector_figure(title: str) -> str:
    """'cement' / 'oil' / ... when the title reports a month's sector figures (a number and a period), else ''."""
    if not (_FIGURE.search(title) and _MONTH_WORD.search(title)):
        return ""
    return next((name for name, rx in SECTOR_DATA if rx.search(title)), "")


def official_covered(it: NewsItem, state, cfg: dict) -> str:
    """News that only repeats a figure one of our official data cards posts (from the source itself). The card
    is the better post; the news copy came 10 minutes before it twice (17-18 Nov 2026: current account $39m,
    'Petrol Down 11th Day in a Row'). Only while that card's reader is healthy, so nothing is lost if it breaks."""
    if it.official:
        return ""
    od = cfg.get("official_data") or {}
    health = (getattr(state, "data", None) or {}).get("official") or {}
    ok = lambda name: od.get(name, True) and (health.get(name) or {}).get("fails", 0) < 8  # noqa: E731
    t = it.title
    if ok("fuel") and _FUEL.search(t) and _FUEL_MOVE.search(t) and not _FUEL_KEEP.search(t) and not _INFL.search(t):
        # petrol and diesel prices change almost daily: the official fuel card (PSO) covers every change once
        return "petrol and diesel price changes are covered by the official fuel card"
    if _OUTLOOK.search(t):
        return ""
    if ok("bop") and _BOP.search(t) and _FIGURE.search(t):
        return "the monthly current account figure is covered by the official SBP card"
    if ok("remit") and _REMIT.search(t) and _FIGURE.search(t):
        return "the monthly remittances figure is covered by the official SBP card"
    if ok("trade") and _TRADE.search(t) and _FIGURE.search(t) and not _TRADE_KEEP.search(t):
        return "the monthly trade figures are covered by the official PBS card"
    return ""


def before_ai(it: NewsItem, state, cfg: dict, view: list[dict]) -> str:
    """Checks that need no AI. '' = continue, else the reason to keep it off the main channel."""
    ed = _cfg(cfg)
    if not trusted(it, cfg):
        important = it.score >= int(ed.get("corroborate_min_score", 9))
        alt = corroborate(it, cfg, state) if important else None
        if not alt:
            if important:   # trusted outlets often report 30-120 minutes later: look again (runner)
                q = state.data.setdefault("corro_queue", [])
                if not any(r["t"] == it.title for r in q) and len(q) < 20:
                    q.append({"t": it.title, "u": it.url, "s": it.source, "sm": (it.summary or "")[:300],
                              "sc": it.score, "topic": it.topic, "l": it.label, "n": 1,
                              "pub": int(it.published.timestamp()) if it.published else None,
                              "first": int(__import__("time").time())})
                return "source not on the trusted list (looking for a trusted report for 6 hours)"
            return "source not on the trusted list"
        log.info("corroborated by %s: %s", alt.source, alt.title[:80])
        from .scoring import title_tokens
        state.add_title(title_tokens(alt.title), it.topic, False)
        it.title, it.url, it.source = alt.title, alt.url, alt.source
    if r := official_covered(it, state, cfg):
        return r
    if r := index_conflict(it, index_levels(state, view), float(ed.get("index_tolerance", 0.10))):
        return r
    cap = int(ed.get("max_per_topic_day", 3))
    major = it.topic in set(ed.get("story_topics") or []) and bool(_MAJOR.search(it.title) or _first_attack(state, it))
    if not it.official and not major and it.score < 10 and topic_count(state, it.topic) >= cap:
        return f"already {cap} posts on this topic today"
    cap = int(ed.get("max_per_story_day", 2))
    if not it.official and not major and it.score < 10 and story_count(state, it, set(ed.get("story_topics") or [])) >= cap:
        return f"already {cap} posts on this story today"
    return ""


def after_ai(it: NewsItem, ai: dict | None, status: str, state, cfg: dict) -> str:
    """Decision once the AI has (or has not) read the article. '' = post it."""
    ed = _cfg(cfg)
    if ai is None:
        if status == "check_failed":
            return "AI could not produce a summary it could verify against the article"
        # Gemini unavailable (no key, budget, rate limit, error): strict backup rule
        if not (it.official or it.score >= 10):
            return "AI unavailable and not a top-score or official item"
        if not topic_gap_ok(state, it.topic, float(ed.get("topic_gap_hours", 3))):
            return "AI unavailable and the main channel already covered this topic recently"
        return ""
    if not ai["relevant"]:
        return "AI: not relevant to Pakistani markets"
    if ai["stale"]:
        return "AI: old event or contradicts official data"
    sec = sector_figure(it.title)
    if ai["kind"] != "news" and not (sec and ai["kind"] == "analysis"):
        # a brokerage compiling the month's sector figures is data, not opinion (2 Dec 2026: 'OMC sales dip 1pc
        # in November ...: AHL' was held back as analysis)
        return f"AI: {ai['kind']}, not news"
    conflict = it.topic in set(ed.get("story_topics") or [])
    if ai.get("same_event") and not (conflict and began(it.title, ai["same_event"])):
        return f"AI: same event as an earlier post ({ai['same_event'][:80]})"
    if sec:
        from datetime import datetime
        key = f"sector:{sec}:{datetime.fromtimestamp(_clock()):%Y-%m}"
        if state.flag(key):
            return f"the {sec} sector's monthly figures were already posted this month"
        if ai.get("materiality", 3) < 3:
            return f"AI: materiality {ai.get('materiality')} of 5 (monthly sector figures need 3)"
        state.set_flag(key)
        return ""
    mat, need = ai.get("materiality", 3), int(ed.get("min_materiality", 4))
    boost = None
    if mat == need - 1 and it.topic in set(ed.get("mat3_topics") or []) and ai.get("confirmed", True):
        # a confirmed, market-moving story from a trusted source one point under the bar (14 Dec 2026: the industrial
        # power-tariff cut, the rupee Eurobond and ADB loans were held at 3 of 5): at most mat3_per_day a day
        from datetime import datetime
        day = f"{datetime.fromtimestamp(_clock()):%Y-%m-%d}"
        cnt = state.data.get("mat3_count") or {}
        if cnt.get(day, 0) < int(ed.get("mat3_per_day", 3)):
            boost, mat = (day, cnt.get(day, 0) + 1), need
    if mat < need:
        return f"AI: materiality {mat} of 5 (needs {need})"
    if not ai.get("confirmed", True) and mat < 5:
        return "AI: not confirmed (claim, proposal or expectation)"
    burst = float(ed.get("burst_hours", 2))
    if mat < 5 and not topic_gap_ok(state, it.topic, burst):
        # 11 Nov: the same petrol cut went out twice in 10 minutes; the AI's same-event check missed it
        return f"the channel covered this topic in the last {burst:g} hours (needs materiality 5)"
    if mat >= 5 and not topic_gap_ok(state, it.topic, float(ed.get("burst_top_minutes", 30)) / 60):
        # 24 Dec 2026 09:32 + 09:42: the same air strikes twice, both materiality 5, the AI's check missed it
        return "the channel posted a top story on this topic minutes ago"
    if boost:  # counted only when the story is really posted
        state.data["mat3_count"] = {boost[0]: boost[1]}  # today only: older days drop out
    return ""


# ---------------------------------------------------------------- decision log
def log_decision(state, it: NewsItem, decision: str, reason: str = "", ai: dict | None = None) -> None:
    lg = state.data.setdefault("news_log", [])
    row = {"ts": int(_clock()), "t": it.title[:160], "s": it.source[:40], "sc": it.score, "topic": it.topic,
           "d": decision, "why": reason[:120]}
    if ai:
        row.update(mat=ai.get("materiality"), conf=ai.get("confirmed"), kind=ai.get("kind"), lvl=ai.get("level"))
    if getattr(it, "published", None):
        row["pub"] = int(it.published.timestamp())  # publication time: lets the daily report measure our delay
    lg.append(row)
    state.data["news_log"] = lg[-400:]
    log.info("editor: %s%s | %s | %s", decision, f" ({reason})" if reason else "", it.source[:25], it.title[:90])


KEPT = "<i>Kept off the main channel: "


def admin_note(reason: str) -> str:
    return f"{KEPT}{esc(reason)}</i>\n"


BUCKETS = (("source not on", "weak source"), ("index level", "wrong index level"), ("already", "topic cap"),
           ("materiality", "minor"), ("not confirmed", "unconfirmed"), ("same event", "duplicate"),
           ("not relevant", "not relevant"), ("old event", "old or wrong"), ("not news", "not news"),
           ("AI unavailable", "AI unavailable"), ("verify", "AI could not verify"), ("policy-rate", "rate rumour"),
           ("covered this topic", "topic just covered"))


def _bucket(reason: str) -> str:
    return next((b for k, b in BUCKETS if k in reason), reason.split("(")[0][:30].strip())


def day_summary(state, day_start: float) -> str:
    rows = [r for r in state.data.get("news_log", []) if r["ts"] >= day_start]
    if not rows:
        return ""
    posted = sum(1 for r in rows if r["d"] == "posted")
    why = Counter(_bucket(r["why"]) for r in rows if r["d"] != "posted")
    top = ", ".join(f"{k} {v}" for k, v in why.most_common(6))
    out = f"Main channel news: {posted} posted, {len(rows) - posted} kept for you" + (f" ({esc(top)})" if top else "")
    # speed: minutes from the outlet's publication time to our post (feeds with a real timestamp only)
    lag = sorted((r["ts"] - r["pub"]) / 60 for r in rows if r["d"] == "posted" and r.get("pub") and r["ts"] >= r["pub"])
    if lag:
        out += f". Posted a median {lag[len(lag) // 2]:.0f} min after publication (slowest {lag[-1]:.0f} min)"
    return out
