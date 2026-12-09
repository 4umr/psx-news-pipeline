"""News around a stock and its sector for the trade cards (Umer, 4 Dec 2026: the MLCF card did not know that the
Federal Constitutional Court had upheld Punjab's 6% cement royalty that day).

Why a separate search: the news pipeline keeps only headlines that match its market topics, so a sector story
like the royalty ruling (Mettis Global, 4 Dec) never reached its list. Here every card asks Google News (7 days):
  company  ("<name>" OR SYM), titles must contain the ticker or the name (Maple Leaf FOODS is not MLCF);
  sector   the sector word(s) + Pakistan + policy / legal words (royalty, levy, tax, duty, court, ban, tariff...).
Sector items that name another listed company of the same sector are that company's news, not the sector's
(Pioneer Cement's duty dispute is not Maple Leaf's), so they are dropped.

Tone from the title, by rules (no AI): 'negative' = an adverse word (royalty, levy, ban, penalty, court upholds,
sanctions, crash...) and no relief word; 'positive' = relief only (cut in a levy, exemption, struck down, record
high...); both or neither = 'mixed' / 'neutral'. A mixed company item counts as negative when the stock also fell
5%+ in the last 5 sessions (the market read it as bad news).

What the card does with it: negative news in the last 7 days -> "News risk" row, risk High, status WAIT ("the
levels were set before the news"); the evening scan sends no card for such a stock. Other news is shown as
information. Nothing here was back-tested: it is a caution, not a signal.
"""
from __future__ import annotations

import re
import time

from .common import log

DAYS = 7

# PSX sector name (scstrade sector_name) -> (Google News words, title pattern)
SECTORS = {
    "CEMENT": ("cement", r"cement"),
    "FERTILIZER": ("fertilizer OR urea", r"fertili[sz]er|urea|\bDAP\b"),
    # plural only: 'a Pakistani bank' is one bank's story (UBL, 3-4 Dec 2026), 'banks' is the sector's
    "COMMERCIAL BANKS": ("banks OR banking", r"\bbanks\b|\bbanking (sector|industry|system)\b"),
    "OIL & GAS MARKETING COMPANIES": ("OMC OR \"oil marketing\" OR petroleum", r"\bOMCs?\b|oil marketing|petroleum|petrol"),
    "OIL & GAS EXPLORATION COMPANIES": ("\"exploration\" OR \"E&P\" OR \"gas field\" OR \"oil field\"",
                                        r"exploration|\bE&P\b|gas field|oil field|gas price|wellhead"),
    "REFINERY": ("refinery OR refineries", r"refiner(y|ies)"),
    "POWER GENERATION & DISTRIBUTION": ("IPPs OR \"power sector\" OR \"electricity tariff\" OR \"capacity payments\"",
                                        r"\bIPPs?\b|power sector|power plants?|electricity|capacity payment|tariff"),
    "AUTOMOBILE ASSEMBLER": ("\"car sales\" OR \"auto sector\" OR \"auto industry\" OR vehicles",
                             r"\bcars?\b|auto(mobile)? (sector|industry|policy)|vehicles?"),
    "AUTOMOBILE PARTS & ACCESSORIES": ("\"auto parts\" OR \"auto sector\"", r"auto parts|auto (sector|industry)"),
    "TEXTILE COMPOSITE": ("textile", r"textile|apparel|cotton|yarn"),
    "TEXTILE SPINNING": ("textile OR yarn OR cotton", r"textile|cotton|yarn|spinning"),
    "TEXTILE WEAVING": ("textile", r"textile|cotton|yarn"),
    "TECHNOLOGY & COMMUNICATION": ("\"IT sector\" OR \"IT exports\" OR telecom", r"\bIT (sector|exports|industry)|telecom"),
    "PHARMACEUTICALS": ("pharma OR \"drug prices\"", r"pharma|drug prices|medicine"),
    "SUGAR & ALLIED INDUSTRIES": ("sugar", r"\bsugar\b"),
    "TOBACCO": ("cigarette OR tobacco", r"cigarette|tobacco"),
    "CHEMICAL": ("chemical OR PTA OR \"soda ash\"", r"chemical|\bPTA\b|soda ash|caustic"),
    "ENGINEERING": ("steel", r"\bsteel\b"),
    "GLASS & CERAMICS": ("glass OR tiles OR ceramics", r"\bglass\b|tiles|ceramic"),
    "PAPER, BOARD & PACKAGING": ("paper OR packaging", r"\bpaper\b|packaging|board"),
    "INSURANCE": ("insurance OR insurers", r"insur"),
    "FOOD & PERSONAL CARE PRODUCTS": ("\"edible oil\" OR FMCG OR \"milk prices\"", r"edible oil|\bFMCG\b|milk|ghee"),
    "VANASPATI & ALLIED INDUSTRIES": ("ghee OR \"edible oil\"", r"ghee|edible oil"),
    "SYNTHETIC & RAYON": ("polyester OR PSF", r"polyester|\bPSF\b"),
}
_POLICY = ("royalty OR levy OR court OR tax OR duty OR ban OR penalty OR tariff OR CCP OR excise OR cess OR "
           "curtailment OR sanctions OR fine")

