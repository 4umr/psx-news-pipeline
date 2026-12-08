"""Deals and earnings mix of one company (Umer, 8 Dec 2026: "what it acquired in the past, what it plans and will
likely acquire or do, and what share of its earnings comes from which business").

Sources, each labelled where it is shown, nothing guessed:
- annual report (reader.py v5, every item checked against the report pages): past deals (acquisitions, mergers,
  new stakes, disposals with year, stake and price as written) and the deals or projects the company itself says
  it intends, has approved or is negotiating;
- PSX filings (the exchange page and Karachi Stocks' list, 3 years): acquisition, merger, scheme of arrangement,
  public announcement of intention (filed by a buyer under the takeover rules), share purchase agreement,
  disposal, joint venture;
- news (Google News, 12 months): deal headlines naming the company; marked "reported, not confirmed by the
  company" unless from a trusted outlet, and never presented as the company's plan;
- earnings mix: each segment's share of revenue and of segment profit from the segment note (group figures where
  the report gives them: that is where diversified groups report their businesses), and the standalone income
  sources (sales, dividends from subsidiaries, other income) as shares of the total.

"Likely" deals are never predicted: only what is stated, filed or reported, with its status."""
from __future__ import annotations

import re
from datetime import date, timedelta

from .common import log

DEAL = re.compile(
    r"acqui|merg(er|e|ing)|amalgamat|scheme of (compromises?|arrangement)|take ?over|"
    r"public announcement of (intention|offer)|intention to acquire|\bPAI\b|share purchase agreement|\bSPA\b|"
    r"divest|disinvest|dispos(al|e) of|sale of (its )?(shares|stake|subsidiar|business|undertaking)|"
    r"joint venture|\bJV\b|(buys?|bought|purchas\w+|sells?|sold) .{0,40}(stake|shares|holding|business|plant|unit)|"
    r"(stake|holding) in|investment in (a |its )?(subsidiar|associate|new company)|demerg|de-merg|"
    r"equity (injection|investment)|bid for|offer for", re.I)
SKIP = re.compile(r"buy.?back|buys? back|bought back|treasury shares|repurchase of (its )?own|"
                  r"dividend|book closure|annual general|financial results?|credit of|transmission of|"
                  r"director|associated (company|person)|insider|sponsor .{0,20}(buys?|bought|sells?|sold) \d", re.I)
_NOT_SEGMENT = re.compile(r"\btotal\b|unallocat|eliminat|inter.?segment|reconcil|adjustment|corporate|head office",
                          re.I)


def _year_ago(n: int = 3) -> str:
    return f"{date.today() - timedelta(days=365 * n):%Y-%m-%d}"


def filings(sym: str, psx_filings: list | None = None) -> list[dict]:
    """Deal filings of the last 3 years, newest first: [{date, title, source}]."""
    rows = []
    for f in psx_filings or []:
        t = f.get("title", "") if isinstance(f, dict) else ""
        d_ = f.get("date", "") if isinstance(f, dict) else ""
        if t:
            rows.append({"date": str(d_)[:10], "title": t, "source": "PSX"})
    try:
        from .sources import khi
        if khi.enabled("lab"):
            for a in khi.announcements(sym, _year_ago(3), f"{date.today():%Y-%m-%d}") or []:
                rows.append({"date": str(a.get("date", ""))[:10], "title": a.get("title", ""), "source": "PSX (Karachi Stocks list)"})
    except Exception as e:  # noqa: BLE001
        log.warning("deal filings %s: %s", sym, e)
    out, seen = [], set()
    for r in sorted(rows, key=lambda r: r["date"], reverse=True):
        t = r["title"]
        if not DEAL.search(t) or SKIP.search(t):
            continue
        k = re.sub(r"\W+", " ", t.lower())[:70]
        if k in seen:
            continue
        seen.add(k)
        out.append(r)
    return out[:8]


def news(sym: str, name: str, cfg: dict | None = None, days: int = 365) -> list[dict]:
    """Deal headlines naming the company (12 months), newest first: [{date, title, source, trusted}]."""
    from . import lab, newsrisk
    core = newsrisk._core(name) or newsrisk._name_words(name)
    if not core:
        return []
    q = f'"{core}" (acquire OR acquisition OR merger OR stake OR takeover OR "joint venture")'
    try:
        rows = lab._news(q, days, 30)
    except Exception as e:  # noqa: BLE001
        log.warning("deal news %s: %s", sym, e)
        return []
    pat = ((cfg or {}).get("editor") or {}).get("trusted_sources")
    words = [w.lower() for w in re.findall(r"[A-Za-z]{3,}", core)]
    out = []
    for r in newsrisk._dedupe(rows):
        t = r["title"]
        low = t.lower()
        if not DEAL.search(t) or SKIP.search(t) or newsrisk._foreign(t):
            continue
        if not (all(w in low for w in words) or re.search(rf"\b{re.escape(sym)}\b", t)):
            continue
        out.append({**r, "trusted": bool(pat and re.search(pat, r.get("source") or "", re.I))})
    return out[:6]


