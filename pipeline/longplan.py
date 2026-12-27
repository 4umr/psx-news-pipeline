"""The long plan: a dividend plan with its own rules, kept apart from /myportfolio (Umer, 27 Dec 2026: "every single
notification, reminder and everything related to my plan, so I never miss out ... when to buy a share of which and how
much ... and when to sell it if something goes wrong"). Private, bot chat only. Study: docs/dividend-20.md.

Set up once in the bot chat (amounts in rupees; '5 lakh' works too). The amounts are made-up examples:
  /lp
  filer yes                 no = dividends taxed at double the rate, so every buying price is lower
  start 11 Jan 2027         the day the first part is bought; 'parts 3' = one part a month
  FFC 200000 parts 3
  UBL 300000                without 'parts': bought in one go when it reaches its price
  TBILL 6M 100000
  GOLD 90000 parts 3
Later: /lp = report now; /lp filer yes, /lp start 1 Feb 2027, /lp UBL 250000 change one thing; /lp remove UBL.
  /lpbuy FFC 100 @ 500 · /lpbuy TBILL 6M 100000 · /lpbuy GOLD 30000 · /lpsell FFC 100 @ 600 · /lpdiv FFC 2500

BUY when all four are true, at or under dividends x (1 - tax) / 9%:
  1 after-tax yield 9%+   2 a cash dividend in each of the last two years   3 latest quarter's profit not below a year ago
  4 dividends under 80% of the last four quarters' profit (a one-off quarter counts at its normal level)
SELL everything when one is true: no dividend for 12 months; a loss over four quarters; quarterly profit below a year
  earlier two quarters in a row. A lower price alone is never a reason.
LIMITS: 15% of the plan in one share when buying; back to 15% when it grows past 22.5%.
Fair value (information, not a check): returns stay = book x (ROE1 - g) / (r - g); returns fade = ROE falls to r over
  ten years. r = 10-year government bond + 5%, g = ROE x profit kept, at most 8%.

Messages: buying price near / reached with shares and rupees, monthly part due, a check that changed, every result with
the checks run again, announcements, sharp moves, bad news, ex-dates, dividends that should have arrived and where to
reinvest them, T-bill auctions (day before + morning) and maturities, State Bank meetings, quarterly review, yearly gold
reset, tax return, warnings on reserves / rupee / policy rate, and a full report every Friday.

PRIVACY: the state key long_plan is sealed (state.PRIVATE), the run log is masked by the caller, no name or amount of the
real plan is ever written into this repository.
"""
from __future__ import annotations

import copy
import re
from calendar import monthrange
from datetime import date, datetime, timedelta

from .common import esc, in_window, log

KEY = "long_plan"
MIN_YIELD, MAX_PAYOUT, CAP, TRIM = 0.09, 0.80, 0.15, 0.225
NEAR = 0.03            # tell him this far above the buying price: money market money needs a day or two to come back
G_CAP, FADE = 0.08, 10
TENOR = {"1M": 28, "3M": 84, "6M": 168, "12M": 364}
RESERVED = {"TOTAL", "FILER", "START", "TBILL", "TBILLS", "GOLD", "REMOVE", "PARTS", "NEW"}
FOOT = "\n<i>Long plan. Private. Information only, not investment advice.</i>"
HOW = ("<b>Long plan</b>: send it once, one line each:\n/lp\nfiler yes\nstart 11 Jan 2027\nFFC 200000 parts 3\nUBL 300000\n"
       "TBILL 6M 100000\nGOLD 90000 parts 3\n\n'parts 3' = bought in three monthly parts; without it the share is bought when it reaches "
       "its price. After buying: /lpbuy FFC 100 @ 500")


# ---------------------------------------------------------------- reading what he types
def money(s: str) -> float | None:
    m = re.fullmatch(r"(?:RS\.?\s*)?([\d,]+(?:\.\d+)?)\s*(LAKHS?|LACS?|L|K|CRORES?|CR)?", s.strip().upper())
    if not m:
        return None
    u = (m.group(2) or "")[:2]
    return float(m.group(1).replace(",", "")) * {"": 1, "LA": 1e5, "L": 1e5, "K": 1e3, "CR": 1e7}[u]


def day(s: str, today: date) -> date | None:
    s = re.sub(r"\s+", " ", s.strip().title())
    for f in ("%Y-%m-%d", "%d %b %Y", "%d %B %Y", "%d-%m-%Y", "%d/%m/%Y"):
        try:
            return datetime.strptime(s, f).date()
        except ValueError:
            pass
    for f in ("%d %b %Y", "%d %B %Y"):          # '1 Feb' = the next one
        try:
            d = datetime.strptime(f"{s} {today.year}", f).date()
            return d if d >= today - timedelta(days=60) else d.replace(year=today.year + 1)
        except ValueError:
            pass
    return None


def parse(body: str, today: date) -> tuple[dict, list[str]]:
    """Lines -> {'filer','start','total','items':{SYM:{tgt,parts}},'gold':{..},'tb':{tenor:tgt},'remove':[..]}, problems."""
    out, bad = {"items": {}, "tb": {}, "remove": []}, []
    for raw in body.splitlines():
        ln = re.sub(r"\s+", " ", raw.strip())
        if not ln:
            continue
        w = ln.split(" ")
        k, rest = w[0].upper(), " ".join(w[1:])
        if k == "FILER" and rest.lower() in ("yes", "no", "y", "n"):
            out["filer"] = rest.lower().startswith("y")
        elif k == "START" and day(rest, today):
            out["start"] = f"{day(rest, today):%Y-%m-%d}"
        elif k == "TOTAL" and money(rest):
            out["total"] = money(rest)
        elif k == "REMOVE" and rest:
            out["remove"].append(rest.upper())
        elif k in ("TBILL", "TBILLS") and (m := re.fullmatch(r"(1|3|6|12) ?M(?:ONTHS?)? (.+)", rest.upper())) and money(m.group(2)):
            out["tb"][m.group(1) + "M"] = money(m.group(2))
        elif (m := re.fullmatch(r"([A-Z][A-Z0-9]{1,9}) (.+?)(?: PARTS? (\d{1,2}))?", ln.upper())) and m.group(1) not in RESERVED - {"GOLD"} \
                and money(m.group(2)):
            it = {"tgt": money(m.group(2)), "parts": max(1, int(m.group(3) or 1))}
            if m.group(1) == "GOLD":
                out["gold"] = it
            else:
                out["items"][m.group(1)] = it
        else:
            bad.append(ln[:40])
    return out, bad


def _st(state) -> dict:
    return state.data.setdefault(KEY, {})


