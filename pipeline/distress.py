"""Distressed asset-heavy companies (Umer, 8 Dec 2026: "businesses with distressed asset heavy balance sheets, like
Agha Steel; find them and list a few every day; make sure the calculations are accurate").

Definitions (the same as the test, docs/distressed-assets.md, research/distress/study.py):
- asset-heavy: fixed assets >= 50% of total assets (latest annual statements);
- distress score, one point each: a loss for the year; operating profit (EBIT) below finance cost; interest-bearing
  borrowings >= equity (or equity <= 0); current assets below current liabilities. Distressed = asset-heavy + 2+.
- book value with and without the revaluation surplus (land and plant written up to a valuer's figure: it adds to
  book value but earns nothing and is often not saleable at that figure).

TESTED 2011-2026 (point in time: a year's statements count from its annual results date; liquid non-financial stocks;
next open; against similar liquid stocks; before costs; first session of each quarter): as a group a value trap,
not a bargain. Shown as a watch list with these facts, never as a buy list.

Figures: Karachi Stocks (Business Recorder) yearly statements (company figures), cached per stock and refreshed
weekly; each one is checked before it is shown: the year's own consistency (assets = liabilities + equity within
1%, equity <= assets, EPS sign = profit sign), the year is recent, EPS against scstrade's yearly EPS (3%), shares
against today's market value / price (a bonus or rights issue since the year end is said), price from today's
close (the radar's checked snapshot)."""
from __future__ import annotations

import json
import re
import time
from datetime import date, datetime
from pathlib import Path

from .common import log

CACHE = Path("state/lab/fin")
REFRESH_DAYS = 7
FINANCIAL = re.compile(r"bank|insurance|modaraba|leasing|invest|mutual|close.?end|exchange traded|reit|real estate inv",
                       re.I)
TESTED = {
    "group": "As a group, 2011-2026 (68 companies, against similar liquid stocks, before costs): -0.9% over 3 months "
             "and -6.3% over a year; the typical one -18% over a year, 31% beat similar stocks, 5 of 15 years "
             "positive. More often a value trap than a bargain.",
    "neg_equity": "Negative equity: -6.1% over 3 months and -20% over a year, 1 of 12 years positive (9 companies): "
                  "the clearest warning.",
    "cheap": "Below half of book value: +10.6% over a year on AVERAGE, but the typical case -22%; the average comes "
             "from a few huge winners and only before 2019 (+46% in 2011-18, -6% since): a lottery ticket.",
    "turn": "A strong latest quarter did not rescue them (-0.6% over 3 months, 142 cases): wait for more than one "
            "good quarter and for borrowings to fall.",
    "bias": "The price history holds only companies listed today; the ones that went bust are missing, so the real "
            "record of distressed stocks is WORSE than these numbers.",
}


def _num(x):
    try:
        v = float(x)
        return None if v != v else v
    except (TypeError, ValueError):
        return None


def statements(sym: str, refresh: bool = True, today: date | None = None) -> dict | None:
    """Karachi Stocks yearly statements, cached; refreshed when older than REFRESH_DAYS (only if refresh)."""
    p = CACHE / f"{sym}.json"
    d = None
    if p.exists():
        try:
            d = json.loads(p.read_text())
        except Exception:  # noqa: BLE001
            d = None
    today = today or date.today()
    age = (today - date.fromisoformat(d["_fetched"])).days if d and d.get("_fetched") else 999
    if age < REFRESH_DAYS or not refresh:
        return d if d and d.get("years") else None
    from .sources import khi
    try:
        f = khi.financials(sym)
    except Exception as e:  # noqa: BLE001
        log.warning("distress: statements %s: %s", sym, e)
        return d if d and d.get("years") else None
    if f is None:   # fetch failed (site down / blocked): keep the old copy, try again next run
        return d if d and d.get("years") else None
    f = dict(f or {})
    f["_fetched"] = f"{today:%Y-%m-%d}"
    CACHE.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(f))
    return f if f.get("years") else None


def _year_values(f: dict, i: int) -> dict:
    def v(k):
        arr = f.get(k) or []
        return _num(arr[i]) if i < len(arr) else None
    return {"fa": v("Fixed Assets"), "ta": v("Total Assets"), "tl": v("Total Liabilities"), "eq": v("Shareholder Equity"),
            "reval": v("Surplus On Revaluation of Assets") or 0.0, "pat": v("PAT"), "eps": v("EPS"), "ebit": v("EBIT"),
            "fc": v("Financial Charges"), "ca": v("Current Assets"), "cl": v("Total Current Liabilities"),
            "ibd_lt": v("Interest Bearing Long Term Liability") or 0.0, "ibd_st": v("Interest Bearing Short Term Liability") or 0.0,
            "cash": v("Cash in Hand and Bank"), "sh": v("Number of Shares"), "ocf": v("Operating Cash Flow"),
            "sales": v("Sales"), "debtors": v("Trade Debts"), "stock": v("Stock in Trade"), "stores": v("Stores and Spares")}