ADVERSE = re.compile(
    r"royalt|\blev(y|ies|ied)\b|\bcess\b|surcharge|excise|\bdut(y|ies)\b|\btax(es|ed)?\b|penalt|\bfined?\b|"
    r"\bban(s|ned|ning)?\b|sanction|curtail|shut ?down|closure|\bhalt|suspend|probe|inquiry|investigat|"
    r"show.cause|raid|default|downgrade|price cap|upholds?|dismiss|rejects?|crash|plunge|slump|tumble|"
    r"action against|\bfraud|\bseiz", re.I)
RELIEF = re.compile(
    r"\b(strikes? down|struck down|set aside|sets aside|quash\w*|annul\w*|suspend\w*|scrap\w*|abolish\w*|"
    r"withdraw\w*|exempt\w*|waive\w*|lift\w*)( [\w']+){0,3} (royalt\w*|lev(y|ies)|tax\w*|dut(y|ies)|cess|ban|"
    r"tariffs?|surcharges?)|"
    r"\b(bars?|barred|stops?|blocks?|restrains?)( [\w']+){0,3} (retrospective|recovery|collection)|"
    r"\b(cut|cuts|reduc\w*|slash\w*) (in |of |on )?(the )?(\w+ )?(tax|duty|levy|royalty|tariff|price|rate|gas price)|"
    r"(tax|duty|levy|royalty|tariff)\w* (cut|reduc\w*|slash\w*)|withdraw|abolish|scrap|exempt|waive|relief|"
    r"struck down|strikes? down|set aside|quash|annul|lift\w* (the )?ban|incentive|subsid|refund|\bstays?\b|"
    r"record high|five-year high|\bhigh of\b|\bhits? .{0,30}high\b|jump|surge|\brise[sn]?\b|\brose\b|\bgrow|\bbeats?\b",
    re.I)
_JUNK = re.compile(r"stock discussion|seasonal returns|stock price, news, quote|latest .{0,40} updates|"
                   r"company announcements|share price|stock forecast|price target|"
                   r"^[A-Z]{2,7} (competitors|technical analysis|financial results & fundamentals|stock (price|chart))\b|"
                   r"interactive stock chart|company profile & facts", re.I)
_LEAD_OK = {"pakistan", "pakistan's", "pakistan’s", "psx", "kse", "psx-listed", "listed"}


def legal_name_rx(name: str):
    """'Systems Limited' -> a pattern for 'Systems Ltd' / 'Systems Limited' (the legal name), used when the name
    itself is too short or common to search ('Systems' alone finds world news)."""
    base = _name_words(name)
    return re.compile(rf"\b{re.escape(base)},? (ltd|limited)\b", re.I) if base else None