def on(state, cfg: dict) -> dict | None:
    """The plan when it is switched on and set up."""
    if not (cfg.get("long_plan") or {}).get("enabled", True):
        return None
    st = state.data.get(KEY) or {}
    return st if st.get("items") else None


def symbols(state) -> set[str]:
    return set((state.data.get(KEY) or {}).get("items") or {})


def set_plan(state, body: str, now: datetime, known: set[str] | None = None) -> str:
    p, bad = parse(body, now.date())
    if not (p["items"] or p["tb"] or p["remove"] or {"filer", "start", "total", "gold"} & set(p)):
        return HOW + ("\n\nI could not read: " + esc("; ".join(bad[:4])) if bad else "")
    wrong = [s for s in p["items"] if known and s not in known]
    if wrong:
        return f"Not PSX symbols I can find: {esc(', '.join(wrong))}. Nothing was changed."
    st = _st(state)
    if not st.get("items") and not p["items"]:
        return HOW
    st.setdefault("items", {})
    st.setdefault("tb", {})
    st.setdefault("bills", [])
    st.setdefault("divs", [])
    st.setdefault("filer", False)
    st.setdefault("start", f"{now:%Y-%m-%d}")
    for s, it in p["items"].items():
        st["items"].setdefault(s, {"qty": 0, "cost": 0.0, "buys": []}).update(it)
    st["tb"].update(p["tb"])
    if "gold" in p:
        st.setdefault("gold", {"spent": 0.0, "buys": []}).update(p["gold"])
    said = []
    for r in p["remove"]:
        if (st["items"].get(r) or {}).get("qty"):
            said.append(f"{esc(r)} is still held: record the sale first with /lpsell.")
            continue
        st["items"].pop(r, None)
        st["tb"].pop(r.replace("TBILL ", "").replace(" ", ""), None)
        if r == "GOLD" and not (st.get("gold") or {}).get("spent"):
            st.pop("gold", None)
    for k in ("filer", "start", "total"):
        if k in p:
            st[k] = p[k]
    st["refresh"] = True          # read the companies at the next pass
    tot = total(st)
    log.info("long plan: saved (%d stocks)", len(st["items"]))
    L = ["<b>Long plan saved</b>", f"Total Rs {tot:,.0f}, first part on {_d(st['start']):%a %d %b %Y}, tax filer: {'yes' if st['filer'] else 'NO'}"]
    for s, it in sorted(st["items"].items(), key=lambda kv: -kv[1]["tgt"]):
        L.append(f"{esc(s)}: Rs {it['tgt']:,.0f}" + (f" in {it['parts']} monthly parts" if it["parts"] > 1 else " when it reaches its price"))
        if tot and it["tgt"] / tot > CAP + 0.005:
            L.append(f"  Careful: {it['tgt'] / tot:.0%} of the plan. The rule is at most {CAP:.0%} in one share.")
    L += [f"T-bills {t}: Rs {a:,.0f}" for t, a in st["tb"].items()]
    if st.get("gold"):
        L.append(f"Gold: Rs {st['gold']['tgt']:,.0f}" + (f" in {st['gold']['parts']} monthly parts" if st["gold"]["parts"] > 1 else ""))
    if not st["filer"]:
        L.append("\nNot a filer: dividends are taxed at double the rate, so the buying prices are much lower. Send <b>/lp filer yes</b> only when the "
                 "name of the account holder is on FBR's active taxpayer list.")
    L += said
    if bad:
        L.append("I could not read: " + esc("; ".join(bad[:4])))
    L.append("\nThe buying prices and checks follow in a few minutes. /lp shows everything at any time.")
    return "\n".join(L) + FOOT


def _d(s: str) -> date:
    return date.fromisoformat(s)


def planned(st: dict) -> float:
    return sum(i["tgt"] for i in st["items"].values()) + sum((st.get("tb") or {}).values()) + ((st.get("gold") or {}).get("tgt") or 0)


def total(st: dict) -> float:
    return st.get("total") or planned(st)


def record(state, cmd: str, arg: str, now: datetime) -> str:
    """/lpbuy, /lpsell, /lpdiv."""
    st = state.data.get(KEY) or {}
    if not st.get("items"):
        return HOW
    a = re.sub(r"\s+", " ", arg.strip().upper())
    today = f"{now:%Y-%m-%d}"
    if cmd == "lpdiv":
        m = re.fullmatch(r"([A-Z][A-Z0-9]{1,9}) (.+)", a)
        if not m or not money(m.group(2)):
            return "Send it like this: /lpdiv FFC 2500 (the rupees that reached the account)"
        st["divs"].append([today, m.group(1), money(m.group(2))])
        yr = sum(x[2] for x in st["divs"] if x[0] >= f"{now - timedelta(days=365):%Y-%m-%d}")
        return f"Saved. Dividends received in the last 12 months: Rs {yr:,.0f}." + reinvest_line(st) + FOOT
    if m := re.fullmatch(r"T-?BILLS? (1|3|6|12) ?M(?:ONTHS?)?(?: (.+?))?(?: ON (.+))?", a):
        t = m.group(1) + "M"
        if cmd == "lpsell":
            got = [b for b in st["bills"] if b["tenor"] == t]
            if not got:
                return f"No {t} T-bill is saved."
            st["bills"].remove(min(got, key=lambda b: b["due"]))
            return f"{t} T-bill closed." + FOOT
        amt = money(m.group(2) or "")
        d = day(m.group(3), now.date()) if m.group(3) else now.date()
        if not amt or not d:
            return "Send it like this: /lpbuy TBILL 6M 100000 (add 'on 7 Jan' when it started another day)"
        due = d + timedelta(days=TENOR[t])
        st["bills"].append({"tenor": t, "amt": amt, "d": f"{d:%Y-%m-%d}", "due": f"{due:%Y-%m-%d}"})
        return (f"Saved: {t} T-bill Rs {amt:,.0f}, matures about {due:%a %d %b %Y}. I remind you a week before and on the day. "
                "If InvestPak shows another date, send /lpsell and /lpbuy again with 'on' and the right starting day.") + FOOT
    if m := re.fullmatch(r"GOLD (.+)", a):
        amt = money(m.group(1))
        g = st.setdefault("gold", {"tgt": 0, "parts": 1, "spent": 0.0, "buys": []})
        if not amt:
            return "Send it like this: /lpbuy GOLD 30000"
        g["spent"] = max(0.0, g.get("spent", 0.0) + (amt if cmd == "lpbuy" else -amt))
        g.setdefault("buys", []).append([today, amt if cmd == "lpbuy" else -amt, gold_rs(state)])
        return f"Saved. Gold so far: Rs {g['spent']:,.0f} of Rs {g['tgt']:,.0f}." + FOOT
    m = re.fullmatch(r"([A-Z][A-Z0-9]{1,9}) ([\d,]+(?:\.\d+)?)(?: SHARES)? ?(?:@|AT) ?(?:RS\.? ?)?([\d,]+(?:\.\d+)?)", a)
    if not m or m.group(1) not in st["items"]:
        return ("That share is not in the long plan. Add it first, for example /lp FFC 200000." if m else
                f"Send it like this: /{cmd} FFC 100 @ 500")
    s, q, px = m.group(1), float(m.group(2).replace(",", "")), float(m.group(3).replace(",", ""))
    it = st["items"][s]
    if cmd == "lpbuy":
        it["qty"] += q
        it["cost"] += q * px
    else:
        if q > it["qty"] + 1e-6:
            return f"Only {it['qty']:,.0f} {esc(s)} shares are saved. Nothing was changed."
        it["cost"] *= 1 - q / it["qty"]
        it["qty"] -= q
        if it["qty"] < 1e-6:
            it["qty"], it["cost"], it["sold"] = 0, 0.0, today
    it["buys"].append([today, q if cmd == "lpbuy" else -q, px])
    out = f"Saved: {'bought' if cmd == 'lpbuy' else 'sold'} {q:,.0f} {esc(s)} at Rs {px:,.2f}."
    if it["qty"]:
        out += f" Now {it['qty']:,.0f} shares, average Rs {it['cost'] / it['qty']:,.2f}, Rs {it['cost']:,.0f} of Rs {it['tgt']:,.0f}."
    f = (st.get("facts") or {}).get(s)
    if cmd == "lpbuy" and f and f.get("dps") and px > limit(f, st["filer"]) * 1.005:
        out += f" Note: that is above the buying price of Rs {limit(f, st['filer']):,.2f}."
    return out + FOOT


