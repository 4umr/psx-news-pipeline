"""Reads a company's latest annual report (PDF filed with PSX) for the Stock of the Day report.

Only the most relevant pages are sent (company profile, chairman's and directors' reports, plants and
capacity, subsidiaries, segments, outlook, and the balance sheet), about 40 pages instead of 300-500.
The reply is checked before use:
- every number (including years) in a sentence must appear in the report pages that were sent, otherwise
  that sentence is dropped;
- advice-like sentences are dropped; wording is plain;
- every item keeps the page it came from.
The result is cached per report, so each annual report is read once.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from . import analysis
from .common import ROOT, log
from .sources import reports

CACHE = ROOT / "state" / "sotd" / "reports"
BUDGET = 110_000   # characters of report text sent (about 30k tokens)

_WORDS = {
    3: ["company profile", "corporate profile", "our business", "principal activit", "nature of business",
        "directors' report", "directors report", "chairman's review", "chairman review", "ceo's message",
        "outlook", "future", "expansion", "project", "strategy", "milestone", "history", "incorporated in",
        "subsidiar", "joint venture", "associate", "segment", "capacity", "plant", "factory", "mill", "refinery",
        "branches", "network", "export", "market share", "brands", "products", "geographic", "operations"],
    1: ["risk", "opportunit", "challenge", "demand", "sales volume", "production", "dispatch", "customers",
        "province", "karachi", "lahore", "punjab", "sindh", "khyber", "balochistan", "islamabad", "mw ", "tons",
        "tonnes", "barrels", "mmcfd", "employees"],
}


def _score(text: str) -> float:
    low = text.lower()
    letters = sum(c.isascii() and c.isalpha() for c in text)
    if len(text) < 300 or letters < 0.45 * len(text):
        return -1  # empty, image or Urdu page
    digits = sum(c.isdigit() for c in text) / max(1, len(text))
    s = sum(w * min(low.count(k), 3) for w, ks in _WORDS.items() for k in ks)
    if digits > 0.18:
        s -= 8  # financial statement tables
    return s


def select(pages: list[str]) -> list[tuple[int, str]]:
    scored = sorted(((i, _score(t)) for i, t in enumerate(pages)), key=lambda x: -x[1])
    keep, size = [], 0
    for i, sc in scored:
        if sc <= 0:
            break
        if size + len(pages[i]) > BUDGET:
            continue
        keep.append(i)
        size += len(pages[i])
    # the balance sheet (first two 'statement of financial position' pages) for debt, cash and equity
    bs = [i for i, t in enumerate(pages) if "statement of financial position" in t.lower()
          and ("borrowing" in t.lower() or "financing" in t.lower() or "deposits" in t.lower())][:2]
    # v3 (Dec 2026, Umer: "where they earn, what they own, its value, a proper background check"): the
    # statement of profit or loss, the notes on investments and other income, the auditor's opinion, and the
    # contingencies / credit rating pages. The standalone statements come first in Pakistani annual reports,
    # so the first matches are the standalone ones.
    low = [t.lower() for t in pages]
    extra = []
    for test, n in ((lambda t: "statement of profit or loss" in t and ("revenue" in t or "sales" in t
                                                                       or "mark-up" in t or "income" in t), 1),
                    (lambda t: ("long term investment" in t or "long-term investment" in t
                                or "investment in subsidiar" in t or "investments in subsidiar" in t
                                or "investment in associate" in t or "investments in associate" in t)
                     and ("%" in t or "holding" in t) and "statement of financial position" not in t, 3),
                    (lambda t: "other income" in t and ("dividend" in t or "interest" in t or "profit on" in t)
                     and "statement of profit or loss" not in t, 1),
                    (lambda t: "independent auditor" in t and "opinion" in t, 1),
                    (lambda t: "contingenc" in t and "commitment" in t, 1),
                    (lambda t: "credit rating" in t or "entity rating" in t or "pacra" in t or "vis credit" in t, 1),
                    # v4 (Umer: "industry grade research, everything before investing"): multi-year summary,
                    # cash flow statement, segment note, pattern of shareholding, board, CEO pay, related parties
                    (lambda t: ("six years" in t or "six year" in t or "6 years" in t or "key financial data" in t
                                or "financial highlights" in t or "horizontal analysis" in t or "key figures" in t)
                     and sum(c.isdigit() for c in t) > 200, 2),
                    (lambda t: ("statement of cash flows" in t or "cash flow statement" in t)
                     and "operating activities" in t, 1),
                    (lambda t: ("operating segment" in t or "segment information" in t or "segment analysis" in t
                                or "segment results" in t) and sum(c.isdigit() for c in t) > 150, 2),
                    # v5 (Umer: "what it acquired, what it plans to acquire or do"): business combinations,
                    # mergers / schemes of arrangement, acquisitions of stakes, events after the year end
                    (lambda t: ("business combination" in t or "scheme of arrangement" in t or "amalgamation" in t
                                or "merger" in t or "acquisition of" in t or "acquired" in t)
                     and ("subsidiar" in t or "shares" in t or "consideration" in t), 3),
                    (lambda t: "events after the reporting" in t or "subsequent event" in t
                     or "non-adjusting event" in t, 1),
                    (lambda t: "pattern of shareholding" in t or "categories of shareholders" in t
                     or "categories of share holders" in t, 2),
                    (lambda t: "independent director" in t and ("female" in t or "total number of directors" in t
                                                                or "composition" in t), 1),
                    (lambda t: "remuneration" in t and "chief executive" in t and "director" in t, 1),
                    (lambda t: "related part" in t and "transactions" in t and sum(c.isdigit() for c in t) > 120, 1)):
        extra += [i for i, t in enumerate(low) if test(t)][:n]
    for i in bs + extra:
        if i not in keep and size + len(pages[i]) <= BUDGET + 90_000:
            keep.append(i)
            size += len(pages[i])
    return [(i, pages[i]) for i in sorted(keep)]


VERSION = 5  # bump when the prompt changes: cached summaries are then read again (3: story, earnings, holdings;
#              4: multi-year statements, segment results, shareholding, governance, industry;
#              5: past deals, stated deal plans, segment basis and year: Umer 8 Dec 2026)

PROMPT = """You are preparing the facts for a plain, neutral company profile for Pakistani retail investors.
Use ONLY the annual report pages below. Do not use outside knowledge. Do not give opinions or advice.
Write short, plain sentences (no marketing words, no adjectives like robust, remarkable or largest).
Keep every item SHORT: segment detail at most 14 words, location "what" at most 10 words, other items at most 25 words.
Every item must give the page number it came from ("p"). If something is not in the pages, leave it out.
Copy numbers exactly as written in the pages (with their units).
Locations: name specific cities, districts or countries with what is there (plant, mine, branches); do not add a
general "Pakistan" entry when specific places are given.
Milestones: the company's history from founding and listing to today, oldest first, one per important year.
Balance sheet: use the UNCONSOLIDATED (standalone) statement of financial position if both are given; each value is a
number with its unit only, for example "Rs 25,315 million" (no sentences).

