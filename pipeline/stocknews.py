"""Current news on a stock, its sector and its peers, and what each item means for THIS stock (Umer, 9 Dec 2026:
"add current news of that stock or sectors and its impact on that stock in research too").

Used by the research products: Stock of the Day note (page "News and what it means"), the Research Lab cards
(panel) and the deep research reports.

Gathering (newsrisk.check with broad=True): company news 30 days (ticker, core name or the legal name 'Systems
Ltd'), sector news 14 days (sector words + Pakistan; any kind, not only policy), peers' news 14 days (an item naming
another listed company of the sector).

Reading: one Gemini call (research model) gets the business facts we hold (what the company sells, where it earns,
the latest results line, sector) and the numbered headlines. For each item it returns: relevant to this company?,
effect (positive / negative / mixed / neutral), size (high / medium / low), and one sentence on WHY it matters for
this company. Guardrails as everywhere: every number in the sentence must be in the headlines or the facts
(analysis._checked), advice sentences dropped, items it calls not relevant are left out, and nothing predicts a
price. Without AI (no key, busy, failed check): tone from the headline words (newsrisk.tone), size by scope, and a
plain 'from the headline words only' note. Untrusted outlets are marked unconfirmed.

Not back-tested: this is reading, not a signal. The 7-day trade-card news risk (newsrisk.check / apply) is
unchanged and separate.
"""
from __future__ import annotations

import re

from .common import log

MAX_AI = 18  # headlines sent for reading
SHOW = 10    # items kept for a page

PROMPT = """You are a careful equity analyst on the Pakistan Stock Exchange. For the company below, read each
headline and say what it means for THIS company's business and earnings. Use only the facts given and the
headline itself; do not invent figures, do not predict the share price, do not give advice.

COMPANY: {sym} - {name}
SECTOR: {sector}
WHAT WE KNOW ABOUT ITS BUSINESS:
{facts}

HEADLINES (scope: company = about this company, sector = its industry in Pakistan, peer = another listed company):
{lines}

Return JSON:
{{"items": [{{"i": <headline number>, "relevant": true|false,
   "effect": "positive"|"negative"|"mixed"|"neutral",
   "size": "high"|"medium"|"low",
   "why": "<one sentence, at most 30 words: the channel through which it affects this company (revenue, costs,
           margins, risk, ownership, valuation). Say 'reported' if the headline is a claim, not a decision.>"}}],
 "balance": "<one or two sentences: what the news flow adds up to for this company now>"}}
Rules: 'high' only if it can move earnings, a key risk or ownership materially; a sector item that hardly touches
this company's business is relevant=false; routine items (briefing invitations, complaint counts, events) are low or
not relevant; duplicates of the same event: keep the first, mark the rest relevant=false."""


def gather(sym: str, name: str, sector: str = "", peers: list[str] | None = None, today: str | None = None,
           search=None) -> list[dict]:
    """Company (30 days), sector (14 days) and peer (14 days) headlines, newest first, deduplicated."""
    from . import newsrisk
    if not sector:
        sector, peers = newsrisk.sector_of(sym)
    r = newsrisk.check(sym, name, sector, peers, today=today, days=30, broad=True, search=search)
    items = r.get("items") or []
    comp = [x for x in items if x["scope"] == "company"]
    sec = [x for x in items if x["scope"] == "sector"]
    peer = [x for x in items if x["scope"] == "peer"]
    # company news first (all of it, up to 8), then the sector (non-neutral first), then peers
    sec = [x for x in sec if x.get("tone") != "neutral"] + [x for x in sec if x.get("tone") == "neutral"]
    return comp[:8] + sec[:min(12, max(4, MAX_AI - min(len(comp), 8) - 3))] + peer[:3]


def _trusted(src: str, cfg: dict) -> bool:
    pat = ((cfg or {}).get("editor") or {}).get("trusted_sources")
    return bool(pat and re.search(pat, src or "", re.I))


def _rules(items: list[dict], cfg: dict) -> dict:
    """No AI reading: headline tone only, fewer items (no AI to drop repeats of the same event)."""
    out = []
    items = ([x for x in items if x["scope"] == "company"][:4] + [x for x in items if x["scope"] == "sector"][:5]
             + [x for x in items if x["scope"] == "peer"][:1])
    for it in items:
        eff = it.get("tone") or "neutral"
        size = "medium" if it["scope"] == "company" else "low"
        out.append({**it, "effect": eff, "size": size, "why": "", "trusted": _trusted(it.get("source", ""), cfg)})
    return {"items": out[:SHOW], "balance": "", "by": "rules"}


