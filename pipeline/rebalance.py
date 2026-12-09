"""KSE-100 recomposition preview: which stocks the index rules would bring in or push out at the next review.

Rules (PSX brochure 'Free float based KSE-100 index' + the PSX notices of 13 Mar 2026 and Sep 2026, read 9 Dec 2026):
  * 100 stocks: the largest FREE-FLOAT market cap in each sector (one per sector, open-end funds and ETFs out) and
    the rest by free-float cap in descending order. Defaulter counter / suspended in the last 6 months = not eligible.
  * Reviewed twice a year: review period Sep-Feb -> notice mid-March, effective 1 April; review period Mar-Aug ->
    notice mid-September, effective 1 October. (13 Mar 2026: Arif Habib Corporation and Power Cement in, Unity Foods
    and Pakgen Power out; 1 Oct 2026: Image Pakistan, Thatta Cement, Nishat Chunian Power, Bank Makramah in,
    Hum Network, Mehmood Textile, Pakistan Aluminium Beverage Cans, Rafhan Maize out.)
  * A challenger needs the lead for TWO periods (time rule) unless it is 10% bigger than the sector leader (value
    rule: one period); a stock outside the index that beats the smallest cap-based member for two periods pushes it out.
Free float: PSX publishes it on every company page and in the index table (the two agree). Free-float cap =
free-float shares x price. This module only READS the rules: it does not predict PSX's decision (its review uses the
whole six-month period, the defaulter list and its own judgement), and index changes were NOT back-tested (PSX does not
publish the past lists in one place): information only, never a signal.

VALIDATION (9 Dec 2026) - WHY THIS IS NOT LIVE: run on the Mar-Aug 2026 review period (average close x today's free
float shares) the published rules do NOT reproduce the index PSX actually announced for 1 October 2026: six
liquid stocks (PRL, NRL, HASCOL, EPCL, DLL, SLM) come out 'in' with free-float caps of Rs 10-20bn while nine smaller
members come out 'out' (SSGC, FFL, PIOC, NPL, AHCL, CPHL, HCAR, GADT, SSOM). Liquidity does not explain it (the missing
names trade more than the members). PSX's current rule document (not the 2012 brochure) must hold more criteria. A
preview that names the wrong stocks would be worse than none, so `check()` stays off (config rebalance.enabled).
What IS live: `archive.index_rows` saves PSX's KSE-100 table (free float, weight) and the all-share table (shares,
price) every trading day, so after the 1 April 2027 announcement the real rule can be fitted against our history.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta


SECTORS = {
    "0801": "Automobile assembler", "0802": "Auto parts", "0803": "Cable and electrical", "0804": "Cement",
    "0805": "Chemical", "0806": "Close-end funds", "0807": "Commercial banks", "0808": "Engineering",
    "0809": "Fertilizer", "0810": "Food and personal care", "0811": "Glass and ceramics", "0812": "Insurance",
    "0813": "Investment banks / securities", "0815": "Leasing", "0816": "Leather", "0818": "Miscellaneous",
    "0819": "Modarabas", "0820": "Oil and gas exploration", "0821": "Oil and gas marketing",
    "0822": "Paper and packaging", "0823": "Pharmaceuticals", "0824": "Power", "0825": "Refinery",
    "0826": "Sugar", "0827": "Synthetic and rayon", "0828": "Technology", "0829": "Textile composite",
    "0830": "Textile spinning", "0831": "Textile weaving", "0832": "Tobacco", "0833": "Transport",
    "0834": "Vanaspati", "0835": "Woollen", "0836": "REIT", "0838": "Property", "0839": "Apparel",
}
NOT_ELIGIBLE = {"0837"}  # ETFs
SIZE = 100
FF_TTL_DAYS = 45
PER_RUN = 25  # company pages read per run (PSX answered 429 to bursts in Nov 2026)


def next_review(today: date) -> tuple[str, str, str]:
    """(review period, notice about, effective date) of the next semi-annual review."""
    y = today.year
    if today < date(y, 3, 15):
        return f"Sep {y - 1} to Feb {y}", f"mid-March {y}", f"1 April {y}"
    if today < date(y, 9, 15):
        return f"Mar {y} to Aug {y}", f"mid-September {y}", f"1 October {y}"
    return f"Sep {y} to Feb {y + 1}", f"mid-March {y + 1}", f"1 April {y + 1}"


def _sector_codes(today: date) -> dict[str, str]:
    from .sources import psxfile
    for i in range(1, 8):
        rows = psxfile.closing(today - timedelta(days=i))
        if rows:
            return {r["sym"]: r["sector"] for r in rows}
    return {}


def free_float_cap(sym: str, price: float | None, ff_shares: float | None) -> float | None:
    """Free-float market cap in Rs million."""
    if not price or not ff_shares:
        return None
    return price * ff_shares / 1e6


def rank(members: list[dict], allshr: list[dict], code: dict[str, str], ff: dict[str, float]) -> dict:
    """Apply the selection rules to today's numbers.
    members: KSE100 index table rows (sym, price, ff_m); allshr: ALLSHR rows (sym, price, shares_m, cap_m);
    code: sector code by symbol; ff: free-float SHARES by symbol for stocks outside the index.
    Returns the list the rules give, the changes, and the borders."""
    px = {r["sym"]: r["price"] for r in allshr if r.get("price")}
    cap: dict[str, float] = {}
    for m in members:
        if m.get("ff_m") and m.get("price"):
            cap[m["sym"]] = m["ff_m"] * m["price"]  # Rs million
    unknown = []
    for r in allshr:
        s = r["sym"]
        if s in cap:
            continue
        c = free_float_cap(s, px.get(s), ff.get(s))
        if c is not None:
            cap[s] = c
        elif (r.get("cap_m") or 0) >= 0:
            unknown.append(s)
    member_set = {m["sym"] for m in members}
    eligible = {s: c for s, c in cap.items() if code.get(s) and code[s] not in NOT_ELIGIBLE}
    leaders: dict[str, str] = {}
    for s, c in eligible.items():
        sec = code[s]
        if sec not in leaders or c > eligible[leaders[sec]]:
            leaders[sec] = s
    chosen = set(leaders.values())
    rest = sorted((s for s in eligible if s not in chosen), key=lambda s: -eligible[s])
    chosen |= set(rest[: SIZE - len(chosen)])
    order = sorted(chosen, key=lambda s: -eligible[s])
    cutoff = eligible[rest[SIZE - len(leaders) - 1]] if len(rest) >= SIZE - len(leaders) else None
    nxt = [s for s in rest[SIZE - len(leaders):SIZE - len(leaders) + 6]]
    enter = [s for s in order if s not in member_set]
    leave = [s for s in member_set if s not in chosen]
    # sector leaders: who leads now in the index vs by the rules
    sector_moves = []
    cur_leaders: dict[str, str] = {}
    for s in member_set:
        sec = code.get(s)
        if sec and s in eligible and (sec not in cur_leaders or eligible[s] > eligible[cur_leaders[sec]]):
            cur_leaders[sec] = s
    for sec, new in leaders.items():
        old = cur_leaders.get(sec)
        if old and old != new:
            sector_moves.append((sec, old, new, eligible[new] / eligible[old] - 1))
    low = sorted((s for s in member_set if s in eligible and s not in leaders.values()), key=lambda s: eligible[s])[:6]
    return {"cap": eligible, "leaders": leaders, "order": order, "enter": enter, "leave": leave,
            "sector_moves": sector_moves, "cutoff": cutoff, "next": nxt, "lowest_members": low,
            "unknown": unknown, "members": member_set}


def candidates(members: list[dict], allshr: list[dict], code: dict[str, str]) -> list[str]:
    """Outside stocks whose free float could make them matter: total cap at least the smallest cap-based member's
    free-float cap, or at least their sector leader's. Biggest first."""
    mem = {m["sym"]: m for m in members}
    capm = {s: m["ff_m"] * m["price"] for s, m in mem.items() if m.get("ff_m") and m.get("price")}
    lead: dict[str, float] = {}
    for s, c in capm.items():
        sec = code.get(s)
        if sec:
            lead[sec] = max(lead.get(sec, 0), c)
    cap_based = sorted(c for s, c in capm.items() if capm[s] < lead.get(code.get(s), 0))
    floor = cap_based[0] if cap_based else 0
    out = []
    for r in allshr:
        s = r["sym"]
        if s in mem or not r.get("price") or not code.get(s) or code[s] in NOT_ELIGIBLE:
            continue
        total = (r.get("shares_m") or 0) * r["price"]
        if total >= floor or total >= lead.get(code[s], 1e18):
            out.append((total, s))
    return [s for _, s in sorted(out, reverse=True)]