def measure(x: dict, price: float, shares_now: float | None = None) -> dict:
    """All ratios of one year's statements at today's price. Per-share figures use today's share count when given."""
    sh = shares_now or x["sh"]
    ibd = x["ibd_lt"] + x["ibd_st"]
    eq_x = x["eq"] - x["reval"]
    m = {"fa_pct": x["fa"] / x["ta"] * 100, "bvps": x["eq"] / sh, "bvx": eq_x / sh, "fa_ps": x["fa"] / sh,
         "ibd": ibd, "de": (ibd / x["eq"]) if x["eq"] > 0 else None,
         "cover": (x["ebit"] / x["fc"]) if x["fc"] and x["fc"] > 0 and x["ebit"] is not None else None,
         "cr": (x["ca"] / x["cl"]) if x["ca"] and x["cl"] else None,
         "pb": price / (x["eq"] / sh) if x["eq"] > 0 else None,
         "pbx": price / (eq_x / sh) if eq_x > 0 else None,
         "reval_pct": x["reval"] / x["eq"] * 100 if x["eq"] > 0 else None,
         "mcap": price * sh}
    flags = []
    if x["pat"] is not None and x["pat"] < 0:
        flags.append("loss")
    if x["fc"] and x["fc"] > 0 and x["ebit"] is not None and x["ebit"] < x["fc"]:
        flags.append("cover")
    if x["eq"] <= 0 or ibd >= x["eq"]:
        flags.append("debt")
    if x["cl"] and x["ca"] and x["ca"] < x["cl"]:
        flags.append("liquidity")
    m["flags"], m["score"] = flags, len(flags)
    m["heavy"] = m["fa_pct"] >= 50
    m["distressed"] = m["heavy"] and m["score"] >= 2
    return m


def _announced_eps(sym: str, y: str) -> float | None:
    """Full-year EPS from the results announcements (scstrade history; FY / CY label of that year)."""
    try:
        from . import earnings
        h = earnings.company(sym)
        if h is None or h.empty:
            return None
        r = h[h["kind"].isin(["FY", "CY"]) & (h["yy"] == int(y[:4]) % 100)]
        return _num(r.iloc[-1]["eps_cum"]) if len(r) else None
    except Exception:  # noqa: BLE001
        return None


def _newer_annual(sym: str, y: str) -> str:
    """'FY26 results are out (EPS -7.62, 24 Sep 2026)' when a full year newer than the statements is announced."""
    try:
        from . import earnings
        h = earnings.company(sym)
        r = h[h["kind"].isin(["FY", "CY"]) & (h["yy"] > int(y[:4]) % 100)] if h is not None and not h.empty else []
        if len(r):
            last = r.iloc[-1]
            return (f"{last['label']} results are out (EPS {last['eps_cum']:.2f}, {last['date']:%d %b %Y}); "
                    f"the balance sheet shown is the year before")
    except Exception:  # noqa: BLE001
        pass
    return ""