def read(sym: str, name: str, sector: str, facts: str, items: list[dict], cfg: dict, call=None) -> dict:
    """{'items': [{date, title, source, scope, effect, size, why, trusted}], 'balance': str, 'by': 'ai'|'rules'}."""
    if not items:
        return {"items": [], "balance": "", "by": "none"}
    from . import analysis
    lines = "\n".join(f"{i + 1}. [{it['scope']}] {it['date']} {it['title']} ({it.get('source') or 'news'})"
                      for i, it in enumerate(items[:MAX_AI]))
    prompt = PROMPT.format(sym=sym, name=name, sector=sector or "-", facts=facts.strip()[:2500] or "-", lines=lines)
    try:
        res = (call or (lambda p: analysis._call(cfg, p, timeout=90, research=True)))(prompt)
    except Exception as e:  # noqa: BLE001
        log.warning("news reading for %s failed: %s", sym, e)
        res = None
    if not isinstance(res, dict) or not isinstance(res.get("items"), list):
        return _rules(items, cfg)
    sources = lines + "\n" + facts
    out, seen = [], set()
    for r in res["items"]:
        try:
            i = int(r.get("i")) - 1
        except (TypeError, ValueError):
            continue
        if not 0 <= i < len(items[:MAX_AI]) or i in seen or not r.get("relevant"):
            continue
        seen.add(i)
        eff = r.get("effect") if r.get("effect") in ("positive", "negative", "mixed", "neutral") else "neutral"
        size = r.get("size") if r.get("size") in ("high", "medium", "low") else "low"
        why = analysis._checked(r.get("why"), sources)
        it = items[i]
        out.append({**it, "effect": eff, "size": size, "why": why, "trusted": _trusted(it.get("source", ""), cfg)})
    rank = {"high": 0, "medium": 1, "low": 2}
    # biggest first, company before sector / peer, newest first inside the same size and scope
    out = sorted(out, key=lambda x: (rank[x["size"]], x["scope"] != "company", -int(x["date"].replace("-", "") or 0)))
    balance = analysis._checked(res.get("balance"), sources)
    if not out and not balance:
        return _rules(items, cfg)
    return {"items": out[:SHOW], "balance": balance, "by": "ai"}


def build(sym: str, name: str, cfg: dict, facts: str = "", sector: str = "", peers: list[str] | None = None,
          today: str | None = None, search=None, call=None) -> dict:
    """gather + read, never raises (research pages must not fail on news)."""
    try:
        from . import newsrisk
        if not sector:
            sector, peers = newsrisk.sector_of(sym)
        items = gather(sym, name, sector, peers, today=today, search=search)
        out = read(sym, name, sector, facts, items, cfg, call=call)
        out["counts"] = {k: sum(1 for x in out["items"] if x["effect"] == k) for k in ("positive", "negative", "mixed")}
        out["found"] = len(items)
        return out
    except Exception as e:  # noqa: BLE001
        log.warning("stock news for %s failed: %s", sym, e)
        return {"items": [], "balance": "", "by": "none", "counts": {}, "found": 0}


_EFFECT = {"positive": "Positive", "negative": "Negative", "mixed": "Mixed", "neutral": "Neutral"}
_SCOPE = {"company": "Company", "sector": "Sector", "peer": "Peer"}


def label(it: dict) -> str:
    """'Negative, high' / 'Positive, low'."""
    return f"{_EFFECT.get(it.get('effect'), 'Neutral')}, {it.get('size', 'low')}"


def lines(nw: dict, n: int = 4, room: int = 150) -> list[str]:
    """Short text lines for cards and captions: 'Negative, high (sector, 04 Dec): title. why'."""
    from .newsrisk import _when
    out = []
    for it in (nw or {}).get("items", [])[:n]:
        t = re.sub(r"\s+", " ", it["title"]).strip()
        why = f" {it['why']}" if it.get("why") else ""
        un = "" if it.get("trusted") else " (unconfirmed)"
        s = f"{label(it)} ({it['scope']}, {_when(it['date'])}): {t}{un}.{why}"
        if len(s) > room:
            s = s[: room - 3].rsplit(" ", 1)[0] + "..."
        out.append(s)
    return out


def summary_line(nw: dict) -> str:
    c = (nw or {}).get("counts") or {}
    if not (nw or {}).get("items"):
        return "No relevant company or sector news found in the last 30 days."
    return (f"{len(nw['items'])} relevant items: {c.get('positive', 0)} positive, {c.get('negative', 0)} negative, "
            f"{c.get('mixed', 0)} mixed" + (" (AI reading, figures checked)" if nw.get("by") == "ai"
                                              else " (tone from the headline words only)"))
