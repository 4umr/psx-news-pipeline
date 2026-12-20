"""IPO watch (private, bot chat): tell the owner when a named upcoming IPO moves a stage.

Umer (20 Dec 2026) asked for an alert on LSE SPAC-III: its draft prospectus is approved by PSX (2 Dec 2026) but the
SECP approval and the subscription dates were still open. Each name in config `ipo_watch.names` is searched on
Google News (last 3 days) every `every_minutes`; a headline that names the IPO is sorted into a stage (approval,
subscription, ballot / allotment, listing) and each stage is sent ONCE, with the owner's note for that IPO.
Public information only; state `ipo_watch` (seen keys 90 days).
"""
from __future__ import annotations

import re
import time
from urllib.parse import quote_plus

from .common import log

STAGES = [  # order matters: the first match wins
    ("listing", "Listing / first trading day", re.compile(r"\b(list(s|ed|ing) (on|at)|debut|trading (begins|starts|commences)|"
                                                           r"first day of trading|lists? on psx)\b", re.I)),
    ("ballot", "Ballot / allotment", re.compile(r"\b(ballot|balloting|allot(ted|ment)|oversubscri\w*|subscribed \d|times subscribed)\b", re.I)),
    ("subscription", "Subscription opens", re.compile(r"\b(subscriptions?|subscribe|book[- ]?building|bidding|e-?ipo|"
                                                       r"opens?( for| on| today)?)\b(?! application)", re.I)),
    ("approval", "Approval", re.compile(r"\b(approv\w*|nod|green light|clears?|consent)\b", re.I)),
]


def stage_of(title: str) -> tuple[str, str] | None:
    for key, label, rx in STAGES:
        if rx.search(title or ""):
            return key, label
    return None


def _search(query: str) -> list:
    from .sources import news
    url = (f"https://news.google.com/rss/search?q={quote_plus(query + ' when:3d')}"
           "&hl=en-PK&gl=PK&ceid=PK:en")
    return news._fetch_feed("Google News", url, pk=False, official=False, google=True)


def check(now, state, cfg, search=None) -> str | None:
    c = (cfg or {}).get("ipo_watch") or {}
    names = c.get("names") or []
    if not c.get("enabled", True) or not names:
        return None
    st = state.data.setdefault("ipo_watch", {})
    if time.time() - float(st.get("_t") or 0) < float(c.get("every_minutes", 60)) * 60:
        return None
    st["_t"] = time.time()
    seen = st.setdefault("seen", {})
    for k in [k for k, v in seen.items() if time.time() - float(v) > 90 * 86400]:
        seen.pop(k, None)
    search = search or _search
    out = []
    for w in names:
        nm, rx, q = w.get("name"), re.compile(w.get("match") or re.escape(w.get("name", "")), re.I), w.get("query") or w.get("name")
        try:
            items = search(q) or []
        except Exception as e:  # noqa: BLE001
            log.info("ipo watch %s: search failed %s", nm, str(e)[:80])
            continue
        for it in items:
            if not rx.search(it.title or ""):
                continue
            sg = stage_of(it.title)
            if not sg:
                continue
            key = f"{nm}:{sg[0]}"
            if key in seen:
                continue
            seen[key] = time.time()
            when = it.published.strftime("%d %b") if getattr(it, "published", None) else ""
            line = f"{sg[1]}: {it.title} ({it.source}{', ' + when if when else ''})\n{it.url}"
            if w.get("note"):
                line += f"\nOur read: {w['note']}"
            out.append(f"IPO watch: {nm}\n{line}")
    return "\n\n".join(out) if out else None