def check(f: dict, snap: dict | None, price: float | None, today: date | None = None, sym: str = "") -> dict:
    """Latest usable year + checks. {ok, problems, notes, year, x, shares_now}."""
    from .sources import khi
    today = today or date.today()
    out = {"ok": False, "problems": [], "notes": []}
    if not f or not f.get("years"):
        out["problems"].append("no yearly statements")
        return out
    f = khi.check_financials(dict(f))
    yrs = [str(y) for y in f["years"]]
    i = next((k for k, y in enumerate(yrs) if y not in set(map(str, f.get("bad_years") or []))), None)
    if i is None:
        out["problems"].append("every year failed the consistency check")
        return out
    if i > 0:
        out["notes"].append(f"latest year {yrs[0]} failed the consistency check; {yrs[i]} used")
    y = yrs[i]
    x = _year_values(f, i)
    if None in (x["fa"], x["ta"], x["eq"], x["pat"], x["sh"]) or x["ta"] <= 0 or x["sh"] <= 0:
        out["problems"].append(f"{y}: a key figure is missing")
        return out
    try:
        yi = int(y[:4])
    except ValueError:
        out["problems"].append(f"year label {y!r} not understood")
        return out
    if yi < today.year - 2:
        out["problems"].append(f"latest statements are for {y}: too old")
        return out
    if yi < today.year - 1:   # e.g. Dec 2024 accounts still the latest in Dec 2026: late filing is itself a warning
        out["notes"].append(f"latest published accounts are for {y}: newer ones are overdue")
    if x["tl"] is not None and abs(x["ta"] - (x["tl"] + x["eq"])) > 0.01 * x["ta"]:
        out["problems"].append(f"{y}: assets differ from liabilities + equity by more than 1%")
        return out
    if x["fa"] > x["ta"] * 1.001 or (x["ca"] is not None and x["ca"] > x["ta"] * 1.001):
        out["problems"].append(f"{y}: fixed or current assets above total assets")
        return out
    nw = _newer_annual(sym, y) if sym else ""
    if nw:   # CNERGY / PIBTL / ASTL 8 Dec 2026: FY25 loss statements while FY26 was already a profit
        out["problems"].append(nw.replace("; the balance sheet shown is the year before",
                                          f"; statements here only go to {y}: waits until the source has them"))
        return out
    parts = [x[k] for k in ("cash", "debtors", "stock", "stores") if x.get(k)]
    if x["ca"] is not None and parts and max(parts) > x["ca"] * 1.001:
        out["problems"].append(f"{y}: current assets smaller than one of their own parts (a unit slip in the source)")
        return out
    # EPS against scstrade's yearly EPS (group names skip: their scstrade EPS is consolidated)
    ann = (snap or {}).get("eps_annual") or {}
    group = "consolidated" in ((snap or {}).get("name") or "").lower()
    e = next((v for k, v in ann.items() if str(k)[:4] == y[:4]), None)
    if group:
        out["notes"].append("group: company-only statements")
    elif e is not None and x["eps"] is not None:
        if abs(e - x["eps"]) > max(0.03 * abs(x["eps"]), 0.02):
            out["problems"].append(f"{y} EPS {x['eps']:.2f} here vs {e:.2f} on scstrade")
            return out
        out["notes"].append(f"{y} EPS matches scstrade")
    else:
        e2 = _announced_eps(sym, y)
        if e2 is not None and x["eps"] is not None:
            if abs(e2 - x["eps"]) > max(0.03 * abs(x["eps"]), 0.02):
                out["problems"].append(f"{y} EPS {x['eps']:.2f} here vs {e2:.2f} announced")
                return out
            out["notes"].append(f"{y} EPS matches the results announcement")
        else:
            out["notes"].append(f"{y} EPS not cross-checked (no second source)")
    # shares: today's count against the year-end count
    v = (snap or {}).get("values") or {}
    shares_now = None
    # scstrade's snapshot: 'nos' = shares outstanding in millions (market cap is in Rs bn, rounded: not used)
    if v.get("nos"):
        shares_now = v["nos"] * 1e6
        if abs(shares_now / x["sh"] - 1) > 0.03:
            out["notes"].append(f"shares {x['sh'] / 1e6:,.0f}m at the year end, {shares_now / 1e6:,.0f}m now "
                                "(bonus or rights issue since): per-share figures use today's count")
        else:
            shares_now = x["sh"]
    if not price or price <= 0:
        out["problems"].append("no price")
        return out
    out.update(ok=True, year=y, x=x, shares_now=shares_now or x["sh"])
    return out


def assess(sym: str, f: dict, snap: dict | None, price: float, today: date | None = None) -> dict | None:
    ck = check(f, snap, price, today, sym)
    if not ck["ok"]:
        return {"sym": sym, "ok": False, "problems": ck["problems"]}
    m = measure(ck["x"], price, ck["shares_now"])
    return {"sym": sym, "ok": True, "year": ck["year"], "x": ck["x"], "m": m, "notes": ck["notes"], "price": price,
            "name": (snap or {}).get("name") or sym, "sector": (snap or {}).get("sector") or ""}


def _hint(sn: dict) -> int:
    """Fetch order for never-cached stocks: likely distressed first (scstrade shows a loss year or a high P/B gap)."""
    ann = sn.get("eps_annual") or {}
    last = ann[max(ann)] if ann else None
    return 0 if (last is not None and last < 0) else 1