def legal_hit(rx, t: str) -> bool:
    """The legal name, not part of a longer foreign name: 'Pakistan's Systems Ltd' yes, 'Elbit Systems Ltd' no."""
    if not rx:
        return False
    for m in rx.finditer(t):
        prev = t[:m.start()].rstrip().split()[-1:]
        if not prev or not prev[0][:1].isupper() or prev[0].lower().strip(":,-") in _LEAD_OK or _PK_LOCAL.search(t):
            return True
    return False

_MEMO: dict[str, tuple[float, list[dict]]] = {}


def _search(query: str, days: int = DAYS) -> list[dict]:
    """Google News for the last `days` days, memoised 30 minutes (the evening scan asks the same sector often)."""
    key = f"{days}|{query}"
    hit = _MEMO.get(key)
    if hit and time.time() - hit[0] < 1800:
        return hit[1]
    from . import lab
    rows = lab._news(query, days, 25 if days <= DAYS else 40)
    _MEMO[key] = (time.time(), rows)
    return rows


def tone(title: str) -> str:
    r = bool(RELIEF.search(title))
    a = bool(ADVERSE.search(RELIEF.sub(" ", title)))  # 'cuts cement duty': the duty is what is relieved
    return "negative" if a and not r else "positive" if r and not a else "mixed" if a and r else "neutral"


def _name_words(name: str) -> str:
    """'Maple Leaf Cement Factory' -> 'Maple Leaf Cement' (three words; enough to tell it from Maple Leaf Foods)."""
    n = re.sub(r"\(.*?\)|\b(limited|ltd|company|co|plc)\b\.?", " ", name or "", flags=re.I)
    return " ".join(re.findall(r"[A-Za-z&'-]+", n)[:3])


def _key(t: str) -> str:
    return " ".join(sorted(set(re.findall(r"[a-z0-9]{3,}", t.lower()))))[:80]


def _dedupe(rows: list[dict]) -> list[dict]:
    out, seen = [], set()
    for r in sorted(rows, key=lambda r: r["date"], reverse=True):
        k = _key(r["title"])
        words = set(k.split())
        if any(len(words & set(s.split())) >= max(3, 0.7 * min(len(words), len(s.split()))) for s in seen):
            continue
        seen.add(k)
        out.append(r)
    return out


_PK_LOCAL = re.compile(r"pakistan|punjab|sindh|balochistan|khyber|islamabad|karachi|lahore|\bpsx\b|\bkse|\bsbp\b|"
                       r"\bsecp\b|\bfbr\b|\b[ilsp]hc\b|supreme court|\bnepra\b|\bogra\b|\bccp\b|\bfcc\b|\brs\.? ?\d|\bpkr\b|rupee", re.I)
# adverse words that hit a whole sector (a policy or legal change); company events (probe, sanctions, crash)
# of one company do not make its peers risky
POLICY_ADVERSE = re.compile(r"royalt|\blev(y|ies|ied)\b|\bcess\b|surcharge|excise|\bdut(y|ies)\b|\btax(es|ed)?\b|"
                            r"\bban(s|ned)?\b|price cap|curtail|tariff|gas price|upholds?", re.I)


# Pakistani regulators / courts / ministries: a sector headline naming one is about Pakistan without saying so
_PK_BODY = re.compile(r"\b(FCC|NEPRA|OGRA|FBR|SECP|ECC|IHC|SHC|LHC|PHC|PTA|DRAP|CCP|NAB|PPRA|PSO|SNGPL|SSGC|"
                      r"OMCs?|ECNEC|NFC|CPEC|govt|government|cabinet|budget|finance bill|ministry|"
                      r"petroleum division|power division|Supreme Court|Constitutional Court|Senate|National Assembly|"
                      r"Rs\.?\s?\d)", re.I)


def _foreign(t: str) -> bool:
    from .street import _FOREIGN
    return bool(_FOREIGN.search(t)) and not _PK_LOCAL.search(t)


_GENERIC = {"oil", "gas", "pakistan", "national", "united", "bank", "petroleum", "power", "cement", "textile", "mills",
            "industries", "international", "general", "development", "the", "of", "and", "sui", "state", "first"}