Company: {name} ({sym}). Report: annual report for {period}.

Return JSON:
{{
 "what_they_do": {{"text": "2 or 3 sentences: what the company does and for whom", "p": 0}},
 "segments": [{{"name": "business line / product group", "detail": "one sentence", "p": 0}}],
 "locations": [{{"place": "city / district / country", "what": "plant, office, branches, field, export market", "p": 0}}],
 "capacity": [{{"text": "installed capacity or size figures, with units", "p": 0}}],
 "group": {{"parent": {{"text": "holding company / sponsor group if stated", "p": 0}},
           "subsidiaries": [{{"name": "", "what": "", "stake": "% if stated", "p": 0}}]}},
 "milestones": [{{"year": "", "event": "", "p": 0}}],
 "this_year": [{{"text": "the main facts about the year reported", "p": 0}}],
 "future": [{{"text": "plans, projects, expansions, targets and their timelines as stated by the company", "p": 0}}],
 "risks": [{{"text": "risks or challenges the company itself names", "p": 0}}],
 "balance_sheet": {{"borrowings": "total borrowings / financing as written, with unit", "cash": "cash and bank as written",
                   "equity": "total equity as written", "basis": "standalone or consolidated", "p": 0}},
 "story": {{"text": "4 to 6 sentences: when and by whom the company was set up, how it grew (acquisitions, new
            businesses, listing), and what it is today", "p": 0}},
 "profit_sources": [{{"source": "where income or profit comes from: each main revenue line, dividend income,
            share of profit of associates, interest / profit on investments, other income", "amount": "figure as
            written with unit, for the year reported", "p": 0}}],
 "holdings": [{{"name": "company invested in (subsidiary, associate, joint venture or other long-term
            investment)", "what": "its business, at most 8 words", "stake": "% held if stated",
            "value": "carrying value in the company's own (standalone) balance sheet, as written with unit",
            "listed": "yes if the notes say it is a listed / quoted company, else no", "p": 0}}],
 "assets": [{{"item": "main asset line of the standalone balance sheet (property, plant and equipment, long-term
            investments, short-term investments, cash, receivables, stock in trade)", "value": "as written with
            unit", "p": 0}}],
 "background": {{"sponsors": {{"text": "who owns or controls the company (sponsor, group, government)", "p": 0}},
                "audit": {{"text": "the auditor's opinion on the standalone statements: unmodified, qualified, adverse
                          or disclaimer, plus any emphasis of matter and its subject", "p": 0}},
                "rating": {{"text": "credit rating, agency and date if stated", "p": 0}},
                "contingencies": [{{"text": "material tax cases, lawsuits, guarantees or claims, with amounts", "p": 0}}]}},
 "financials": {{"unit": "the unit printed with the figures, e.g. Rs in million or Rupees in thousand",
                "basis": "standalone or consolidated", "years": ["oldest year", "...", "latest year"],
                "rows": [{{"item": "one of: Revenue, Gross profit, Operating profit, Finance cost, Profit before tax,
                         Profit after tax, Total assets, Total equity, Total borrowings, Current assets, Current
                         liabilities, Cash from operations, Capital expenditure, Dividends paid",
                         "values": ["the figure for each year in the same order as years, copied exactly, brackets
                                   kept for negatives, empty string if not given"]}}], "p": 0}},
 "segment_results": [{{"segment": "business segment", "revenue": "segment revenue as written with unit",
                      "profit": "segment profit or result as written with unit", "basis": "consolidated if from
                      the group (consolidated) segment note, else standalone", "year": "year of these figures",
                      "p": 0}}],
 "deals": [{{"year": "year of the deal", "kind": "one of: acquisition, merger, new stake, stake increase, disposal,
            joint venture, new company set up", "target": "the company or business bought, merged, sold or set up",
            "stake": "% acquired or sold if stated", "price": "consideration as written with unit, if stated",
            "p": 0}}],
 "deal_plans": [{{"text": "an acquisition, merger, scheme of arrangement, investment in another company, disposal or
                new business that the company says it intends, has approved or is negotiating, with its status and
                expected timing as written", "p": 0}}],
 "shareholding": {{"date": "date of the pattern of shareholding",
                  "rows": [{{"category": "shareholder category as written", "percent": "percentage held", "p": 0}}]}},
 "governance": {{"chairman": {{"text": "name", "p": 0}}, "ceo": {{"text": "name and title", "p": 0}},
                "cfo": {{"text": "name", "p": 0}},
                "board": {{"text": "number of directors and how many are independent, non-executive, executive and
                          female", "p": 0}},
                "ceo_pay": {{"text": "total remuneration of the chief executive for the year, with unit", "p": 0}},
                "related": [{{"text": "main related-party transactions of the year with amounts", "p": 0}}]}},
 "industry": [{{"text": "the industry as the company describes it: size, demand, market share, competitors,
               regulation and pricing", "p": 0}}]
}}
At most: 6 segments, 8 locations, 4 capacity, 8 subsidiaries, 6 milestones, 5 this_year, 6 future, 5 risks,
8 profit_sources, 10 holdings, 6 assets, 4 contingencies, 8 segment_results, 10 shareholding rows, 4 related,
5 industry, 8 deals, 5 deal_plans.
Segment results: prefer the group (consolidated) segment note when the company has subsidiaries in different
businesses (that is where a diversified group shows each business); one row per segment for the latest year only.
Deals: only deals the pages describe as done (past), from the company's history, the directors' report and the
notes (business combinations, investments, events after the reporting date). Deal plans: only what the company
itself states; never infer a plan.
Financials: use the multi-year summary page (six years at a glance, key financial data, horizontal analysis) if it
is in the pages, for every year it shows; otherwise the two years shown in the standalone statements (including
the statement of cash flows). Use the standalone figures; set basis to consolidated only if only consolidated
figures are given. Leave out any item that is not in the pages.
Profit sources, holdings and assets: use the UNCONSOLIDATED (standalone) statements and their notes; copy amounts
exactly with their unit (for example "Rs 12,345,678 thousand" or "Rs 1,234 million").

Pages:
{pages}
"""


def _years_ok(text: str, source: str) -> bool:
    return all(y in source for y in re.findall(r"\b(?:19|20)\d{2}\b", text))


def _ok(text: str, source: str) -> bool:
    return bool(text) and analysis.numbers_ok(text, source) and _years_ok(text, source)


def _clean_item(d: dict, fields: list[str], source: str) -> dict | None:
    out = {}
    for f in fields:
        v = analysis._clean(d.get(f, "")) if isinstance(d.get(f), str) else ""
        if v and not _ok(v, source):
            return None
        out[f] = v
    if not any(out.values()):
        return None
    try:
        out["p"] = int(d.get("p") or 0)
    except (TypeError, ValueError):
        out["p"] = 0
    return out


def _clean_list(items, fields, source, limit) -> list[dict]:
    out = []
    for d in items or []:
        if isinstance(d, dict) and (c := _clean_item(d, fields, source)):
            out.append(c)
        if len(out) >= limit:
            break
    return out


def validate(raw: dict, source: str) -> dict:
    """Keep only what passes the checks; report how much was dropped."""
    out = {}
    w = raw.get("what_they_do") or {}
    out["what_they_do"] = _clean_item(w, ["text"], source) if isinstance(w, dict) else None
    out["segments"] = _clean_list(raw.get("segments"), ["name", "detail"], source, 6)
    out["locations"] = _clean_list(raw.get("locations"), ["place", "what"], source, 8)
    out["capacity"] = _clean_list(raw.get("capacity"), ["text"], source, 4)
    g = raw.get("group") or {}
    out["parent"] = _clean_item(g.get("parent") or {}, ["text"], source) if isinstance(g, dict) else None
    out["subsidiaries"] = _clean_list(g.get("subsidiaries") if isinstance(g, dict) else [], ["name", "what", "stake"], source, 8)
    out["milestones"] = _clean_list(raw.get("milestones"), ["year", "event"], source, 6)
    out["this_year"] = _clean_list(raw.get("this_year"), ["text"], source, 5)
    out["future"] = _clean_list(raw.get("future"), ["text"], source, 6)
    out["risks"] = _clean_list(raw.get("risks"), ["text"], source, 5)
    b = raw.get("balance_sheet") or {}
    bs = _clean_item(b, ["borrowings", "cash", "equity", "basis"], source) if isinstance(b, dict) else None
    if bs:  # a balance sheet value must be a short figure, not a sentence
        for k in ("borrowings", "cash", "equity"):
            v = bs.get(k, "")
            if v and (len(v) > 45 or not re.search(r"\d", v)):
                bs[k] = ""
        if not any(bs.get(k) for k in ("borrowings", "cash", "equity")):
            bs = None
    out["balance_sheet"] = bs
    s = raw.get("story") or {}
    out["story"] = _clean_item(s, ["text"], source) if isinstance(s, dict) else None
    out["profit_sources"] = _figures(_clean_list(raw.get("profit_sources"), ["source", "amount"], source, 8), "amount")
    out["holdings"] = _figures(_clean_list(raw.get("holdings"), ["name", "what", "stake", "value", "listed"], source, 10),
                               "value")
    out["assets"] = _figures(_clean_list(raw.get("assets"), ["item", "value"], source, 6), "value")
    bg = raw.get("background") or {}
    if isinstance(bg, dict):
        out["background"] = {k: _clean_item(bg.get(k) or {}, ["text"], source) if isinstance(bg.get(k), dict) else None
                             for k in ("sponsors", "audit", "rating")}
        out["background"]["contingencies"] = _clean_list(bg.get("contingencies"), ["text"], source, 4)
    else:
        out["background"] = {}
    out["financials"] = _financials(raw.get("financials"), source)
    out["segment_results"] = _figures(_figures(_clean_list(raw.get("segment_results"),
                                                           ["segment", "revenue", "profit", "basis", "year"],
                                                           source, 8), "revenue"), "profit")
    for r in out["segment_results"]:
        b = (r.get("basis") or "").lower()
        r["basis"] = "consolidated" if "consol" in b or "group" in b else "standalone" if b else ""
    out["deals"] = _figures(_clean_list(raw.get("deals"), ["year", "kind", "target", "stake", "price"], source, 8),
                            "price")
    out["deal_plans"] = _clean_list(raw.get("deal_plans"), ["text"], source, 5)
    sh = raw.get("shareholding") or {}
    if isinstance(sh, dict):
        rows = [r for r in _clean_list(sh.get("rows"), ["category", "percent"], source, 10)
                if re.fullmatch(r"\(?\d+(\.\d+)?\s*%?\)?", r.get("percent", "").strip())]
        tot = sum(float(re.sub(r"[^\d.]", "", r["percent"]) or 0) for r in rows)
        date = analysis._clean(sh.get("date", "")) if isinstance(sh.get("date"), str) else ""
        out["shareholding"] = {"date": date if date and _ok(date, source) else "", "rows": rows} \
            if rows and tot <= 100.5 else {}
    else:
        out["shareholding"] = {}
    gv = raw.get("governance") or {}
    if isinstance(gv, dict):
        out["governance"] = {k: _clean_item(gv.get(k) or {}, ["text"], source) if isinstance(gv.get(k), dict) else None
                             for k in ("chairman", "ceo", "cfo", "board", "ceo_pay")}
        for k in ("chairman", "ceo", "cfo", "board"):  # titles or pointers are not facts ("Director / CFO",
            v = (out["governance"].get(k) or {}).get("text", "")   # "details provided in the report")
            if v and is_filler(v):
                out["governance"][k] = None
        out["governance"]["related"] = _clean_list(gv.get("related"), ["text"], source, 4)
    else:
        out["governance"] = {}
    out["industry"] = _clean_list(raw.get("industry"), ["text"], source, 5)
    return out


_FIG = re.compile(r"\(?-?[\d,]+(\.\d+)?\)?")
_FILLER = re.compile(r"\b(provided in|given in|refer to|see (the )?(note|section|page)|details (are )?(in|provided)|"
                     r"not (stated|given|available|disclosed))\b", re.I)
_TITLES = re.compile(r"\b(director|directors|chief|financial|executive|officer|cfo|ceo|chairman|chairperson|managing|"
                     r"company|secretary|and|the|of|mr|ms)\b")


def is_filler(v: str) -> bool:
    """True for a title without a name ("Director / CFO") or a pointer ("details provided in the report")."""
    return bool(_FILLER.search(v or "") or not re.sub(_TITLES, "", (v or "").lower()).strip(" /&,.-()"))


def _financials(f, source: str) -> dict | None:
    """Multi-year statement rows: every value must be a bare figure found in the pages, one per year."""
    if not isinstance(f, dict):
        return None
    years = [str(y).strip() for y in f.get("years") or []]
    if len(years) < 2 or not all(re.search(r"(?:19|20)\d{2}", y) and _years_ok(y, source) for y in years):
        return None
    rows = []
    for r in f.get("rows") or []:
        if not isinstance(r, dict) or not isinstance(r.get("values"), list) or len(r["values"]) != len(years):
            continue
        vals = []
        for v in r["values"]:
            v = str(v or "").strip().replace("Rs.", "").replace("Rs", "").strip()
            if v in ("", "-", "n/a", "N/A", "--"):
                vals.append("")
            elif _FIG.fullmatch(v) and analysis.numbers_ok(v.strip("()"), source):
                vals.append(v)
            else:
                vals = None  # one unchecked figure: the whole row goes
                break
        if vals and sum(1 for v in vals if v) >= 2:
            rows.append({"item": analysis._clean(r.get("item", ""))[:40], "values": vals})
    unit = analysis._clean(f.get("unit", ""))[:40] if isinstance(f.get("unit"), str) else ""
    if not rows or not unit:
        return None
    try:
        p = int(f.get("p") or 0)
    except (TypeError, ValueError):
        p = 0
    return {"unit": unit, "basis": analysis._clean(f.get("basis", ""))[:20] if isinstance(f.get("basis"), str) else "",
            "years": years, "rows": rows, "p": p}


def _figures(items: list[dict], key: str) -> list[dict]:
    """An amount must be a short figure with a digit ('Rs 12,345 million'), never a sentence."""
    for d in items:
        v = d.get(key, "")
        if v and (len(v) > 45 or not re.search(r"\d", v)):
            d[key] = ""
    return items


_UNITS = {"thousand": 1e3, "000": 1e3, "million": 1e6, "mn": 1e6, "m": 1e6, "billion": 1e9, "bn": 1e9, "b": 1e9}


def rupees(v: str) -> float | None:
    """'Rs 12,345,678 thousand' -> 12345678000.0; '(Rupees in '000) 1,234' style -> thousands. None if unclear."""
    if not v:
        return None
    m = re.search(r"\(?\s*(-?[\d,]+(?:\.\d+)?)\s*\)?\s*(thousand|million|billion|mn|bn|'?000|m|b)?\b", v.replace("Rs.", "Rs"),
                  re.I)
    if not m:
        return None
    try:
        x = float(m.group(1).replace(",", ""))
    except ValueError:
        return None
    unit = (m.group(2) or "").lower().strip("'")
    if not unit:
        low = v.lower()
        unit = next((u for u in ("thousand", "million", "billion") if u in low), "")
    if not unit:
        return None  # a bare number without a unit is not trusted
    return x * _UNITS.get(unit, 1)


def read(sym: str, name: str, cfg: dict, force: bool = False) -> dict | None:
    """Facts from the latest annual report, checked. None if no report or reading failed."""
    rep = reports.latest(sym, "annual")
    if not rep:
        log.warning("no annual report listed for %s", sym)
        return None
    CACHE.mkdir(parents=True, exist_ok=True)
    path: Path = CACHE / f"{sym}-{rep['id']}-v{VERSION}.json"
    if path.exists() and not force:
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            pass
    pages = reports.pages(rep["id"])
    if not pages:
        return None
    chosen = select(pages)
    source = "\n".join(t for _, t in chosen)
    text = "\n\n".join(f"[Page {i + 1}]\n{t}" for i, t in chosen)
    if not analysis.available(cfg):
        log.warning("annual report for %s not read: Gemini key not available", sym)
        return None
    raw = analysis._call(cfg, PROMPT.format(name=name, sym=sym, period=rep["period"], pages=text), timeout=240,
                         research=True)
    if not raw:
        return None
    out = validate(raw, source)
    out["report"] = {**rep, "pages": len(pages), "read_pages": [i + 1 for i, _ in chosen],
                     "url": f"{reports.BASE}lib/DownloadPDF.php?id={rep['id']}"}
    def count(d):  # items in a reply: list entries, plus one per filled single field (group holds both kinds)
        n = 0
        for k, v in d.items():
            if isinstance(v, list):
                n += len(v)
            elif isinstance(v, dict) and k in ("group", "background", "governance"):
                n += count(v)
            elif v:
                n += 1
        return n
    kept, sent = count({k: v for k, v in out.items() if k != "report"}), count(raw)
    out["checks"] = {"kept": kept, "returned": sent}
    path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    log.info("annual report %s read: %d of about %d items passed the checks", sym, kept, sent)
    return out
