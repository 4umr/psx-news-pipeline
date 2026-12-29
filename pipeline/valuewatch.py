"""Value Watch: which large PSX shares trade far below our own fair value, for the community (main channel).

FAIR VALUE = rightprice.py since 29 Dec 2026: the method that worked for the share's sector (fertilizer, banks, oil and
gas producers, power, fuel sellers, cement); other sectors are not valued. `value` below (A profit fading, B dividends)
is still the method for power companies.
Tested month by month since 2012 (research/fair_value/buy_price.py): 25%+ below value made money over the next 12
months in 86% of 938 cases; with every check below passed, 88% of 95 cases (15 companies): the checks add little.
CHECKS: 25%+ below value; latest quarter's profit above a year ago; price above its 200-day average; still worth the
price on a 5-year normal profit (a caution against boom years, not proven to add anything); dividend covered by profit.
Posted once a week (Friday's Lab run) and at once when a share newly passes every check. Words are fixed rules, no AI."""
from __future__ import annotations

import json
from datetime import date, datetime

from .common import ROOT, count, log, now_pkt

PATH = ROOT / "state" / "lab" / "value.json"
CHEAP = 4 / 3            # value / price: 25% below value
LEAVE = 1 / 0.85         # a listed share stays until it is less than 15% below value (no weekly in and out at the line)
TOP = 110                # by market value among the shares traded that day; the test covered the largest 100
ROW = 104                # characters that always fit the two lines of a card row
YEARS, G_CAP, G_LONG = 10, 0.08, 0.05
NOTE = "We may hold shares in the companies named here. For information only, not investment advice."


def required(policy: float | None) -> float:
    return min(max((policy or 12.0) / 100, 0.09), 0.16) + 0.05


def value(bv: float, eps: float, dps: float, roe5: float | None, r: float) -> float | None:
    """Fair value per share in rupees; None when profit or book value is not positive."""
    if not bv or bv <= 0 or not eps or eps <= 0:
        return None
    dps = max(dps or 0.0, 0.0)
    roe, pay = eps / bv, min(dps / eps, 1.0)
    g = min(max(roe * (1 - pay), 0.0), G_CAP, r - 0.04)
    x = roe * (1 + g)
    a = b = bv
    for t in range(1, YEARS + 1):
        a += (x + (r - x) * (t - 1) / YEARS - r) * b / (1 + r) ** t
        b *= 1 + g
    gd = min(max((roe + (roe if roe5 is None else roe5)) / 2 * (1 - pay), 0.0), G_CAP, r - 0.04)
    d, w = dps, 0.0
    for t in range(1, 6):
        d *= 1 + gd
        w += d / (1 + r) ** t
    w += d * (1 + G_LONG) / (r - G_LONG) / (1 + r) ** 5
    return (a + w) / 2


def assess(p: float, bv: float, eps: float, dps: float, roe5: float | None, q0: float | None, q1: float | None,
           ma200: float | None, r: float, sector: str | None = None) -> dict | None:
    """Value, discount and the checks for one share. An unknown input fails its check."""
    from . import rightprice
    of = (lambda e: rightprice.of(sector, p, bv, e, dps, roe5).get("fair")) if sector is not None else (lambda e: value(bv, e, dps, roe5, r))
    fv = of(eps)
    if not fv or not p:
        return None
    normal = of(roe5 * bv) if roe5 and roe5 > 0 else None
    checks = {"profit": q0 is not None and q1 is not None and q0 > q1, "trend": bool(ma200) and p > ma200,
              "normal": normal is not None and normal >= p, "cover": (dps or 0) <= eps}
    why = []
    if not checks["normal"]:
        why.append("not cheap in a normal year")
    if not checks["cover"]:
        why.append("paid out more than it earned")
    if not checks["profit"]:
        why.append("latest profit is below a year ago" if q0 is not None and q1 is not None else "no profit figure from a year ago")
    if not checks["trend"]:
        why.append("price trend is down" if ma200 else "price history too short")
    if roe5 is not None and roe5 < 0.10:
        why.append("low profit for its assets")
    return {"price": p, "fair": fv, "ratio": fv / p, "below": 1 - p / fv, "checks": checks, "why": why,
            "passed": fv / p >= CHEAP and all(checks.values())}


def _rough(sn: dict, r: float) -> float:
    v = sn.get("values") or {}
    q = sn.get("eps_quarters") or {}
    ks = sorted(q)[-4:]
    eps = sum(q[k] for k in ks) if len(ks) == 4 else v.get("laeps")
    p = v.get("price")
    if not p or not v.get("bv") or not eps:
        return 0.0
    from . import rightprice
    fv = rightprice.of(sn.get("sector") or "", p, v["bv"], eps, max(v.get("d") or 0, (v.get("dy") or 0) * p / 100), None).get("fair")
    return fv / p if fv else 0.0