def _ff_cache(state) -> dict:
    return state.data.setdefault("rebal_ff", {})


def fill_free_float(state, syms: list[str], today: date, per_run: int = PER_RUN) -> int:
    """Read free-float shares for stocks outside the index (cached 45 days). Returns how many are still missing."""
    from .sources import psx
    cache = _ff_cache(state)
    stale = (today - timedelta(days=FF_TTL_DAYS)).isoformat()
    todo = [s for s in syms if s not in cache or cache[s].get("at", "") < stale]
    tried = 0
    for s in todo:
        if tried >= per_run:
            break
        tried += 1
        c = psx.company(s) or {}
        ff = c.get("free_float")
        if ff:
            cache[s] = {"ff": ff, "at": today.isoformat()}
        else:
            cache[s] = {"ff": 0, "at": today.isoformat()}  # no figure: retry after the TTL
    return max(0, len(todo) - tried)


def preview(state, now: datetime) -> dict | None:
    """Fetch, rank and return the preview (None when PSX does not answer)."""
    from .sources import psx
    members = psx.index_table("KSE100")
    allshr = psx.index_table("ALLSHR")
    if len(members) < 90 or len(allshr) < 400:
        return None
    code = _sector_codes(now.date())
    if not code:
        return None
    cand = candidates(members, allshr, code)
    missing = fill_free_float(state, cand, now.date())
    cache = _ff_cache(state)
    ff = {s: float(v["ff"]) for s, v in cache.items() if v.get("ff")}
    res = rank(members, allshr, code, ff)
    res.update({"missing": missing, "candidates": len(cand), "code": code, "members_rows": members, "date": now.date()})
    return res