# ---------------------------------------------------------------- the facts and the rules (pure, self-tested)
def tax(f: dict, filer: bool) -> float:
    """Dividend tax: 15% for a filer, 7.5% from independent power producers; double for a non-filer (FBR rate card 2027)."""
    return (0.075 if f.get("power") else 0.15) * (1 if filer else 2)


def limit(f: dict, filer: bool) -> float:
    """The highest price at which the after-tax yield is still 9%."""
    return (f.get("dps") or 0) * (1 - tax(f, filer)) / MIN_YIELD


def net_yield(f: dict, price: float, filer: bool) -> float:
    return (f.get("dps") or 0) * (1 - tax(f, filer)) / price if price else 0.0


def checks(f: dict) -> list[tuple[str, bool, str]]:
    """The three checks that do not depend on the price: (key, passed, in words)."""
    ann, prev = f.get("dps") or 0, f.get("dps_prev") or 0
    q0, q1, e = f.get("q0"), f.get("q1"), f.get("eps")
    po = ann / e if e and e > 0 else None
    return [("paid", ann > 0 and prev > 0, "paid a dividend in both of the last two years" if ann > 0 and prev > 0 else
             "did not pay a dividend in each of the last two years"),
            ("profit", q0 is not None and q1 is not None and q0 >= q1,
             f"latest quarter's profit Rs {q0:,.2f} a share against Rs {q1:,.2f} a year ago" if None not in (q0, q1) else "latest quarter cannot be compared"),
            ("payout", po is not None and po < MAX_PAYOUT,
             f"pays out {po:.0%} of its profit (must be under {MAX_PAYOUT:.0%})" if po is not None else "no profit over the last four quarters")]


def passes(f: dict) -> bool:
    return not f.get("probs") and all(ok for _, ok, _ in checks(f))


def sell_flags(f: dict) -> list[str]:
    out = []
    if f.get("no_div"):
        out.append("no dividend for 12 months")
    if f.get("ttm") is not None and f["ttm"] < 0:
        out.append(f"a loss over the last four quarters (Rs {f['ttm']:,.2f} a share)")
    if f.get("down2"):
        out.append("quarterly profit below a year earlier two quarters in a row")
    return out


def needed(f: dict) -> float | None:
    """Profit a share the NEXT quarter must reach for the profit and payout checks to pass (dividends unchanged)."""
    if None in (f.get("eps"), f.get("nq1")) or not f.get("dps"):
        return None
    return max(f["nq1"], f["dps"] / MAX_PAYOUT - (f["eps"] - f["nq1"]))


def fair(bv: float | None, eps: float | None, payout: float | None, r: float) -> tuple[float, float] | None:
    """(returns stay, returns fade) in rupees."""
    if not bv or bv <= 0 or not eps or eps <= 0:
        return None
    roe = eps / bv
    g = min(max(roe * (1 - min(payout if payout is not None else 1, 1)), 0), G_CAP, r - 0.04)
    x = roe * (1 + g)
    v, b = bv, bv
    for t in range(1, FADE + 1):
        v += (x + (r - x) * (t - 1) / FADE - r) * b / (1 + r) ** t
        b *= 1 + g
    return bv * (x - g) / (r - g), v


def derive(rows: list[dict], quarters: dict[str, float], ttm: float | None, oneoff: dict | None, values: dict, sector: str,
           r: float, today: date, probs: list[str]) -> dict:
    """rows = scstrade results announcements, quarters = {'2027 Q1': EPS} already checked."""
    from .myportfolio import _div_pct
    face = float(values.get("facevalue") or 10.0)
    rows = sorted((x for x in rows if x.get("date")), key=lambda x: x["date"])
    seen, got = set(), []
    for x in reversed(rows):                       # one row per period, newest first
        k = (x.get("bm_quarter_number"), x.get("bm_year"))
        if k in seen:
            continue
        seen.add(k)
        got.append(x)
    adj, dps = 1.0, []
    for x in got[:8]:                              # a bonus issue makes the older dividends smaller per share
        dps.append((_div_pct(x.get("bm_dividend")) or 0) / 100 * face / adj)
        if b := _div_pct(x.get("bm_bonus")):
            adj *= 1 + b / 100
    ks = sorted(quarters)
    ly = lambda k: quarters.get(f"{int(k[:4]) - 1}{k[4:]}")
    q0, q1 = (quarters[ks[-1]], ly(ks[-1])) if ks else (None, None)
    low = [quarters[k] < ly(k) if ly(k) is not None else False for k in ks[-2:]]
    eps = ttm
    if ttm is not None and oneoff and not oneoff.get("latest"):
        eps = ttm - oneoff["eps"] + oneoff["typical"]
    paid = [x["date"].date() for x in rows if _div_pct(x.get("bm_dividend"))]
    pr = values.get("pr")
    fv = fair(values.get("bv"), eps, pr / 100 if pr is not None else None, r)
    return {"dps": round(sum(dps[:4]), 4), "dps_prev": round(sum(dps[4:8]), 4), "ttm": ttm, "eps": eps, "q0": q0, "q1": q1, "lab": ks[-1] if ks else None,
            "nq1": quarters.get(ks[-4]) if len(ks) >= 4 else None, "down2": len(low) == 2 and all(low),
            "no_div": not paid or (today - paid[-1]).days > 380,       # yearly payers announce a few days earlier or later
            "power": "POWER GENERATION" in (sector or "").upper(), "bv": values.get("bv"), "stay": fv[0] if fv else None, "fade": fv[1] if fv else None,
            "face": face, "vol": values.get("avgvol"), "c": values.get("price"), "probs": probs[:3], "d": f"{today:%Y-%m-%d}"}