def _large(snaps: dict, act: dict) -> list[str]:
    """The largest companies that people can actually trade (Rs 5m a day on average)."""
    cap = {}
    for s, sn in snaps.items():
        v = sn.get("values") or {}
        p = (act.get(s) or {}).get("trading_close") or v.get("price")
        if p and v.get("nos"):
            cap[s] = v["nos"] * p
    top = sorted(cap, key=cap.get, reverse=True)[:TOP]
    return [s for s in top if (snaps[s]["values"].get("avgvol") or 0) * (snaps[s]["values"].get("price") or 0) >= 5e6]


def _tolerable(problems: list[str]) -> bool:
    """Only a small disagreement between two sources on one quarter is accepted (the lower yearly profit is used)."""
    import re
    return all((m := re.search(r"\((\d+)% apart\)", x)) and int(m[1]) <= 20 for x in problems)


def one(sym: str, sn: dict, close: float | None, r: float, cost: float, today: date) -> dict | None:
    """Fully checked figures for one share (same data checks as every Lab card)."""
    from . import earnings, fairvalue, lab, longplan, underdog
    from .sources import scs
    v = underdog.verify(sym, sn, close, cost)
    if v["problems"] and not _tolerable(v["problems"]):
        log.info("value watch: %s left out, data check: %s", sym, v["problems"][0])
        return None
    vals = {**sn["values"], "bv": v.get("bv_now") or sn["values"].get("bv")}
    f = longplan.derive(scs.results_history(sym), v["all_quarters"], v["ttm"], (v["fv"] or {}).get("oneoff"), vals, sn.get("sector") or "",
                        cost, today, v["problems"])
    eps = f["eps"]
    if v["problems"] and eps:
        t = earnings.company(sym).sort_values("date")["ttm"].iloc[-1]
        eps = min(eps, float(t)) if t == t else eps
    px = [x[2] for x in lab._history(sym)][-200:]
    a = assess(close or f["c"], f["bv"], eps, f["dps"], fairvalue._norm_roe(sn.get("eps_annual") or {}, v.get("bv_hist")), f["q0"], f["q1"],
               sum(px) / len(px) if len(px) >= 150 else None, r, sn.get("sector") or "")
    if not (v["fv"].get("right") or {}).get("fair"):     # parent and group profit too far apart, or a failed check
        return None
    return a and {"sym": sym, "name": sn.get("name") or sym, "sector": sn.get("sector") or "", **a}


def valued(sn: dict) -> bool:
    from .rightprice import RULES
    return (sn.get("sector") or "").upper().strip() in RULES


def scan(cfg: dict, radar: dict, policy: float | None, today: date, floor: float, keep: list[str] = ()) -> list[dict]:
    """Rough pass on the snapshots the radar already read, full checks on what may qualify (and on listed shares)."""
    from concurrent.futures import ThreadPoolExecutor

    from . import fairvalue
    r, cost = required(policy), radar.get("coe") or fairvalue.coe(cfg, policy)
    snaps, act = radar.get("snaps") or {}, radar.get("act") or {}
    rough = {s: _rough(snaps[s], r) for s in _large(snaps, act)}
    names = [s for s in sorted(rough, key=rough.get, reverse=True) if rough[s] >= floor][:30]
    names += [s for s in keep if s in snaps and s not in names and valued(snaps[s])]

    def safe(s):
        try:
            return one(s, snaps[s], (act.get(s) or {}).get("trading_close"), r, cost, today)
        except Exception as e:  # noqa: BLE001  one company's bad data must not stop the others
            log.warning("value watch: %s could not be checked (%s)", s, type(e).__name__)
            return None
    with ThreadPoolExecutor(3) as ex:
        out = [x for x in ex.map(safe, names) if x]
    log.info("value watch: %d large shares, %d checked fully, %d passed the data checks", len(rough), len(names), len(out))
    return sorted(out, key=lambda x: -x["ratio"])


def update(st: dict, items: list[dict], session: str, kse: float | None) -> dict:
    """Keeps the list between posts: new, still there, left. A share that could not be checked today stays listed."""
    listed = st.setdefault("listed", {})
    by = {x["sym"]: x for x in items}
    new, left, passed = [], [], []
    for x in items:
        if x["ratio"] >= CHEAP and x["sym"] not in listed:
            listed[x["sym"]] = {"d": session, "px": x["price"], "fv": x["fair"], "k": kse, "passed": False}
            new.append(x["sym"])
    for s in list(listed):
        x = by.get(s)
        if not x:
            continue
        if x["ratio"] < LEAVE:
            o = listed.pop(s)
            left.append({"sym": s, **o, "end": session, "px1": x["price"], "fv1": x["fair"], "k1": kse})
        elif x["passed"] and not listed[s].get("passed"):
            listed[s]["passed"] = True
            passed.append(s)
        elif not x["passed"]:
            listed[s]["passed"] = False
    st.setdefault("left", []).extend(left)
    del st["left"][:-200]
    return {"new": new, "left": left, "passed": passed}