def _share_rows(items: list[dict], name_key: str, val_key: str) -> list[dict]:
    from .reader import rupees
    rows = []
    for it in items:
        nm = it.get(name_key, "")
        if not nm or _NOT_SEGMENT.search(nm):
            continue
        v = rupees(it.get(val_key, "") or "")
        if v is not None:
            rows.append({"name": nm, "value": v})
    return rows


def mix(rp: dict) -> dict:
    """Shares of revenue and segment profit by business (segment note), and of standalone income by source.
    Shares are only shown when at least two lines have figures; a loss-making segment is shown as a loss, and
    profit shares are of the total of all segments (they can exceed 100% for the profitable ones)."""
    out: dict = {}
    seg = rp.get("segment_results") or []
    if seg:
        basis = next((s.get("basis") for s in seg if s.get("basis")), "")
        rev = _share_rows(seg, "segment", "revenue")
        prof = _share_rows(seg, "segment", "profit")
        rows = {}
        for key, lst in (("rev", rev), ("prof", prof)):
            tot = sum(r["value"] for r in lst)
            if len(lst) >= 2 and tot > 0:
                for r in lst:
                    rows.setdefault(r["name"], {"name": r["name"]})
                    rows[r["name"]][key] = r["value"]
                    rows[r["name"]][key + "_pct"] = r["value"] / tot * 100
        if rows:
            out["segments"] = sorted(rows.values(), key=lambda r: -(r.get("rev") or r.get("prof") or 0))
            out["segment_basis"] = basis
            out["year"] = next((s.get("year") for s in seg if s.get("year")), "")
    src = _share_rows(rp.get("profit_sources") or [], "source", "amount")
    pos = [r for r in src if r["value"] > 0]
    tot = sum(r["value"] for r in pos)
    if len(pos) >= 2 and tot > 0:
        out["income"] = [{**r, "pct": r["value"] / tot * 100} for r in sorted(pos, key=lambda r: -r["value"])]
    return out


def collect(sym: str, name: str, rp: dict | None = None, psx_filings: list | None = None,
            cfg: dict | None = None, with_news: bool = True) -> dict:
    rp = rp or {}
    d = {"past": rp.get("deals") or [], "plans": rp.get("deal_plans") or [], "future": rp.get("future") or [],
         "filings": [], "news": [], "mix": mix(rp)}
    try:
        d["filings"] = filings(sym, psx_filings)
    except Exception as e:  # noqa: BLE001
        log.warning("deal filings %s: %s", sym, e)
    if with_news:
        try:
            d["news"] = news(sym, name, cfg)
        except Exception as e:  # noqa: BLE001
            log.warning("deal news %s: %s", sym, e)
    return d


def _bn(x: float) -> str:
    return f"Rs {x / 1e9:,.1f} bn" if abs(x) >= 5e7 else f"Rs {x / 1e6:,.1f} m"


def mix_lines(m: dict) -> list[str]:
    L = []
    seg = m.get("segments") or []
    if seg:
        basis = f" ({m['segment_basis']} figures)" if m.get("segment_basis") else ""
        parts = []
        for r in seg[:6]:
            s = r["name"]
            if r.get("rev_pct") is not None:
                s += f" {r['rev_pct']:.0f}% of revenue"
            if r.get("prof_pct") is not None:
                s += (", " if r.get("rev_pct") is not None else " ") + (
                    f"{r['prof_pct']:.0f}% of segment profit" if r["prof"] >= 0 else f"a loss of {_bn(-r['prof'])}")
            parts.append(s)
        L.append(f"Earnings by business{basis}: " + "; ".join(parts))
    inc = m.get("income") or []
    if inc:
        L.append("Income of the company itself (standalone): " +
                 "; ".join(f"{r['name']} {r['pct']:.0f}% ({_bn(r['value'])})" for r in inc[:6]))
    return L


def lines(d: dict) -> list[str]:
    """Plain sentences for the AI dossier, the Lab card and the note."""
    if not d:
        return []
    L = mix_lines(d.get("mix") or {})
    for x in (d.get("past") or [])[:6]:
        bits = [x.get("year", ""), x.get("kind", ""), x.get("target", "")]
        s = " ".join(b for b in bits if b)
        if x.get("stake"):
            s += f", stake {x['stake']}"
        if x.get("price"):
            s += f", for {x['price']}"
        L.append(f"Past deal (annual report p.{x.get('p', '?')}): {s}")
    for x in (d.get("plans") or [])[:4]:
        L.append(f"Stated plan (annual report p.{x.get('p', '?')}): {x['text']}")
    for x in (d.get("filings") or [])[:5]:
        L.append(f"Deal filing {x['date']}: {x['title'][:140]}")
    for x in (d.get("news") or [])[:4]:
        tag = "" if x.get("trusted") else " (reported, not confirmed by the company)"
        L.append(f"Deal news {x['date']} ({x.get('source') or 'news'}): {x['title'][:140]}{tag}")
    return L