def due_amount(tgt: float, parts: int, start: date, today: date) -> float:
    """Rupees that should have been bought by today when one part is bought a month."""
    if today < start:
        return 0.0
    n = (today.year - start.year) * 12 + today.month - start.month + (0 if today.day < min(start.day, monthrange(today.year, today.month)[1]) else 1)
    return tgt * min(max(n, 1), parts) / parts


# ---------------------------------------------------------------- reading the companies
def fetch(syms: list[str], cfg: dict, sbp: dict | None, today: date) -> dict[str, dict]:
    from concurrent.futures import ThreadPoolExecutor

    from . import fairvalue, underdog
    from .sources import scs, scs_deep
    r = fairvalue.coe(cfg, fairvalue.risk_free(sbp))

    def one(s: str):
        try:
            sn = scs_deep.snapshot(s)
            if not sn:
                return s, None
            v = underdog.verify(s, sn, sn["values"].get("price"), r)
            vals = {**sn["values"], "bv": v.get("bv_now") or sn["values"].get("bv")}
            return s, derive(scs.results_history(s), v["all_quarters"], v["ttm"], (v["fv"] or {}).get("oneoff"), vals, sn.get("sector") or "", r, today, v["problems"])
        except Exception as e:  # noqa: BLE001
            log.warning("long plan: a company could not be read (%s)", type(e).__name__)
            return s, None
    with ThreadPoolExecutor(max_workers=2) as ex:
        return {s: f for s, f in ex.map(one, syms) if f}


def _once(st: dict, key: str, now: datetime, days: float = 9999) -> bool:
    """True the first time (or again after `days`)."""
    sent = st.setdefault("sent", {})
    if now.timestamp() - sent.get(key, 0) < days * 86400 - 3600:
        return False
    sent[key] = now.timestamp()
    if len(sent) > 600:
        for k in sorted(sent, key=sent.get)[:200]:
            del sent[k]
    return True


def _facts_age(st: dict, s: str, today: date) -> int:
    f = (st.get("facts") or {}).get(s)
    return (today - _d(f["d"])).days if f else 999


def compare(s: str, it: dict, old: dict | None, new: dict, filer: bool, first: bool = False) -> list[str]:
    """What changed for one company since the last reading. Pure (self-tested)."""
    out = []
    lim = limit(new, filer)
    if old:
        o = {k: ok for k, ok, _ in checks(old)}
        for k, ok, txt in checks(new):
            if ok != o.get(k):
                out.append(f"{'now PASSES' if ok else 'now FAILS'}: {txt}" + ("" if ok else ". Do not buy more until it passes again"))
        ol = limit(old, filer)
        if ol and abs(lim / ol - 1) > 0.01:
            out.append(f"buying price is now Rs {lim:,.2f} (was Rs {ol:,.2f}), because the yearly dividend went from Rs {old['dps']:,.2f} to Rs {new['dps']:,.2f}")
    return out


def evening(now: datetime, state, cfg: dict, get=None) -> str | None:
    """Once a day after the close (and right after /lp): read every company again, tell him what changed, repeat a sell
    warning every 3 days while the shares are still held."""
    st = on(state, cfg)
    if not st:
        return None
    syms, dy = sorted(st["items"]), f"{now:%Y-%m-%d}"
    first = bool(st.get("refresh"))
    due = now.weekday() < 5 and in_window(now, "18:05", "23:00") and st.get("read") != dy
    if not (first or due) or now.timestamp() - st.get("try_at", 0) < 1500:
        return None
    st["try_at"] = now.timestamp()
    new = (get or fetch)(syms, cfg, (state.data.get("snap") or {}).get("sbp"), now.date())
    if not new:
        return None
    st.pop("refresh", None)
    if due and len(new) == len(syms):
        st["read"] = dy
    old, lines = st.setdefault("facts", {}), []
    for s in syms:
        f = new.get(s)
        if not f:
            continue
        ch = compare(s, st["items"][s], old.get(s), f, st["filer"])
        old[s] = f
        if ch:
            lines.append(f"<b>{esc(s)}</b>: " + esc("; ".join(ch)) + ".")
        lines += sell_lines(st, s, f, now)
    for s in list(old):
        if s not in st["items"]:
            del old[s]
    if first:
        return "<b>Long plan: prices and checks</b>\n\n" + "\n\n".join(card(st, s, None) for s in syms if s in old) + ("\n\n" + "\n".join(lines) if lines else "") + "\n" + FOOT
    return "<b>Long plan: something changed</b>\n\n" + "\n\n".join(lines) + "\n" + FOOT if lines else None


def sell_lines(st: dict, s: str, f: dict, now: datetime) -> list[str]:
    q = st["items"][s].get("qty")
    fl = sell_flags(f)
    if not q or not fl or not _once(st, f"sell:{s}:{len(fl)}:{fl[0][:12]}", now, 3):
        return []
    return [f"<b>SELL {esc(s)}: all {q:,.0f} shares</b> at the next open. Reason: {esc('; '.join(fl))}. Then send /lpsell {esc(s)} {q:.0f} @ price. "
            "Keep the money in the money market fund until another share passes."]