def short_name(name: str) -> str:
    """'Nishat Mills Ltd. Consolidated' -> 'Nishat Mills'."""
    import re
    s = re.sub(r"\b(Consolidated|Cons|Limited|Ltd|Company|Co|Corporation)\b\.?|\(.*?\)", "", name or "")
    return re.sub(r"\s+", " ", re.sub(r"^The\s+", "", s.strip()).replace(" Of ", " of ").strip(" .,&"))


def _line(x: dict) -> str:
    f = ",.0f" if x["price"] >= 100 else ",.1f"
    return f"Rs {x['price']:{f}}, fair value Rs {x['fair']:{f}}"


def _pct(x: float) -> str:
    return f"{x * 100:+.0f}%"


def _why(x: dict) -> str:
    w = x["why"][:2]
    if "REFINERY" in (x.get("sector") or "").upper():      # known cause, true of every refinery
        w = w[:1] + ["refinery profits swing a lot"]
    s = "; ".join(w)
    if x["passed"]:
        s = "passes every check" + ("; " + s if s else "")
    return s[:1].upper() + s[1:]


def _left_line(o: dict) -> str:
    move = o["px1"] / o["px"] - 1
    reason = "its fair value fell" if o["fv1"] < o["fv"] * 0.9 else "the gap to fair value has narrowed"
    k = f", KSE-100 {_pct(o['k1'] / o['k'] - 1)}" if o.get("k") and o.get("k1") else ""
    return f"{o['sym']} left the list: {reason}. Price {_pct(move)} since {_day(o['d'])}{k}"


def _day(d: str) -> str:
    return datetime.strptime(d[:10], "%Y-%m-%d").strftime("%d %b").lstrip("0")


def build(items: list[dict], st: dict, ch: dict, session: str, policy: float | None, kse: float | None, rows_max: int = 7) -> tuple[dict, str]:
    """(card spec for cards.alert_card, WhatsApp-ready text)."""
    listed = st.get("listed") or {}
    on = sorted([x for x in items if x["sym"] in listed], key=lambda x: (not x["passed"], -x["ratio"]))
    near = [x for x in items if x["sym"] not in listed and 1 / 0.9 <= x["ratio"] < CHEAP and x["checks"].get("normal", True)
            and x["checks"].get("cover", True)][:6]
    ok = [x for x in on if x["passed"]]
    n = len(on)
    if ok:
        title = f"{' and '.join(x['sym'] for x in ok[:2])} {'pass' if len(ok) > 1 else 'passes'} every value check" if len(ok) <= 2 else \
            f"{len(ok)} cheap shares pass every value check"
    elif n:
        title = f"{count(n, 'share')} far below fair value, but none passes every check" if n > 1 else \
            f"{on[0]['sym']} is far below fair value, but fails a check"
    else:
        title = "No large share is 25% below fair value today"
    def row(x):   # the card shows two lines: a long company name drops the second reason, never half a sentence
        t = f"{short_name(x.get('name', ''))}: {_line(x)}. {_why(x)}".removeprefix(": ")
        return t if len(t) <= ROW else t.split("; ")[0]
    rows = [(x["sym"], row(x), f"{x['below'] * 100:.0f}% below",
             1 if x["passed"] else None)
            for x in on[:rows_max]]
    extra = []
    for s in ch["new"]:
        if s in listed and st.get("weekly"):
            extra.append(f"New on the list: {s}")
    extra += [_left_line(o) for o in ch["left"]]
    if st.get("dropped"):
        extra.insert(0, f"{', '.join(st['dropped'][:6])} no longer listed: from this week we value only sectors where our method has worked")
    old = [(x, listed[x["sym"]]) for x in on if listed[x["sym"]]["d"] != session]
    if old:
        extra.append("Since we listed them: " + ", ".join(f"{x['sym']} {_pct(x['price'] / o['px'] - 1)}"
                     + (f" (KSE-100 {_pct(kse / o['k'] - 1)})" if kse and o.get("k") else "") for x, o in old[:6]))
    if near:
        extra.append("10% to 25% below fair value: " + ", ".join(f"{x['sym']} {x['below'] * 100:.0f}%" for x in near))
    how = ("Fair value is our own estimate, worked out with the method that has worked best for each sector (fertilizer, banks, oil and gas, "
           "power, fuel and gas sellers, cement; other sectors are not valued). Cheap shares can stay cheap: "
           "we also check profit direction, price trend, a normal year's profit and dividend cover. Since 2012, large shares 25% or more "
           "below value made money over the next year in 86% of cases, and in 88% of the 95 cases that passed every check "
           "(companies still listed today; 2018 was a bad year). " + NOTE)
    spec = {"theme": "markets", "kicker": "Value Watch", "title": title, "rows": rows, "rows_title": "Shares 25% or more below our fair value",
            "why": how, "why_title": "How to read this", "extra": extra[:4], "extra_title": "What changed",
            "source": f"Pakistan Investors research; prices of {_day(session)} from PSX, company results from PSX and scstrade"}
    if not old and not ch["left"] and not (ch["new"] and st.get("weekly")):
        spec["extra_title"] = "Next in line"
    L = [f"<b>Value Watch: {title}</b>", ""]
    for x in on[:rows_max]:
        nm = short_name(x.get("name", ""))
        L.append(f"<b>{nm + ' (' + x['sym'] + ')' if nm else x['sym']}</b>: {_line(x)} ({x['below'] * 100:.0f}% below). {_why(x)}.")
    L += ([""] if on else []) + [e + "." for e in extra[:5]]
    L += ["", "How it works: our own estimate from profit, assets and dividends. A cheap share can stay cheap, so check the reason next to each name.",
          "", NOTE]
    return spec, "\n".join(L)