def scan(cfg: dict, r: dict, st: dict, session: str, budget_s: float = 240) -> dict:
    """Every liquid non-financial stock of the radar: statements (cached), checks, the distressed list, and today's
    few to show (new entrants first, then the longest not shown)."""
    conf = (cfg.get("lab") or {}).get("distress") or {}
    min_adtv = float(conf.get("min_adtv", 1e6))
    snaps, act = r.get("snaps") or {}, r.get("act") or {}
    rows = [x for x in r.get("rows") or [] if not FINANCIAL.search(x.get("sector") or "") and (x.get("adtv") or 0) >= min_adtv]
    t0, fetched = time.time(), 0
    today = datetime.strptime(session, "%Y-%m-%d").date()

    def age(sym):
        p = CACHE / f"{sym}.json"
        if not p.exists():
            return 999
        try:
            return (today - date.fromisoformat(json.loads(p.read_text()).get("_fetched", "2000-01-01"))).days
        except Exception:  # noqa: BLE001
            return 999
    order = sorted(rows, key=lambda x: (-min(age(x["sym"]), 999), _hint(snaps.get(x["sym"]) or {}), -(x.get("adtv") or 0)))
    res, problems = [], {}
    for x in order:
        s = x["sym"]
        refresh = time.time() - t0 < budget_s
        f = statements(s, refresh=refresh, today=today)
        if refresh and age(s) == 0:
            fetched += 1
        if not f:
            continue
        price = x.get("close") or x.get("price")
        a = assess(s, f, snaps.get(s), price, today)
        if not a["ok"]:
            problems[s] = a["problems"][0]
            continue
        a["adtv"], a["chg"] = x.get("adtv"), x.get("chg")
        res.append(a)
    dist = [a for a in res if a["m"]["distressed"]]
    mem = st.setdefault("distress", {"shown": {}, "seen": {}})
    seen, shown = mem.setdefault("seen", {}), mem.setdefault("shown", {})
    new = [a for a in dist if a["sym"] not in seen]
    for a in dist:
        seen.setdefault(a["sym"], session)
    for s in [s for s in seen if s not in {a["sym"] for a in dist}]:
        seen.pop(s)   # left the list: a later return counts as new again
    n = int(conf.get("per_day", 5))
    rest = sorted([a for a in dist if a not in new], key=lambda a: (shown.get(a["sym"], ""), -(a["adtv"] or 0)))
    today_list = (sorted(new, key=lambda a: -(a["adtv"] or 0)) + rest)[:n]
    for a in today_list:
        shown[a["sym"]] = session
        a["new"] = a in new
    for s, why in problems.items():
        log.info("distress: not shown, data check: %s: %s", s, why)
    log.info("distress: %d stocks with statements (%d fetched), %d distressed asset-heavy, %d shown, %d failed checks",
             len(res), fetched, len(dist), len(today_list), len(problems))
    return {"session": session, "n": len(res), "n_dist": len(dist), "n_new": len(new), "list": today_list,
            "all": sorted(dist, key=lambda a: -(a["adtv"] or 0)), "problems": len(problems), "fetched": fetched}


FLAG_WORDS = {"loss": "loss for the year", "cover": "operating profit below finance cost",
              "debt": "borrowings at or above equity", "liquidity": "current assets below current liabilities"}


def _rs(v: float) -> str:
    return f"Rs {v / 1e9:,.1f} bn" if abs(v) >= 1e9 else f"Rs {v / 1e6:,.0f} m"


def stock_lines(a: dict) -> list[str]:
    m, x, y = a["m"], a["x"], a["year"]
    L = [f"{a['sym']} ({a['name']}), Rs {a['price']:,.2f}, market value {_rs(m['mcap'])}. Fixed assets "
         f"{m['fa_pct']:.0f}% of total assets ({_rs(x['fa'])}, Rs {m['fa_ps']:,.2f} a share). FY{y[2:4]}: "
         + "; ".join(FLAG_WORDS[f] for f in m["flags"]) + "."]
    bv = (f"Book value Rs {m['bvps']:,.2f} a share (P/B {m['pb']:.2f}x)" if m["pb"] else
          f"NEGATIVE equity ({_rs(x['eq'])})")
    if x["reval"] > 0:
        bv += (f"; without the {_rs(x['reval'])} revaluation surplus Rs {m['bvx']:,.2f} (P/B {m['pbx']:.2f}x)" if m["pbx"]
               else f"; without the {_rs(x['reval'])} revaluation surplus equity is NEGATIVE")
    L.append(bv + ".")
    debt = f"Borrowings {_rs(m['ibd'])}" + (f" = {m['de']:.1f}x equity" if m["de"] is not None else "")
    if m["cover"] is not None:
        debt += f"; operating profit covers finance cost {m['cover']:.2f}x"
    if m["cr"] is not None:
        debt += f"; current ratio {m['cr']:.2f}"
    if x["pat"] is not None:
        debt += f"; profit after tax {_rs(x['pat'])}"
    L.append(debt + ".")
    if a.get("notes"):
        L.append("Checks: " + "; ".join(a["notes"]) + ".")
    return L


def text(res: dict) -> str:
    from .common import esc
    if not res.get("list"):
        return ""
    out = [f"<b>Distressed asset-heavy watch · {res['session']}</b>",
           f"{res['n_dist']} of {res['n']} checked companies qualify (fixed assets 50%+ of assets, 2+ distress signs)"
           + (f"; {res['n_new']} new today" if res["n_new"] else "") + "."]
    for a in res["list"]:
        out.append("")
        out.append(("NEW: " if a.get("new") else "") + esc(" ".join(stock_lines(a))))
    out += ["", esc(TESTED["group"]), esc(TESTED["neg_equity"]), esc(TESTED["cheap"]), esc(TESTED["turn"]),
            esc(TESTED["bias"]), "Information only, not investment advice."]
    return "\n".join(out)