def _first_seen(state, res: dict, today: date) -> dict[str, str]:
    """Since when does each would-be change hold (weekly checks): keys 'in:SYM' / 'out:SYM'."""
    h = state.data.setdefault("rebal_seen", {})
    now_keys = {f"in:{s}" for s in res["enter"]} | {f"out:{s}" for s in res["leave"]}
    for k in list(h):
        if k not in now_keys:
            del h[k]
    for k in now_keys:
        h.setdefault(k, today.isoformat())
    return h


def text(res: dict, seen: dict[str, str]) -> str:
    period, notice, eff = next_review(res["date"])
    cap, code = res["cap"], res["code"]

    def nm(s):
        return next((m["name"] for m in res["members_rows"] if m["sym"] == s), s)

    def cr(s):  # Rs billion
        return f"Rs {cap[s] / 1000:,.1f}bn"

    out = ["KSE-100 rebalancing preview (private, information only)",
           f"Next review: period {period}; PSX notice about {notice}; changes effective {eff}.",
           "Rules: the biggest free-float company in each sector plus the biggest remaining ones up to 100. "
           "A challenger needs two review periods (one if it is 10% bigger than the sector leader)."]
    if res["enter"] or res["leave"]:
        out.append("")
        out.append("If the review were held on today's numbers:")
        for s in res["enter"]:
            sec = SECTORS.get(code.get(s), "")
            why = "sector leader" if res["leaders"].get(code.get(s)) == s else "size"
            out.append(f"  IN  {s} ({sec}), free-float cap {cr(s)}, by {why}; qualifying since {seen.get('in:' + s, '')}")
        for s in res["leave"]:
            sec = SECTORS.get(code.get(s), "")
            out.append(f"  OUT {s} ({sec}), free-float cap {cr(s)}; below the line since {seen.get('out:' + s, '')}")
    else:
        out += ["", "On today's numbers the index would not change."]
    for sec, old, new, lead in res["sector_moves"]:
        rule = "value rule: one period is enough" if lead >= 0.10 else "time rule: needs two periods"
        out.append(f"  Sector lead: {SECTORS.get(sec, sec)}: {new} is {lead * 100:.0f}% bigger than {old} ({rule})")
    out.append("")
    if res["cutoff"]:
        out.append(f"The 100th place is worth about Rs {res['cutoff'] / 1000:,.1f}bn of free-float cap.")
    low = ", ".join(f"{s} {cap[s] / 1000:,.1f}" for s in res["lowest_members"][:5])
    near = ", ".join(f"{s} {cap[s] / 1000:,.1f}" for s in res["next"][:5])
    out.append(f"Smallest size-based members (Rs bn): {low}.")
    out.append(f"Closest outsiders (Rs bn): {near}.")
    if res["missing"]:
        out.append(f"{res['missing']} candidate companies are still being read (free-float figures), the list may change.")
    out.append("")
    out.append("PSX decides on its six-month review period, the defaulter list and its own checks, so this is where "
               "things stand, not a forecast. Index changes were not back-tested (PSX does not publish the past lists "
               "in one place), so there is no tested trading edge here; index funds must buy and sell on the effective "
               "date, which is why the list is worth knowing. The weekly numbers are saved to build a test.")
    return "\n".join(out)


def check(now: datetime, state, cfg: dict) -> str | None:
    """Friday after 17:35 PKT, once a week: build the preview, save the numbers, return the message."""
    if not (cfg.get("rebalance") or {}).get("enabled", False):  # off: the rules do not reproduce the index
        return None
    if now.weekday() != 4 or (now.hour, now.minute) < (17, 35):
        return None
    flag = f"rebal:{now:%G-W%V}"
    if state.flag(flag):
        return None
    res = preview(state, now)
    if not res:
        return None
    if res["missing"] and not state.flag(f"rebal-retry:{now:%Y-%m-%d}:{res['missing']}"):
        state.set_flag(f"rebal-retry:{now:%Y-%m-%d}:{res['missing']}")
        return None  # more pages to read on the next pass; send when complete
    state.set_flag(flag)
    seen = _first_seen(state, res, now.date())
    hist = state.data.setdefault("rebal_hist", [])
    hist.append({"d": now.date().isoformat(), "in": res["enter"], "out": res["leave"],
                 "cut": round(res["cutoff"] or 0), "n_ff": len(res["cap"])})
    del hist[:-60]
    return text(res, seen)