def load() -> dict:
    try:
        return json.loads(PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def due(st: dict, session: str) -> bool:
    """Friday's session, or a week without a post (a holiday on Friday, the first run)."""
    if not st.get("weekly"):
        return True
    gap = (date.fromisoformat(session) - date.fromisoformat(st["weekly"])).days
    return gap >= 7 or (gap >= 1 and date.fromisoformat(session).weekday() == 4)


def run(cfg: dict, radar: dict, session: str, policy: float | None, kse: float | None, sender, preview: bool = False) -> bool:
    """Called by lab.run every trading day after the radar. True when something was posted."""
    conf = (cfg.get("lab") or {}).get("value_watch") or {}
    if not conf.get("enabled", True):
        return False
    from .cards import alert_card
    from .style import to_whatsapp
    st = load()
    if st.get("last") == session and not preview:
        return False
    weekly = preview or due(st, session)
    gone = [s for s in list(st.get("listed") or {}) if s in (radar.get("snaps") or {}) and not valued(radar["snaps"][s])]
    for s in gone:                            # listed under the old formula, in a sector where no formula has worked
        st["listed"].pop(s)
    if gone:
        st["dropped"] = gone
    items = scan(cfg, radar, policy, date.fromisoformat(session), 1.0 if weekly else 1.25, list(st.get("listed") or {}))
    if not items:
        log.warning("value watch: nothing could be checked, no post")
        return False
    ch = update(st, items, session, kse)
    st["last"] = session
    sent = False
    if weekly or ch["passed"]:
        spec, text = build(items, st, ch, session, policy, kse)
        png = alert_card(cfg, spec, now_pkt())
        if preview:
            sender.send_admin_photo(png, "[Preview, not posted] " + text, name="value_watch")
            return True
        sent = bool(sender.send_photo(png, text, name="value_watch"))
        if sent and sender.admin and cfg.get("brand", {}).get("whatsapp_copy", "important") != "off":
            sender.send_admin_plain("WhatsApp-ready copy (long-press, copy, paste):\n\n" + to_whatsapp(text, cfg))
        log.info("value watch: posted to the channel: %s", sent)
        if not sent:
            return False                      # nothing saved: tried again at the next run
        if weekly:
            st["weekly"] = session
        st.pop("dropped", None)
    if not getattr(sender, "dry", False):
        PATH.parent.mkdir(parents=True, exist_ok=True)
        PATH.write_text(json.dumps(st, ensure_ascii=False), encoding="utf-8")
    return sent


def manual(cfg: dict, dry: bool = False, preview: bool = False) -> None:
    """`lab --value [--preview]`: the same post now, on the last closed session (reads the traded companies itself)."""
    from concurrent.futures import ThreadPoolExecutor

    from . import lab
    from .sources import scs, scs_deep
    from .telegram import Sender
    idx = lab._index()
    session = max(idx)
    act = {r["company_code"].strip(): r for r in scs.daily_activity() if r.get("company_code")}
    names = [s for s, r in act.items() if (r.get("trading_close") or 0) * (r.get("trading_vol") or 0) >= 1e6]
    with ThreadPoolExecutor(4) as ex:
        snaps = {s: sn for s, sn in zip(names, ex.map(scs_deep.snapshot, names)) if sn}
    _, _, sbp = lab._shared(cfg, idx, session, scs.kse100_view())
    run(cfg, {"snaps": snaps, "act": act}, session, (sbp or {}).get("policy_rate"), idx.get(session), Sender(dry), preview)