def card(st: dict, s: str, price: float | None) -> str:
    """One share in full."""
    it, f = st["items"][s], st["facts"][s]
    p = price or f.get("c")
    lim, L = limit(f, st["filer"]), []
    ok_px = bool(p and p <= lim)
    n = sum(ok for _, ok, _ in checks(f)) + ok_px
    L.append(f"<b>{esc(s)}</b> Rs {p:,.2f}: {n} of 4 checks" + ("" if n < 4 else ", can be bought"))
    L.append(f"Buy up to <b>Rs {lim:,.2f}</b>" + (f" ({lim / p - 1:+.1%} from here)" if p else "") + f"; yield after tax {net_yield(f, p, st['filer']):.1%}")
    for _, ok, t in checks(f):
        if not ok:
            L.append("Fails: " + esc(t))
    if not all(ok for _, ok, _ in checks(f)) and (nd := needed(f)) and nd < 5 * abs(f.get("q0") or nd):
        L.append(f"Passes if the next quarter's profit is above Rs {nd:,.2f} a share and the dividend is not cut")
    if f.get("stay"):
        L.append(f"Fair value Rs {f['stay']:,.0f} if returns stay, Rs {f['fade']:,.0f} if they fade")
    if f.get("probs"):
        L.append("Data check: " + esc("; ".join(f["probs"])) + ". Do not buy until this is cleared")
    if it.get("qty"):
        L.append(f"You hold {it['qty']:,.0f} at Rs {it['cost'] / it['qty']:,.2f}" + (f", now {p / (it['cost'] / it['qty']) - 1:+.1%}" if p else ""))
    if it["tgt"] - it["cost"] > 0.03 * it["tgt"] and not it.get("sold"):
        L.append(f"Still to buy: Rs {it['tgt'] - it['cost']:,.0f}")
    return "\n".join(L)


# ---------------------------------------------------------------- during the session
def buy_events(st: dict, px: dict[str, float], now: datetime) -> list[tuple[str, float, str]]:
    """[(key, repeat days, text)] at these live prices. Pure (self-tested)."""
    out, today, start = [], now.date(), _d(st["start"])
    for s, it in sorted(st["items"].items()):
        f, p = (st.get("facts") or {}).get(s), px.get(s)
        if not f or not p or it.get("sold") or sell_flags(f):
            continue
        want = due_amount(it["tgt"], it["parts"], start, today) - it["cost"]
        if want < 0.05 * it["tgt"] / it["parts"]:
            continue
        if not passes(f):
            if it["parts"] > 1:
                why = "; ".join(t for _, ok, t in checks(f) if not ok) or "; ".join(f.get("probs") or [])
                out.append((f"hold:{s}", 7, f"<b>{esc(s)}</b>: this month's part is due, but do NOT buy: {esc(why)}. Keep the money in the money market fund."))
            continue
        if _facts_age(st, s, today) > 5:
            out.append((f"old:{s}", 2, f"<b>{esc(s)}</b>: a buy may be due, but my company figures are over 5 days old. Wait until I have read them again."))
            continue
        lim, y = limit(f, st["filer"]), net_yield(f, p, st["filer"])
        if p <= lim:
            n = int(want / p)
            if n < 1:
                continue
            t = (f"<b>BUY {esc(s)}: about {n:,} shares</b> (Rs {n * p:,.0f})\nNow Rs {p:,.2f}. Place a limit order, never above Rs {lim:,.2f}. "
                 f"Yield after tax {y:.1%}; all 4 checks pass.")
            if f.get("stay"):
                t += f" Fair value Rs {f['stay']:,.0f} (returns stay) / Rs {f['fade']:,.0f} (fade)."
            if f.get("vol") and n > 0.10 * f["vol"]:
                t += f"\nFew shares trade: buy at most about {max(1, int(0.10 * f['vol'])):,} a day, over several days."
            out.append((f"buy:{s}", 1, t + f"\nAfter buying: /lpbuy {esc(s)} {n} @ price"))
        elif p <= lim * (1 + NEAR):
            out.append((f"near:{s}", 10, f"<b>{esc(s)}</b> is {p / lim - 1:.1%} above its buying price (Rs {p:,.2f}, buy at Rs {lim:,.2f} or less). Get Rs {want:,.0f} ready: "
                        "money from a money market fund takes a day or two. You can also leave a limit order at that price."))
        elif it["parts"] > 1:
            out.append((f"high:{s}", 7, f"<b>{esc(s)}</b>: this month's part is due, but Rs {p:,.2f} is above the buying price of Rs {lim:,.2f}. Wait; I tell you when it is there."))
    return out


def check(now: datetime, state, cfg: dict, view: list[dict] | None) -> str | None:
    st = on(state, cfg)
    if not st or not st.get("facts") or not view or now.weekday() > 4 or not in_window(now, "09:40", "15:25"):
        return None
    from . import watchers
    if not watchers.trading_started(now, view) or watchers.view_session(view, state, now) != "today":
        return None
    from .levelwatch import live_prices
    px, _ = live_prices(view, set(st["items"]))
    lines = [t for k, d, t in buy_events(st, px, now) if _once(st, k, now, d)]
    st["px"] = {s: px[s] for s in st["items"] if px.get(s)} or st.get("px")
    return "<b>Long plan: buying</b>\n\n" + "\n\n".join(lines) + "\n" + FOOT if lines else None


def results(now: datetime, state, cfg: dict, rows: list[dict] | None, get=None) -> str | None:
    """A plan company reported: read it again at once and run all the rules."""
    st = on(state, cfg)
    if not st or not rows:
        return None
    done, out = st.setdefault("res", {}), []
    for r in rows:
        s = (r.get("company_code") or "").strip()
        if s not in st["items"] or not r.get("date") or r["date"] < now - timedelta(days=3):
            continue
        k = f"{s}:{r.get('bm_year')}:{r.get('bm_quarter_number')}"
        t0 = done.get(k)
        if t0 and (t0 < 0 or now.timestamp() - st.get("res_at", 0) < 900):
            continue
        done.setdefault(k, now.timestamp())
        st["res_at"] = now.timestamp()
        old = (st.get("facts") or {}).get(s)
        f = (get or fetch)([s], cfg, (state.data.get("snap") or {}).get("sbp"), now.date()).get(s)
        fresh = f and (not old or f["lab"] != old.get("lab"))
        if not fresh and now.timestamp() - done[k] < 4 * 3600:
            continue                                  # the figures can lag the notice; try again in 15 minutes
        done[k] = -now.timestamp()
        div = (r.get("bm_dividend") or "").strip()
        L = [f"<b>{esc(s)} reported</b>: profit Rs {esc(str(r.get('bm_eps_quarter') or '?'))} a share for the quarter" + (f", dividend {esc(div)} of face value" if div else ", no dividend this time")]
        if f:
            ch = compare(s, st["items"][s], old, f, st["filer"])
            st.setdefault("facts", {})[s] = f
            L += [esc(x[0].upper() + x[1:]) + "." for x in ch] or ["Nothing changes in the plan."]
            L.append(card(st, s, (st.get("px") or {}).get(s)))
            L += sell_lines(st, s, f, now)
        out.append("\n".join(L))
    st["res"] = {k: v for k, v in done.items() if abs(v) > now.timestamp() - 40 * 86400}
    return "<b>Long plan: results</b>\n\n" + "\n\n".join(out) + "\n" + FOOT if out else None