def _generic(name: str) -> bool:
    w = name.lower().split()[:2]
    return "&" in name.split()[:3] or (len(w) == 2 and all(x in _GENERIC for x in w))


def _core(name: str) -> str:
    from .watchers import _core_name
    return _core_name(name)


SPECULATIVE = re.compile(r"\b(propos\w*|may|might|could|warns?|likely|mulls?|consider\w*|seeks?|demands?|urges?|calls? for|"
                         r"plans?|expected|to (announce|decide|hear)|reserves? (verdict|judgment)|hearing)\b", re.I)
SECTOR_IGNORE = {"OIL & GAS MARKETING COMPANIES": r"petroleum levy|petrol price|diesel price|\bHSD\b|fuel prices?",
                 "REFINERY": r"petroleum levy|petrol price|diesel price|\bHSD\b"}
# words that tie a company name to Pakistan's market when the sector pattern is plural-only
CONTEXT = {"COMMERCIAL BANKS": r"\bbank"}


def check(sym: str, name: str, sector: str, peers: list[str] | None = None, fell5: float | None = None,
          search=None, today: str | None = None, days: int = DAYS, broad: bool = False) -> dict:
    """{'items': [...], 'negative': [...], 'risk': bool}. items: {date, title, source, scope, tone}.
    peers = names of the sector's other listed companies; fell5 = % change over the last 5 sessions;
    today = 'YYYY-MM-DD' (items from the `days` days up to it). broad = research use (stocknews): company news
    over `days`, sector news of any kind (not only policy / legal) over the last 14 days, and the sector peers'
    news kept as scope 'peer' instead of dropped. The risk flag always uses the 7-day policy rules."""
    _s = (lambda q, d: search(q)) if search else _search
    items: list[dict] = []
    full, core = _name_words(name), _core(name)
    if _generic(full):
        full = core = ""  # 'Oil & Gas ...', 'United Bank', 'Pakistan Petroleum': headlines elsewhere use the same words
    sec = SECTORS.get((sector or "").upper())
    sec_rx = re.compile(sec[1], re.I) if sec else None
    sym_rx = re.compile(rf"\b{re.escape(sym)}L?\b")  # OGDC / OGDCL
    full_rx = re.compile(rf"\b{re.escape(full)}\b", re.I) if len(full.split()) == 3 else None
    core_rx = re.compile(rf"\b{re.escape(core)}\b", re.I) if core else None

    ctx_rx = re.compile(CONTEXT.get((sector or "").upper(), sec[1] if sec else r"$^"), re.I)
    def _cut(n: int) -> str:
        t0 = time.mktime(time.strptime(today, "%Y-%m-%d")) if today else time.time()
        return time.strftime("%Y-%m-%d", time.localtime(t0 - n * 86400))
    cut, cut_sec, cut_risk = _cut(days), _cut(min(days, 14)), _cut(DAYS)

    legal_rx = legal_name_rx(name)

    def mine(t: str) -> bool:
        if legal_hit(legal_rx, t):
            return True  # 'Systems Limited approves ...'
        if full_rx and full_rx.search(t):
            return True  # 'Maple Leaf Cement'
        if (core_rx and core_rx.search(t)) or sym_rx.search(t):
            # 'Maple Leaf' / 'FFC' alone: only with Pakistan or sector words (not Maple Leaf Foods, FFC basketball)
            return bool(_PK_LOCAL.search(t) or ctx_rx.search(t))
        return False

    def fresh(r: dict, c: str = "") -> bool:
        return bool(r.get("date")) and (c or cut) <= r["date"] <= (today or "9999")  # Google's window is not always kept

    try:
        q = f'"{core}" OR {sym}' if core else (f'"{full}" OR {sym}' if full_rx else f"{sym} OR {sym}L")
        qs = [q]
        if broad and _name_words(name):
            base = _name_words(name)
            qs.append(f'"{base} Limited" OR "{base} Ltd"')
        for qq in qs:
            for r in _s(qq, days):
                if fresh(r) and mine(r["title"]) and not _JUNK.search(r["title"]):
                    items.append({**r, "scope": "company"})
    except Exception:  # noqa: BLE001
        log.warning("news risk: company search failed for %s", sym)
    if sec:
        other = [re.compile(rf"\b{re.escape(p)}\b", re.I) for p in (peers or []) if p and len(p) >= 6
                 and p.lower() not in full.lower()]
        queries = [f"({sec[0]}) Pakistan ({_POLICY})"] + ([f"({sec[0]}) Pakistan"] if broad else [])
        for qs in queries:
            try:
                for r in _s(qs, min(days, 14) if broad else DAYS):
                    t = r["title"]
                    if not fresh(r, cut_sec if broad else cut_risk) or not sec_rx.search(t) or _JUNK.search(t) or mine(t):
                        continue  # already a company item
                    if _foreign(t) or not (_PK_LOCAL.search(t) or _PK_BODY.search(t)):
                        continue  # 'India cement duty' / 'Czech-Polish refinery tax' are not Pakistan's
                    if any(o.search(t) for o in other):
                        if broad:
                            items.append({**r, "scope": "peer"})
                        continue  # another company's news, not the sector's
                    items.append({**r, "scope": "sector"})
            except Exception:  # noqa: BLE001
                log.warning("news risk: sector search failed for %s", sector)
    items = _dedupe(items)
    for it in items:
        it["tone"] = tone(it["title"])
    # a sector item counts only when it is a decided policy / legal change: not a proposal, warning or routine
    # statistic (petroleum levy collections, the fortnightly fuel prices)
    ign = SECTOR_IGNORE.get((sector or "").upper())
    recent = [it for it in items if it["date"] >= cut_risk and it["scope"] != "peer"]  # the risk flag: 7 days
    neg = [it for it in recent if it["tone"] == "negative"
           and (it["scope"] == "company" or (POLICY_ADVERSE.search(it["title"]) and not SPECULATIVE.search(it["title"])
                                             and not (ign and re.search(ign, it["title"], re.I))))]
    if fell5 is not None and fell5 <= -5:
        neg += [it for it in recent if it["tone"] == "mixed" and it["scope"] == "company"]
    return {"items": items, "negative": neg, "risk": bool(neg)}