class _View:
    """The bot's state with the plan's shares in place of /myportfolio, so the same watchers can serve both lists."""

    def __new__(cls, state, st: dict):
        v = copy.copy(state)
        pos = {s: {"qty": i.get("qty") or 0, "px": (i["cost"] / i["qty"]) if i.get("qty") else None} for s, i in st["items"].items()}
        v.data = {**state.data, "my_pos": pos, "my_watch": st.setdefault("w", {}), "hold_watch": st.setdefault("hw", {})}
        return v


def _own(msg: str | None) -> str | None:
    if not msg:
        return None
    for a, b in (("Your companies: new announcement", "Long plan: new announcement"), ("Your holdings: sharp move", "Long plan: sharp move"),
                 ("Your holdings: fresh negative news", "Long plan: fresh negative news"),
                 ("Your levels still decide, not this move.", "In this plan a price move alone is no reason to buy or sell."), (FOOT_MW, FOOT)):
        msg = msg.replace(a, b)
    return msg


FOOT_MW = "\n<i>Private. Information only, not investment advice.</i>"


def companies(now: datetime, state, cfg: dict, view: list[dict] | None) -> list[str]:
    """Announcements, sharp moves and bad news of the plan's companies (a company that is also in /myportfolio is
    announced there already; its moves and news are not repeated either)."""
    st = on(state, cfg)
    if not st:
        return []
    from . import holdwatch, mywatch
    mine = set(state.data.get("my_pos") or {})
    v = _View(state, st)
    v.data["my_pos"] = {s: p for s, p in v.data["my_pos"].items() if s not in mine}
    if not v.data["my_pos"]:
        return []
    st["hw"]["morning"] = f"{now:%Y-%m-%d}"          # no second morning summary: the dates message and Friday report do that
    out = [mywatch.filings(now, v, cfg), mywatch.moves(now, v, cfg, view)]
    if now.weekday() < 5:
        first = "last" not in st["hw"]
        m = holdwatch.check(now, v, cfg)
        out.append(None if first else m)             # the first look only notes what is already known
    return [_own(m) for m in out if m]


# ---------------------------------------------------------------- dates
def _trading(d: date) -> bool:
    from .myportfolio import _trading_day
    return _trading_day(d)


def best_share(st: dict) -> str | None:
    """Where a dividend goes: the highest-yielding share that passes everything and is under 15% of the plan."""
    tot, got = total(st), []
    for s, it in st["items"].items():
        f = (st.get("facts") or {}).get(s)
        p = (st.get("px") or {}).get(s) or (f or {}).get("c")
        if f and p and passes(f) and p <= limit(f, st["filer"]) and not sell_flags(f) and it.get("qty", 0) * p < CAP * tot:
            got.append((net_yield(f, p, st["filer"]), s))
    return max(got)[1] if got else None


def reinvest_line(st: dict) -> str:
    b = best_share(st)
    return f" Reinvest it in {esc(b)}, the highest-yielding share that passes today." if b else " No share passes today: put it in the next T-bill auction."


def date_events(st: dict, now: datetime, auctions: list, meetings: list[dict], closures: list[dict], mpc: list[str], month_end: bool) -> list[tuple[str, str]]:
    """[(key, text)] for today. Pure (self-tested)."""
    from .myportfolio import _div_pct
    out, today = [], now.date()
    tm = today + timedelta(days=1)
    while not _trading(tm):
        tm += timedelta(days=1)
    # monthly parts
    start = _d(st["start"])
    parts = max([i["parts"] for i in st["items"].values()] + [(st.get("gold") or {}).get("parts", 1)])
    for n in range(parts):
        y, m = start.year + (start.month - 1 + n) // 12, (start.month - 1 + n) % 12 + 1
        d = date(y, m, min(start.day, monthrange(y, m)[1]))
        while not _trading(d):
            d += timedelta(days=1)
        if today in (d, d - timedelta(days=1)) or (today < d <= tm):
            L = [f"{esc(s)} Rs {i['tgt'] / i['parts']:,.0f}" for s, i in sorted(st["items"].items()) if i["parts"] > n and i["parts"] > 1 and i["cost"] < i["tgt"] * (n + 1) / i["parts"] * 0.97]
            g = st.get("gold") or {}
            if g and g["parts"] > n and g.get("spent", 0) < g["tgt"] * (n + 1) / g["parts"] * 0.97:
                L.append(f"gold Rs {g['tgt'] / g['parts']:,.0f}")
            if L:
                out.append((f"part:{n}:{d == today}", f"<b>Buying day {n + 1} of {parts} is {'TODAY' if d == today else f'{d:%a %d %b}'}</b>: " + ", ".join(L)
                            + ". I check each share in the session and send the number of shares."))
    # T-bills
    placed = {}
    for b in st.get("bills") or []:
        placed[b["tenor"]] = placed.get(b["tenor"], 0) + b["amt"]
    left = {t: a - placed.get(t, 0) for t, a in (st.get("tb") or {}).items() if a - placed.get(t, 0) >= 5000}
    for d, lab in auctions:
        if "T-bill" not in lab:
            continue
        if today == d or today < d <= tm:
            due = [b for b in st.get("bills") or [] if d <= _d(b["due"]) <= d + timedelta(days=2)]
            if left or due:
                w = ", ".join(f"{t} Rs {a:,.0f}" for t, a in left.items())
                out.append((f"tb:{d}:{today == d}", f"<b>T-bill auction {'TODAY' if today == d else f'on {d:%a %d %b}'}</b>. " + (f"Bid: {w}. " if w else "") +
                            "On InvestPak choose the NON-COMPETITIVE bid (you get the average rate) and place it in the morning; the money must be in the linked bank account. "
                            "Then send /lpbuy TBILL 6M amount."))
    for b in st.get("bills") or []:
        n = (_d(b["due"]) - today).days
        for mark, word in ((7, "in a week"), (1, "tomorrow"), (0, "TODAY")):
            if n == mark or (mark == 0 and -5 <= n < 0) or (mark == 7 and 2 <= n < 7):
                out.append((f"mat:{b['tenor']}:{b['due']}:{b['amt']:.0f}:{mark}", f"<b>{b['tenor']} T-bill of Rs {b['amt']:,.0f} matures {word if n >= 0 else 'now'}</b> ({_d(b['due']):%a %d %b}). "
                            "First use: a plan share that passes and is still short of its amount. Otherwise bid again in the next auction. Then send "
                            f"/lpsell TBILL {b['tenor']}."))
                break
    # dividends
    held = {s: i for s, i in st["items"].items() if i.get("qty")}
    for r in closures:
        s, d, pct = r.get("company_code"), r.get("date"), _div_pct(r.get("bm_dividend"))
        if s not in st["items"] or not d or not pct:
            continue
        d, f = d.date(), (st.get("facts") or {}).get(s) or {}
        rs = pct / 100 * float(f.get("face") or r.get("face") or 10)
        last = d - timedelta(days=1)
        while not _trading(last):
            last -= timedelta(days=1)
        if 0 < (d - today).days <= 7:
            q = (held.get(s) or {}).get("qty") or 0
            st.setdefault("exd", {})[f"{s}:{d}"] = [q, rs]
            t = f"<b>{esc(s)}</b>: dividend Rs {rs:,.2f} a share, ex-date {d:%a %d %b}. "
            t += f"You get about Rs {q * rs * (1 - tax(f, st['filer'])):,.0f} after tax on {q:,.0f} shares; keep them. " if q else ""
            out.append((f"ex:{s}:{d}", t + f"To receive it, shares must be bought by {last:%a %d %b}."))
    for k, (q, rs) in (st.get("exd") or {}).items():
        s, d = k.split(":")
        if q and 25 <= (today - _d(d)).days <= 40 and s in st["items"]:
            f = (st.get("facts") or {}).get(s) or {}
            out.append((f"paid:{k}", f"<b>{esc(s)}</b>: the dividend of about Rs {q * rs * (1 - tax(f, st['filer'])):,.0f} should be in the bank account by now. Check it, send /lpdiv {esc(s)} amount."
                        + reinvest_line(st) + " Not there? Ask the broker whether the bank account number (IBAN) is registered with CDC."))
    for r in meetings:
        s, d = r.get("company_code"), r.get("date")
        if s in st["items"] and d and 0 <= (d.date() - today).days <= 3:
            f = (st.get("facts") or {}).get(s) or {}
            nd = needed(f)
            out.append((f"bm:{s}:{d.date()}", f"<b>{esc(s)}</b>: board meeting {d:%a %d %b}, results and dividend expected." +
                        (f" To pass, the quarter's profit must be Rs {nd:,.2f} a share or more, with no dividend cut." if nd else "")))
    # State Bank, review, gold, tax
    for x in mpc:
        if today < _d(x) <= tm:
            out.append((f"mpc:{x}", f"State Bank rate decision on {_d(x):%a %d %b}. Rates cut soon: longer T-bills are better. Rates raised: stay in 3 to 6 months. No change to the shares."))
    if month_end and today.month in (3, 6, 9, 12):
        out.append((f"review:{today:%Y-%m}", "<b>Quarterly review today.</b> Send /lp: buy what passes and is short of its amount, sell what has a SELL line, cut back a share over 22.5%. "
                    "If there is none of these, change nothing."))
    if today.month == 1 and today.day <= 10 and (st.get("gold") or {}).get("spent") and today.year > start.year:
        out.append((f"gold:{today.year}", "<b>Yearly gold reset.</b> Bring gold back to the share of the plan it started with: buy what is missing or sell what is over. Do nothing if the difference is under 2% of the plan."))
    if (today.month, today.day) >= (9, 1) and today.month == 9:
        k = 2 if today.day >= 23 else 1
        out.append((f"tax:{today.year}:{k}", "<b>Income tax return is due by 30 September</b> for the account holder. Late or missing = off the active list, and dividend tax doubles."))
    return out