def _when(d: str) -> str:
    try:
        return time.strftime("%d %b", time.strptime(d, "%Y-%m-%d"))
    except ValueError:
        return d


def line(it: dict, room: int = 0) -> str:
    """'title (source, 04 Dec)'; room = longest result (the title is shortened at a word to fit)."""
    tail = f" ({it['source'] or 'news'}, {_when(it['date'])})"
    t = re.sub(r"\s+", " ", it["title"]).strip()
    if room and len(t) + len(tail) > room:
        t = t[: max(20, room - len(tail) - 3)].rsplit(" ", 1)[0].rstrip(",;:") + "..."
    return t + tail


def apply(p: dict, nr: dict) -> dict:
    """Negative news -> risk High (2-3% allocation) and WAIT: the chart levels were set before the news."""
    if not nr or not nr.get("risk"):
        return p
    first = nr["negative"][0]
    reason = f"fresh negative {'sector' if first['scope'] == 'sector' else 'company'} news ({_when(first['date'])})"
    p.update(level="High", alloc=(2, 3), status="WAIT", news_risk=True,
             why="; ".join(x for x in (reason, p.get("why", "")) if x))
    return p


def sector_of(sym: str) -> tuple[str, list[str]]:
    """(scstrade sector name, the other companies' three-word names in that sector)."""
    from .sources import scs
    try:
        act = scs.daily_activity()
    except Exception:  # noqa: BLE001
        return "", []
    sec = next((r.get("sector_name", "") for r in act if r.get("company_code") == sym), "")
    peers = [_name_words(r.get("company_name", "")) for r in act
             if sec and r.get("sector_name") == sec and r.get("company_code") != sym]
    peers += [" ".join(p.split()[:2]) for p in peers if len(p.split()) == 3 and len(" ".join(p.split()[:2])) >= 9]
    return sec, sorted(set(p for p in peers if p))