def dates(now: datetime, state, cfg: dict, data: dict | None = None) -> str | None:
    """Every morning from 08:45 (weekends too: a maturity can fall there); each reminder once."""
    st = on(state, cfg)
    if not st or not in_window(now, "08:45", "20:00") or now.timestamp() - st.get("dates_at", 0) < 3600:
        return None
    st["dates_at"] = now.timestamp()
    if data is None:
        from . import marketcal
        from .moneysys import month_end_session
        from .sources import scs
        snap = state.data.get("snap") or {}
        data = {"auctions": marketcal.auctions(snap.get("sbp") or {}), "mpc": (snap.get("mpc") or {}).get("dates") or [], "month_end": _trading(now.date()) and month_end_session(now.date()),
                "meetings": [], "closures": []}
        for k, fn in (("meetings", scs.board_meetings), ("closures", scs.book_closures)):
            try:
                data[k] = fn()
            except Exception:  # noqa: BLE001
                log.warning("long plan: %s not read", k)
    lines = [t for k, t in date_events(st, now, **data) if _once(st, "d:" + k, now)]
    st["exd"] = {k: v for k, v in (st.get("exd") or {}).items() if k.split(":")[1] >= f"{now - timedelta(days=60):%Y-%m-%d}"}
    return "<b>Long plan: dates</b>\n\n" + "\n\n".join(lines) + "\n" + FOOT if lines else None


# ---------------------------------------------------------------- limits and the economy
def warnings(st: dict, hist: dict, sbp: dict, now: datetime) -> list[tuple[str, float, str]]:
    """[(key, repeat days, text)]. Pure (self-tested)."""
    out, w = [], weights(st)
    for s, x in w["shares"].items():
        if x > TRIM:
            f = st["facts"].get(s) or {}
            p = (st.get("px") or {}).get(s) or f.get("c")
            n = int((x - CAP) * w["total"] / p) if p else 0
            out.append((f"trim:{s}", 5, f"<b>{esc(s)} has grown to {x:.0%} of the plan</b> (limit {TRIM:.1%}). Sell about {n:,} shares to bring it back to {CAP:.0%}, then /lpsell {esc(s)} {n} @ price."))
    res = [v for v in (hist.get("reserves") or {}).values() if v]
    if len(res) >= 4:
        top = max(res[-13:])
        if res[-1] < top * 0.90 or res[-1] < 15000:
            out.append(("reserves", 30, f"<b>State Bank reserves are ${res[-1] / 1000:,.1f} billion</b>, {1 - res[-1] / top:.0%} below their recent high. This is how the last dollar crisis began. "
                        "No panic selling: hold what passes, keep new money in short T-bills until they steady."))
    fx = [v for _, v in sorted((hist.get("usdpkr") or {}).items()) if v]
    if len(fx) >= 15 and fx[-1] > fx[-22 if len(fx) >= 22 else 0] * 1.03:
        out.append(("rupee", 30, f"<b>The dollar rose to Rs {fx[-1]:,.2f}</b>, over 3% in a month. Gold and oil shares protect you here. Keep T-bills short (3 months)."))
    pol, last = sbp.get("policy_rate"), st.get("pol")
    if pol and last and pol != last:
        out.append((f"pol:{pol}:{now:%Y-%m}", 25, f"<b>State Bank moved the rate from {last:g}% to {pol:g}%.</b> " + (
            "T-bill income falls at the next renewal, and 12 months or a 5-year bond locks today's rate." if pol < last else
            "Renew T-bills for 3 to 6 months only. Share prices often fall: buy only at the buying prices.")))
    return out


def gold_rs(state) -> float | None:
    """World gold in rupees an ounce (for the change since buying)."""
    g = ((state.data.get("g_last") or {}).get("GC=F") or {}).get("px")
    fx = [v for _, v in sorted(((state.data.get("hist") or {}).get("usdpkr") or {}).items()) if v]
    try:
        from .sources import markets
        g = (markets.last("GC=F") if hasattr(markets, "last") else None) or g
    except Exception:  # noqa: BLE001
        pass
    return g * fx[-1] if g and fx else None


def weights(st: dict) -> dict:
    """Value of every part now; money not yet used counts as cash at its planned amount."""
    val = {}
    for s, i in st["items"].items():
        p = (st.get("px") or {}).get(s) or ((st.get("facts") or {}).get(s) or {}).get("c") or 0
        val[s] = (i.get("qty") or 0) * p
    bills = sum(b["amt"] for b in st.get("bills") or [])
    gold, ref = 0.0, st.get("gold_rs")
    for _, amt, r0 in (st.get("gold") or {}).get("buys") or []:
        gold += amt * (ref / r0 if ref and r0 else 1)
    used = sum(i["cost"] for i in st["items"].values()) + bills + ((st.get("gold") or {}).get("spent") or 0)
    cash = max(0.0, total(st) - used)
    tot = sum(val.values()) + bills + gold + cash
    return {"shares": {s: v / tot for s, v in val.items() if v and tot}, "val": val, "bills": bills, "gold": gold, "cash": cash, "total": tot}


def macro(now: datetime, state, cfg: dict) -> str | None:
    st = on(state, cfg)
    if not st or not in_window(now, "09:00", "21:00") or now.timestamp() - st.get("mac_at", 0) < 3 * 3600:
        return None
    st["mac_at"] = now.timestamp()
    sbp = (state.data.get("snap") or {}).get("sbp") or {}
    st["gold_rs"] = gold_rs(state) or st.get("gold_rs")
    lines = [t for k, d, t in warnings(st, state.data.get("hist") or {}, sbp, now) if _once(st, "m:" + k, now, d)]
    if sbp.get("policy_rate"):
        st["pol"] = sbp["policy_rate"]
    return "<b>Long plan: warning</b>\n\n" + "\n\n".join(lines) + "\n" + FOOT if lines else None


# ---------------------------------------------------------------- the report
def report(now: datetime, state, cfg: dict, view: list[dict] | None = None, force: bool = False) -> str | None:
    st = on(state, cfg)
    if not st:
        return HOW if force else None
    if not force:
        if now.weekday() != 4 or not in_window(now, "17:15", "21:00") or st.get("rep") == f"{now:%Y-%m-%d}":
            return None
        st["rep"] = f"{now:%Y-%m-%d}"
    if not st.get("facts"):
        return "The company figures are being read. Send /lp again in a few minutes." if force else None
    if view:
        try:
            from .levelwatch import live_prices
            px, _ = live_prices(view, set(st["items"]))
            st["px"] = {**(st.get("px") or {}), **{s: px[s] for s in st["items"] if px.get(s)}}
        except Exception:  # noqa: BLE001
            pass
    st["gold_rs"] = gold_rs(state) or st.get("gold_rs")
    w, px = weights(st), st.get("px") or {}
    cost = sum(i["cost"] for i in st["items"].values())
    sv = sum(w["val"].values())
    inc = sum((i.get("qty") or 0) * (st["facts"].get(s) or {}).get("dps", 0) * (1 - tax(st["facts"].get(s) or {}, st["filer"])) for s, i in st["items"].items())
    yld = (((state.data.get("snap") or {}).get("sbp") or {}).get("mtb") or {}).get("yields") or {}
    inc += sum(b["amt"] * (yld.get(b["tenor"].replace("M", "-M")) or 12) / 100 * 0.85 for b in st.get("bills") or [])
    got = sum(x[2] for x in st.get("divs") or [])
    L = [f"<b>Long plan</b> · {now:%a %d %b}", f"Worth Rs {w['total']:,.0f}: shares {sv:,.0f}, T-bills {w['bills']:,.0f}, gold {w['gold']:,.0f}, waiting {w['cash']:,.0f}"]
    if cost:
        L.append(f"Shares {sv / cost - 1:+.1%} (Rs {sv - cost:+,.0f}) on Rs {cost:,.0f}" + (f"; dividends received Rs {got:,.0f}" if got else ""))
    if inc:
        L.append(f"Income from what you hold: about Rs {inc:,.0f} a year, Rs {inc / 12:,.0f} a month, after tax")
    if not st["filer"]:
        L.append("<b>Not a filer yet</b>: buying prices below are calculated with double dividend tax")
    do = [t for _, _, t in buy_events(st, px or {s: f.get("c") for s, f in st["facts"].items()}, now)] + [t for _, _, t in warnings(st, {}, {}, now)]
    for s, i in st["items"].items():
        fl = sell_flags(st["facts"].get(s) or {})
        if i.get("qty") and fl:
            do.append(f"<b>SELL {esc(s)}</b>: {esc('; '.join(fl))}")
    L += ["", "<b>What to do</b>"] + (do or ["Nothing. You get a message the moment something is due."])
    L += [""] + [card(st, s, px.get(s)) + "\n" for s in sorted(st["items"], key=lambda s: -st["items"][s]["tgt"]) if s in st["facts"]]
    if st.get("bills"):
        L.append("<b>T-bills</b>: " + "; ".join(f"{b['tenor']} Rs {b['amt']:,.0f} until {_d(b['due']):%d %b %Y}" for b in sorted(st["bills"], key=lambda b: b["due"])))
    log.info("long plan: report")
    return "\n".join(L).rstrip() + "\n" + FOOT


def run(now: datetime, state, cfg: dict, view: list[dict] | None, res_rows: list[dict] | None):
    """Everything, in the order it matters: (name, function) for the runner."""
    return (("long plan facts", lambda: evening(now, state, cfg)), ("long plan results", lambda: results(now, state, cfg, res_rows)),
            ("long plan buying", lambda: check(now, state, cfg, view)), ("long plan dates", lambda: dates(now, state, cfg)),
            ("long plan warnings", lambda: macro(now, state, cfg)), ("long plan companies", lambda: companies(now, state, cfg, view)),
            ("long plan report", lambda: report(now, state, cfg, view)))
