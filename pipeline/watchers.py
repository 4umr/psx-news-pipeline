"""Data watchers: turn changes in official numbers into instant alerts."""
from __future__ import annotations

import re
import time
from datetime import datetime, timedelta, timezone

from .common import Alert, arrow, count, esc, fmt_num, fmt_pct, in_window, link, log, now_pkt, now_utc
from .sources import scs
from .state import State
from .style import header

SBP_URL = "https://www.sbp.org.pk/"
SCS_URL = "https://www.scstrade.com/"


# ---------------------------------------------------------------- formatting
def trend(x: float | None) -> str:
    """Neutral direction marker (for inflation etc. where up/down isn't good/bad)."""
    if not x:
        return "➡️"
    return "⬆️" if x > 0 else "⬇️"


def bps(new: float | None, old: float | None) -> str:
    if new is None or old is None:
        return ""
    d = round((new - old) * 100)
    return "(unch)" if d == 0 else f"({d:+d} bps)"


def usd_bn(m: float | None) -> str:
    return "n/a" if m is None else f"${m / 1000:,.2f}bn"


def tenor_line(yields: dict, old: dict | None = None) -> str:
    parts = []
    for t, y in yields.items():
        if y is None:
            parts.append(f"{t}: rejected")
        else:
            delta = bps(y, (old or {}).get(t)) if old else ""
            parts.append(f"{t}: <b>{y:.2f}%</b> {delta}".strip())
    return "\n".join(f"  • {p}" for p in parts)


# ---------------------------------------------------------------- SBP
def _suspicious(what: str, detail: str) -> Alert:
    """A data-quality warning for the owner only — the channel never sees questionable numbers."""
    return Alert(f"🧐 <b>Data check — not posted to channel</b>\n{esc(what)}: {esc(detail)}\n"
                 "This looks like a parsing/source glitch. If it's real, it will be confirmed by the news feed.",
                 0, f"sus:{what}", admin=True)


def _sbp_sane(new: dict, old: dict) -> list[str]:
    """Return a list of problems with a freshly parsed SBP snapshot (empty = looks fine)."""
    bad = []
    pr, opr = new.get("policy_rate"), old.get("policy_rate")
    if pr is not None and not (3 <= pr <= 30):
        bad.append(f"policy rate {pr}% out of range")
    if pr is not None and opr is not None and abs(pr - opr) > 5:
        bad.append(f"policy rate jump {opr}% → {pr}%")
    r, o = new.get("reserves"), old.get("reserves")
    if r and o and r.get("sbp") and o.get("sbp") and abs(r["sbp"] - o["sbp"]) > 5000:
        bad.append(f"SBP reserves jump {o['sbp']:.0f} → {r['sbp']:.0f} USD m")
    for key in ("mtb", "pib"):
        for t, y in ((new.get(key) or {}).get("yields") or {}).items():
            if y is not None and not (2 <= y <= 35):
                bad.append(f"{key.upper()} {t} yield {y}% out of range")
    return bad


def sbp_changes(new: dict, state: State) -> list[Alert]:
    if not new:
        return []
    old = state.snap("sbp") or {}
    alerts: list[Alert] = []
    problems = _sbp_sane(new, old)
    if problems:
        k = f"sus:sbp:{'|'.join(problems)}"
        if not state.flag(k):
            state.set_flag(k)
            alerts.append(_suspicious("SBP homepage numbers", "; ".join(problems)))
        return alerts  # keep the previous good snapshot
    if old:
        pr_new, pr_old = new.get("policy_rate"), old.get("policy_rate")
        if pr_new is not None and pr_old is not None and pr_new != pr_old:
            from . import street
            move = "cut" if pr_new < pr_old else "hike"
            called = street.score_mpc(state, round((pr_new - pr_old) * 100))
            alerts.append(Alert(
                header("🚨", f"SBP Policy Rate {move}", "Breaking · State Bank of Pakistan") + "\n"
                f"🏦 Policy rate: <b>{pr_old:.2f}% ➜ {pr_new:.2f}%</b> {bps(pr_new, pr_old)}\n\n"
                f"💡 The policy rate sets bank lending/deposit rates and T-bill "
                f"yields; cuts usually support equity valuations, hikes weigh on them.\n"
                f"🏭 In focus: Banks · Cement · Autos · Steel · Fertilizer\n"
                + (f"\n{called}\n" if called else "") +
                f"🔗 {link(SBP_URL, 'State Bank of Pakistan')}", 10, f"sbp:pr:{pr_new}",
                tags=["SBP", "PolicyRate", "InterestRates"],
                extra={"card": {
                    "theme": "alert", "kicker": "Breaking · SBP monetary policy",
                    "title": f"SBP {'cuts' if move == 'cut' else 'raises'} policy rate by "
                             f"{abs(round((pr_new - pr_old) * 100))} bps to {pr_new:.2f}%",
                    "stats": [("New rate", f"{pr_new:.2f}%", None), ("Previous", f"{pr_old:.2f}%", None),
                              ("Change", f"{round((pr_new - pr_old) * 100):+d} bps", pr_new - pr_old)],
                    "why": "The policy rate sets bank lending/deposit rates and T-bill yields; cuts usually "
                           "support equity valuations, hikes weigh on them.",
                    "sectors": ["Banks", "Cement", "Autos", "Steel", "Fertilizer"],
                    "source": "State Bank of Pakistan",
                    "big": {"kind": "SBP policy rate", "value": f"{pr_new:g}%",
                            "tag": f"{'Cut' if move == 'cut' else 'Raised'} by {abs(pr_new - pr_old):g}%",
                            "side": f"from {pr_old:g}%",
                            "head": f"State Bank {'cuts' if move == 'cut' else 'raises'} the policy rate",
                            "text": "Loans, deposits and T-bills follow this rate. " + (
                                "Lower rates cut company borrowing costs and make shares more attractive against T-bills."
                                if move == "cut" else
                                "Higher rates raise company borrowing costs and make T-bills more attractive against shares."),
                            "rows": [("New rate", f"{pr_new:g}%", None), ("Before", f"{pr_old:g}%", None),
                                     ("Sectors that feel it most", "Banks, cement, autos, steel", None)]}}}))
            from . import eventstats   # second card: what PSX did after past cuts / hikes (2008-2026)
            from .common import load_config
            if h := eventstats.rate_alert(load_config(), move, pr_old, pr_new, old, now_pkt()):
                alerts.append(h)

        r_new, r_old = new.get("reserves"), old.get("reserves")
        if r_new and r_new.get("sbp"):
            record_hist(state, "reserves", r_new["as_on"], r_new["sbp"])
        if (u := new.get("usdpkr")) and u.get("m2m"):
            record_hist(state, "usdpkr", f"{now_pkt():%Y-%m-%d}", u["m2m"], keep=60)
        if r_new and r_old and r_new.get("as_on") != r_old.get("as_on"):
            d_sbp = (r_new["sbp"] or 0) - (r_old["sbp"] or 0)
            d_tot = (r_new["total"] or 0) - (r_old["total"] or 0)
            alerts.append(Alert(
                header("💵", "SBP Forex Reserves", f"Weekly update · as on {r_new['as_on']}") + "\n"
                f"{arrow(d_sbp)} SBP reserves: <b>{usd_bn(r_new['sbp'])}</b> ({d_sbp:+,.0f}m WoW)\n"
                f"{arrow(d_tot)} Total liquid: <b>{usd_bn(r_new['total'])}</b> ({d_tot:+,.0f}m WoW)\n"
                f"▫️ Commercial banks: {usd_bn(r_new['banks'])}\n\n"
                f"💡 Rising reserves support the rupee and investor confidence; "
                f"falling reserves add external pressure.\n"
                f"🔗 {link(SBP_URL, 'State Bank of Pakistan')}", 9, f"sbp:res:{r_new['as_on']}",
                tags=["Reserves", "SBP", "PKR"],
                extra={"card": {
                    "theme": "economy", "kicker": "SBP forex reserves · weekly",
                    "title": f"SBP reserves {'rise' if d_sbp > 0 else 'fall'} ${abs(d_sbp):,.0f}m to "
                             f"{usd_bn(r_new['sbp'])} (as on {r_new['as_on']})",
                    "stats": [("SBP reserves", usd_bn(r_new["sbp"]), None, f"{d_sbp:+,.0f}m WoW"),
                              ("Total liquid", usd_bn(r_new["total"]), None, f"{d_tot:+,.0f}m WoW"),
                              ("Commercial banks", usd_bn(r_new["banks"]), None, "")],
                    "why": "Rising reserves support the rupee and investor confidence; falling reserves add "
                           "external pressure.",
                    "sectors": ["Banks", "E&P"], "source": "State Bank of Pakistan"}}))

        for key, name in (("mtb", "T-Bill (MTB)"), ("pib", "Fixed-rate PIB")):
            n, o = new.get(key), old.get(key)
            if n and o and n.get("as_on") != o.get("as_on") and n.get("yields"):
                log.info("auction result: %s %s (previous %s)", name, n.get("as_on"), o.get("as_on"))
                state.data.setdefault("auctions", {})[f"{key}:{n.get('as_on')}"] = n.get("yields")
                alerts.append(Alert(
                    header("📜", f"{name} Auction Result", f"Auction of {n['as_on']}") + "\n"
                    f"Cut-off yields (change vs previous auction):\n{tenor_line(n['yields'], o.get('yields'))}\n"
                    f"🏦 Policy rate: {fmt_num(new.get('policy_rate'))}%\n\n"
                    f"💡 Cut-off yields show where the market expects rates "
                    f"to go — falling yields often front-run policy rate cuts.\n"
                    f"🔗 {link(SBP_URL, 'State Bank of Pakistan')}", 9, f"sbp:{key}:{n['as_on']}",
                    tags=["TBills" if key == "mtb" else "PIB", "Yields", "SBP"],
                    extra={"card": _auction_card(name, n, o, new.get("policy_rate"),
                                                 ((state.snap("cpi") or {}).get("general") or {}).get("yoy"))}))
    merged = {**old, **new}
    state.set_snap("sbp", merged)
    return alerts


def _auction_card(name: str, n: dict, o: dict, pr: float | None, cpi: float | None = None) -> dict:
    """Auction result card: the main tenors as tiles (3-M, 6-M, 12-M for T-bills), every tenor with its change,
    the policy rate, the longest tenor after 15% tax and after inflation, and what the yields say about rates."""
    ys, old = n["yields"], o.get("yields") or {}
    def bps(t):
        y = ys.get(t)
        return round((y - old[t]) * 100) if y is not None and old.get(t) is not None else None
    pick = [t for t in ("3-M", "6-M", "12-M") if ys.get(t) is not None] or [t for t, y in ys.items() if y is not None]
    stats = []
    for t in pick[:3]:
        d = bps(t)
        stats.append((f"{t} cut-off", f"{ys[t]:.2f}%", d if d else None,
                      f"{d:+d} bps vs last auction" if d is not None else "new"))
    rows = []
    for t, y in ys.items():
        d = bps(t)
        rows.append((t, "rejected / no bids accepted" if y is None else "cut-off yield",
                     "-" if y is None else f"{y:.2f}%" + (f"  ({d:+d} bps)" if d is not None else ""),
                     float(d) if d else None))
    if pr is not None:
        rows.append(("Policy", "SBP policy rate (for comparison)", f"{pr:.2f}%", None))
    long_t = [t for t, y in ys.items() if y is not None]
    if long_t:
        t = long_t[-1]
        net = ys[t] * 0.85
        rows.append((t, "after 15% tax (filer)", f"{net:.2f}%", None))
        if cpi is not None:
            rows.append((t, f"after tax and inflation (CPI {cpi:.1f}%)", f"{net - cpi:+.2f}%", 1.0 if net > cpi else -1.0))
    moves = [bps(t) for t in ys if bps(t) is not None]
    trend = ("yields fall" if sum(moves) < 0 else "yields rise" if sum(moves) > 0 else "yields steady") if moves else ""
    why = "Cut-off yields show where the market expects rates to go; falling yields often front-run policy rate cuts."
    if pr is not None and ys.get("6-M") is not None:
        s6 = round((ys["6-M"] - pr) * 100)
        read = ("the market is pricing rate cuts" if s6 <= -50 else
                "the market is pricing no cut soon, or a possible hike" if s6 >= 50 else
                "the market is broadly neutral on the next move")
        why = (f"The 6-month yield is {abs(s6)} bps {'above' if s6 >= 0 else 'below'} the {pr:g}% policy rate: "
               f"{read}. Stocks paying dividends above the after-tax T-bill yield are the ones that compete.")
    return {"theme": "fixed", "kicker": f"Fixed income · {name} auction",
            "title": f"{name} auction ({n['as_on']})" + (f": {trend}" if trend else ""),
            "stats": stats, "rows_title": "All tenors", "rows": rows,
            "why": why, "sectors": ["Banks"], "source": "State Bank of Pakistan",
            "auction": {"kind": "mtb" if "T-Bill" in name else "pib", "date": n["as_on"], "yields": ys, "old": old,
                        "policy": pr, "cpi": cpi}}


# ---------------------------------------------------------------- results
def avg_values(state: State, act: dict[str, dict], n: int = 10) -> dict[str, float]:
    """Average daily traded value (Rs) per stock: recorded volumes of the last sessions x today's price."""
    daily = state.data.get("daily", {})
    vols = [daily[d]["vol"] for d in sorted(daily) if daily[d].get("vol")][-n:]
    out = {}
    for code, r in act.items():
        px = r.get("trading_close") or 0
        past = [v.get(code, 0) for v in vols]
        if past and px:
            out[code] = sum(past) / len(past) * px
    return out


def _assess_all(rows: list[dict]) -> dict[str, dict]:
    """Results vs the same period last year for each announcement (company results history)."""
    from concurrent.futures import ThreadPoolExecutor

    from . import earnings

    def one(r):
        try:
            return earnings.assess(r.get("company_code") or "", r.get("bm_quarter_number") or "")
        except Exception as e:  # noqa: BLE001
            log.warning("results history %s failed: %s", r.get("company_code"), e)
            return None
    todo = [r for r in rows if (r.get("bm_quarter_number") or "").strip()]
    with ThreadPoolExecutor(max_workers=6) as ex:
        return {r["company_code"]: a for r, a in zip(todo, ex.map(one, todo)) if a}


RESULTS_FILING = re.compile(r"financial results|results for the (quarter|year|half|period|nine)", re.I)


def log_price(state: State, sym: str, px: float | None, kind: str) -> None:
    """Every price shown in an alert during the day is logged; after the close the reality check tests that it lies
    inside the stock's actual high-low range for the day (a price outside it can only be bad data)."""
    if px:
        lg = state.data.setdefault("price_checks", [])
        lg.append({"d": f"{now_pkt():%Y-%m-%d}", "t": f"{now_pkt():%H:%M}", "sym": sym, "px": round(float(px), 2), "kind": kind})
        state.data["price_checks"] = lg[-800:]


def reality_check(now, state: State) -> str | None:
    """Once a trading day after the close, when scstrade's all-stock table holds today's final data: every price
    posted today must lie inside that day's low-high range (0.3% leeway). Returns the message, or None."""
    if now.weekday() > 4 or now.hour < 16 or state.flag(f"reality:{now:%Y-%m-%d}"):
        return None
    act, full = scs.live_activity()
    if not full:
        return None
    state.set_flag(f"reality:{now:%Y-%m-%d}")
    day = {r["company_code"]: r for r in act if r.get("company_code")}
    today = [x for x in state.data.get("price_checks", []) if x["d"] == f"{now:%Y-%m-%d}"]
    if not today:
        return None
    bad = []
    for x in today:
        r = day.get(x["sym"]) or {}
        hi, lo = r.get("trading_high"), r.get("trading_low")
        if not hi or not lo:
            continue
        if not lo * 0.997 <= x["px"] <= hi * 1.003:
            bad.append(f"{x['sym']} {x['kind']} at {x['t']}: Rs {x['px']:,.2f} posted, but the day traded Rs {lo:,.2f} to {hi:,.2f}")
    if not bad:
        return (f"<b>Reality check</b> · {now:%d %b}\nAll {len(today)} prices posted today were inside each stock's actual "
                "trading range for the day.")
    return (f"<b>Reality check</b> · {now:%d %b}\n{len(bad)} of {len(today)} prices posted today were OUTSIDE the day's "
            "trading range (bad or stale data; worth a look):\n" + "\n".join(esc(b) for b in bad[:15]))


def corporate_results(rows: list[dict], state: State, kse100: set[str], cfg: dict | None = None) -> list[Alert]:
    from . import earnings, expectations
    cutoff = now_pkt() - timedelta(days=4)
    fresh = []
    for r in rows:
        key = f"res:{r.get('company_code')}:{r.get('bm_year')}:{r.get('bm_quarter_number')}:{r.get('bm_PDFLink')}"
        if state.seen(key):
            continue
        state.mark(key)
        if r.get("date") and r["date"] < cutoff:
            continue
        fresh.append(r)
    if not fresh:
        return []
    fresh.sort(key=lambda r: (r.get("company_code") not in kse100, r.get("company_code") or ""))
    # the bare "Results filed on PSX" card for these companies is no longer needed (psx_filings checks this)
    posted = state.data.setdefault("results_posted", {})
    for k in [k for k, t in posted.items() if t < time.time() - 3 * 86400]:
        del posted[k]
    for r in fresh[:12]:  # the card shows 12 rows
        if r.get("company_code"):
            posted[r["company_code"]] = int(time.time())
    limit = 25
    try:  # today's move: live for every stock (KSE-100 view + PSX screener while it is live; full table after close)
        act = {r["company_code"]: r for r in scs.live_activity(wide=True)[0] if r.get("company_code")}
    except Exception:  # noqa: BLE001
        act = {}
    yoy = _assess_all(fresh[:limit])

    # the price move is shown only when it can be a REACTION: the result came out during today's session. A result
    # announced after the close (or seen at night) sits next to a move that happened before anyone saw it.
    now = now_pkt()
    from .earnings import after_hours
    try:
        traded_today = view_session(scs.kse100_view_cached(), state, now) == "today"
    except Exception:  # noqa: BLE001
        traded_today = False
    in_session = {r.get("company_code") for r in fresh if traded_today and r.get("date")
                  and f"{r['date']:%Y-%m-%d}" == f"{now:%Y-%m-%d}" and not after_hours(r.get("bm_time") or "")}

    def move(code):
        if code not in in_session:
            return None
        r = act.get(code) or {}
        c, ch = r.get("trading_close"), r.get("trading_change")
        return ch / (c - ch) * 100 if c and ch is not None and c - ch else None

    lines = []
    for r in fresh[:limit]:
        code = r.get("company_code", "")
        bits = []
        a = yoy.get(code)
        if a:
            line = earnings.eps_line(a)
            bits.append(line[:1].upper() + line[1:])
        elif r.get("bm_eps_quarter"):
            eps = f"EPS {r['bm_eps_quarter']}"
            if r.get("bm_eps_cum") and r["bm_eps_cum"] != r["bm_eps_quarter"]:
                eps += f" (cum {r['bm_eps_cum']})"
            bits.append(eps)
        if r.get("bm_dividend", "").strip():
            bits.append(f"Div {esc(r['bm_dividend'].strip())}")
        if r.get("bm_bonus", "").strip():
            bits.append(f"Bonus {esc(r['bm_bonus'].strip())}")
        if r.get("bm_right_per", "").strip():
            bits.append(f"Right {esc(r['bm_right_per'].strip())}")
        if a and (vs := expectations.compare(state, code, r.get("bm_quarter_number") or "", a)):
            bits.append(esc(vs))
        if (pm := move(code)) is not None:
            bits.append(f"stock {pm:+.1f}% today")
        period = esc(r.get("bm_quarter_number") or "")
        doc = link(r["bm_PDFLink"], "filing") if r.get("bm_PDFLink") else ""
        tag = " (KSE-100)" if code in kse100 else ""
        lines.append(f"<b>{esc(code)}</b>{tag} {period}: {' · '.join(bits) or 'see filing'}" + (f" · {doc}" if doc else ""))
    more = f"\n...and {len(fresh) - limit} more" if len(fresh) > limit else ""
    has_major = any(r.get("company_code") in kse100 for r in fresh)
    text = (header("📊", "Corporate Results & Payouts", f"{count(len(fresh), 'new announcement')}") + "\n"
            "EPS in Rs, compared with the same period last year (group figures where a company reports "
            "consolidated results; earlier figures put on today's share count after splits and bonus issues)\n\n"
            + "\n".join(lines) + more +
            f"\n\n{link(SCS_URL + 'MarketStatistics/MS_Announcements.aspx', 'SCS Trade')} · filings from PSX")
    rows_, links = [], []
    for r in fresh[:12]:
        code = r.get("company_code", "")
        a = yoy.get(code)
        bits = [f"EPS {r['bm_eps_quarter']}" if r.get("bm_eps_quarter") else ""]
        if a and not pd_isna(a["eps_ly"]):
            bits = [f"EPS {a['eps']:.2f} vs {a['eps_ly']:.2f}"]
        bits += [f"Div {r['bm_dividend'].strip()}" if (r.get("bm_dividend") or "").strip() else "",
                 f"Bonus {r['bm_bonus'].strip()}" if (r.get("bm_bonus") or "").strip() else ""]
        right, sign = ("KSE-100" if code in kse100 else ""), None
        if a and a["yoy"] is not None:
            right, sign = f"{a['yoy'] * 100:+.0f}% YoY", a["yoy"]
        elif a and a["turnaround"]:
            right, sign = "Back to profit", 1
        elif a and a["to_loss"]:
            right, sign = "Loss", -1
        rows_.append((code, f"{r.get('bm_quarter_number') or ''} · " + (" · ".join(b for b in bits if b) or "see filing"),
                      right, sign))
        if r.get("bm_PDFLink"):
            links.append((code, r["bm_PDFLink"]))
    card = {"theme": "psx", "kicker": "Corporate results & payouts",
            "title": f"{count(len(fresh), 'new result / payout announcement')}",
            "rows_title": "Company · period · EPS (Rs) vs last year", "rows": rows_,
            "why": "Results and payouts move individual stocks and their sector peers. EPS: group (consolidated) "
                   "figures where the company reports them. Open the filing for details.",
            "source": "PSX filings via SCS Trade", "links": links}
    out = [Alert(text, 8 if has_major else 7, "results", tags=["Results", "Dividends", "Corporate"],
                 extra={"card": card})]
    out += _results_hits(fresh[:limit], yoy, act, state, kse100, cfg or {}, move)
    return out


def pd_isna(x) -> bool:
    return x is None or x != x


def _results_hits(rows, yoy, act, state: State, kse100: set[str], cfg: dict, move) -> list[Alert]:
    """Private: liquid companies with a big profit jump, as soon as the result is out (admin chat only).

    The tested rule (Swing Radar) also needs the stock to close 3%+ higher on the day, so this is
    an early heads-up, not the signal itself.
    """
    from . import earnings
    min_val = float((cfg.get("swing") or {}).get("min_adtv", 10e6))
    values = avg_values(state, act)
    hits = []
    for r in rows:
        code = r.get("company_code", "")
        a = yoy.get(code)
        if not a or a["cls"] not in earnings.GOOD or values.get(code, 0) < min_val:
            continue
        pm = move(code)
        if r.get("date"):   # results season mode: watch its reaction day for the tested 3% rise
            from . import season
            season.add(state, code, a, r["date"].date(), r.get("bm_time") or "")
        hits.append(f"<b>{esc(code)}</b>{' (KSE-100)' if code in kse100 else ''} {esc(a['label'])}: "
                    f"{esc(earnings.eps_line(a))}" + (f"; stock {pm:+.1f}% so far today" if pm is not None else ""))
    if not hits:
        return []
    text = ("<b>Results hit</b> (private)\n\n" + "\n".join(hits) +
            "\n\nBig profit jump vs last year in a liquid stock. The tested rule also needs a close 3%+ higher today "
            "(mid and small caps); tonight's Swing Radar confirms it.")
    return [Alert(text, 9, "resultshit", admin=True)]


def eps_yoy(code: str, r: dict) -> tuple[float, float, float | None] | None:
    """(EPS now, EPS same period last year, % change or None) from the company's PSX page.

    Annual results (FY26) compare the full-year EPS; quarterly ones (1QFY27 / Q1FY27) compare
    the quarter with the same quarter a year earlier. None when it can't be matched reliably.
    """
    per = (r.get("bm_quarter_number") or "").strip().upper().replace(" ", "")
    fy = re.match(r"FY(\d{2})$", per)
    q = re.match(r"(?:(\d)Q|Q(\d))FY(\d{2})$", per)
    if not fy and not q:
        return None
    try:
        cur = float(((r.get("bm_eps_cum") if fy else r.get("bm_eps_quarter")) or r.get("bm_eps_quarter") or "").strip())
    except ValueError:
        return None
    from .sources import psx
    page = psx.company(code) or {}
    if fy:
        prev = page.get("annual_eps", {}).get(str(2000 + int(fy.group(1)) - 1))
    else:
        n, yy = q.group(1) or q.group(2), int(q.group(3))
        prev = page.get("quarterly_eps", {}).get(f"Q{n} {2000 + yy - 1}")
    if prev is None:
        return None
    return cur, prev, ((cur / prev - 1) * 100 if prev > 0 else None)


def _fy_yoy(code: str, r: dict) -> str:
    """Full-year / quarterly EPS vs last year, as a text snippet."""
    res = eps_yoy(code, r)
    if not res:
        return ""
    cur, prev, pct = res
    if pct is not None:
        return f" · <b>{pct:+.0f}% YoY</b> (LY {prev:.2f})"
    return f" · LY {prev:.2f}"


def record_hist(state: State, series: str, key: str, value: float, keep: int = 30) -> None:
    """Small dated history (CPI by month, reserves by week) for trend charts."""
    h = state.data.setdefault("hist", {}).setdefault(series, {})
    h[key] = value
    for k in list(h)[:-keep]:
        del h[k]


# ---------------------------------------------------------------- FIPI
def fipi_block(data: dict, usdpkr: float) -> str:
    s = data["summary"]
    f, l = s.get("FIPI", {}), s.get("LIPI", {})
    out = [f"{arrow(f.get('net'))} Foreign (FIPI): <b>net {f.get('net', 0):+.2f}m USD</b> "
           f"(buy {abs(f.get('buy') or 0):.2f} / sell {abs(f.get('sell') or 0):.2f})",
           f"{arrow(l.get('net'))} Local (LIPI): <b>net {l.get('net', 0):+.2f}m USD</b>"]
    for kind, title in (("lipi", "Locals"), ("fipi", "Foreigners")):
        parts = sorted(data.get(kind, {}).items(), key=lambda kv: kv[1])
        parts = [f"{k} {v / usdpkr / 1e6:+.2f}" for k, v in parts if abs(v / usdpkr) >= 10_000]
        if parts:
            out.append(f"  {title} (USD m): " + " · ".join(parts))
    return "\n".join(out)


def fipi_sectors(day) -> str:
    """Where foreigners bought / sold, by sector (USD m)."""
    buy, sell = fipi_sector_rows(day)
    out = ["🏭 <b>Foreigners by sector (USD m)</b>"]
    if buy:
        out.append("🟢 Bought: " + " · ".join(f"{esc(n)} {v:+.2f}" for n, v in buy))
    if sell:
        out.append("🔴 Sold: " + " · ".join(f"{esc(n)} {v:+.2f}" for n, v in sell))
    return "\n".join(out) if len(out) > 1 else ""


def fipi_sector_rows(day) -> tuple[list, list]:
    """([(sector, USD m)] top foreign buys, top foreign sells)."""
    d = day.strftime("%m/%d/%Y")
    rows = [r for r in scs._post("FIPILIPI.aspx/loadfipisector", {"date1": d, "date2": d})
            if (r.get("FLTypeNew") or "").strip().upper() == "FIPI" and r.get("FLNetValueUSD") is not None
            and "all other" not in (r.get("FLSectorName") or "").lower()]
    if not rows:
        return [], []
    rows.sort(key=lambda r: r["FLNetValueUSD"])
    from .briefs import _sector_name
    name = lambda r: _sector_name(re.sub(r"\s+and\s+", " & ",  # noqa: E731
                                         re.sub(r"\s+", " ", r["FLSectorName"].replace("(mn$)", "")),
                                         flags=re.I).strip())
    buy = [(name(r), r["FLNetValueUSD"]) for r in reversed(rows[-3:]) if r["FLNetValueUSD"] > 0.005]
    sell = [(name(r), r["FLNetValueUSD"]) for r in rows[:3] if r["FLNetValueUSD"] < -0.005]
    return buy, sell


def fipi_alert(now, state: State) -> list[Alert]:
    if now.weekday() > 4 or now.hour < 16:
        return []
    key = f"fipi:{now:%Y-%m-%d}"
    if state.flag(key):
        return []
    data = scs.fipi(now)
    if not data:
        return []
    state.set_flag(key)
    state.set_snap("fipi_last", data)
    net = data["summary"].get("FIPI", {}).get("net")
    if net is not None:
        daily_rec(state, data["date"])["fipi"] = net
    rate = ((state.snap("sbp") or {}).get("usdpkr") or {}).get("m2m") or 280.0
    buy, sell = fipi_sector_rows(now)
    sectors = fipi_sectors(now) if buy or sell else ""
    text = (header("🌍", "Investor Flows · FIPI / LIPI", f"{now:%A %d %b %Y}") + "\n" + fipi_block(data, rate) +
            (f"\n\n{sectors}" if sectors else "") +
            f"\n\n💡 Sustained foreign buying or selling is a key driver of PSX direction.\n"
            f"🔗 {link(SCS_URL + 'FIPILIPI.aspx', 'SCS Trade / NCCPL')}")
    f, lp = data["summary"].get("FIPI", {}), data["summary"].get("LIPI", {})
    rows = [("Bought", n, f"{v:+.2f}m $", v) for n, v in buy] + [("Sold", n, f"{v:+.2f}m $", v) for n, v in sell]
    locals_ = sorted(((k, v / rate / 1e6) for k, v in data.get("lipi", {}).items() if abs(v / rate) >= 50_000),
                     key=lambda kv: kv[1])
    rows += [("Locals", k, f"{v:+.2f}m $", v) for k, v in (locals_[-2:][::-1] + locals_[:2])][:4]
    card = {"theme": "psx", "kicker": "Investor flows · FIPI / LIPI",
            "title": f"Foreigners net {'buyers' if (net or 0) > 0 else 'sellers'} of ${abs(net or 0):.2f}m today",
            "stats": [("Foreign (FIPI)", f"{f.get('net', 0):+.2f}m $", f.get("net")),
                      ("Local (LIPI)", f"{lp.get('net', 0):+.2f}m $", lp.get("net")),
                      ("Foreign buy / sell", f"{abs(f.get('buy') or 0):.1f} / {abs(f.get('sell') or 0):.1f}", None,
                       "USD m")],
            "rows_title": "Who bought & sold what (USD m)", "rows": rows,
            "why": "Sustained foreign buying or selling is a key driver of PSX direction.",
            "source": "NCCPL via SCS Trade"}
    return [Alert(text, 8, key, tags=["FIPI", "ForeignFlows"], extra={"card": card})]


# ---------------------------------------------------------------- KSE-100 moves
def contributors(view: list[dict], n: int = 5) -> tuple[list, list]:
    rows = [r for r in view if r.get("NetIndexPoint") is not None]
    rows.sort(key=lambda r: r["NetIndexPoint"])
    neg = [r for r in rows[:n] if r["NetIndexPoint"] < 0]
    pos = [r for r in reversed(rows[-n:]) if r["NetIndexPoint"] > 0]
    return pos, neg


def contrib_line(rows: list[dict]) -> str:
    return " · ".join(f"{esc(r['company_code'])} {r['NetIndexPoint']:+.0f}" for r in rows) or "—"


# ---------------------------------------------------------------- which session is the data about?
# Until 20 Nov 2026 the pipeline judged "is the live view about today?" by comparing it with the close it had
# recorded itself at 16:50 from scstrade's index table. That table is refreshed late (after 16:50 on 13 and
# 19 Nov), so the stored close stayed a day behind and then: the 17:15 closing card was replaced by a "PSX
# closed today" notice on a normal trading day, and the next day's opening bell, midday card, KSE-100 alerts
# and intraday chart were all skipped as if it were a holiday. Now the reference is scstrade's daily index
# HISTORY (last session before today), with our own record only as a fallback, and the close is read from the
# live view (its final value equals the official close).
_HIST: dict = {"at": 0.0, "rows": []}


def official_closes(max_age: float = 3600.0) -> list[tuple[str, float]]:
    """KSE-100 daily closes [(YYYY-MM-DD, close)] from scstrade's index history, oldest first (memo 1 hour)."""
    if _HIST["rows"] and time.time() - _HIST["at"] < max_age:
        return _HIST["rows"]
    try:
        rows = [(f"{r['date']:%Y-%m-%d}", float(r["kse_index_close"])) for r in scs.index_history(21)]
    except Exception as e:  # noqa: BLE001
        log.warning("KSE-100 history failed: %s", e)
        rows = []
    if rows:
        _HIST.update(at=time.time(), rows=rows)
    else:
        _HIST["at"] = time.time() - max_age + 300  # try again in 5 minutes, not every pass
    return _HIST["rows"]


def prev_session_close(state: State, now) -> float | None:
    """Close of the last session BEFORE today: official history first, our own record as a fallback."""
    today = f"{now:%Y-%m-%d}"
    off = [c for d, c in official_closes() if d < today]
    if off:
        return off[-1]
    own = [c for d, c in sorted((state.data.get("kse_closes") or {}).items()) if d < today]
    return own[-1] if own else None


def view_session(view: list[dict] | None, state: State, now) -> str | None:
    """Which session the live KSE-100 view shows: 'today' (it has rolled over: its previous close is the last
    session's close), 'previous' (still the last session: before ~09:15 or on a holiday), None = cannot tell."""
    if not view:
        return None
    cur, pre = view[0].get("CurrentIndex"), view[0].get("PreIndex")
    ref = prev_session_close(state, now)
    if not cur or not pre or not ref:
        return None
    if abs(pre - ref) <= 1:
        return "today"
    if abs(cur - ref) <= 1:
        return "previous"
    return None


def trading_started(now, view: list[dict] | None) -> bool:
    """Regular trading is under way. Before the open (Mon-Thu 09:30, Fri 09:15) the view shows PRE-OPEN order
    prices (19 Nov 2026 09:15: UBL 429 vs a 429.97 close while the index stood still), which once produced a
    '12 stocks moving sharply' card every morning. The index only moves once real trades happen."""
    if not view or not in_window(now, "09:15" if now.weekday() == 4 else "09:30", "23:59"):
        return False
    cur, pre = view[0].get("CurrentIndex"), view[0].get("PreIndex")
    return bool(cur and pre and abs(cur - pre) > 0.005)


def sync_closes(state: State, now) -> None:
    """Fill state['kse_closes'] from the official history (a missed or stale 16:50 reading no longer leaves a
    hole: 13 and 19 Nov 2026 were missing), and keep kse_last_close / kse_session_date on the newest session."""
    rows = official_closes()
    if not rows:
        return
    closes = state.data.setdefault("kse_closes", {})
    for d, c in rows:
        if d not in closes or abs(closes[d] - c) > 0.01:
            closes[d] = c
    state.data["kse_closes"] = dict(sorted(closes.items())[-30:])
    last_d, last_c = max(state.data["kse_closes"].items())
    if last_d >= (state.snap("kse_session_date") or ""):
        state.set_snap("kse_session_date", last_d)
        state.set_snap("kse_last_close", last_c)


def kse_moves(now, state: State, cfg: dict) -> tuple[list[Alert], list[dict]]:
    mh = cfg["market_hours"]
    if now.weekday() > 4 or not in_window(now, mh["start"], mh["end"]):
        return [], []
    view = scs.kse100_view()
    if not view:
        return [], []
    cur, pre = view[0].get("CurrentIndex"), view[0].get("PreIndex")
    if not cur or not pre:
        return [], view
    sess = view_session(view, state, now)
    if sess == "previous":
        return [], view  # data still shows the last session (before the roll-over, or a holiday)
    if sess is None and now.hour < 10:
        return [], view
    if not trading_started(now, view):
        return [], view  # pre-open: quoted prices are orders, not trades
    record_intraday(state, now, cur, pre)
    pct = (cur / pre - 1) * 100
    if abs(pct) > 12:  # PSX index halts long before this — almost certainly bad data
        k = f"sus:kse:{now:%Y-%m-%d}"
        if state.flag(k):
            return [], view
        state.set_flag(k)
        return [_suspicious("KSE-100 intraday", f"{pct:+.1f}% ({pre:,.0f} → {cur:,.0f})")], view
    hit = None
    for th in sorted(cfg["kse100_move_alerts_pct"]):
        k = f"kse:{now:%Y-%m-%d}:{'up' if pct > 0 else 'dn'}:{th}"
        if abs(pct) >= th and not state.flag(k):
            state.set_flag(k)
            hit = th
    stock_alerts = stock_moves(now, state, cfg, view)
    if hit is None:
        return stock_alerts, view
    pos, neg = contributors(view)
    icon = "🚀" if pct > 0 else "🚨"
    direction = "up" if pct > 0 else "down"
    text = (header(icon, f"KSE-100 {direction} {abs(pct):.2f}% intraday", f"Market alert · {now:%H:%M} PKT") + "\n"
            f"📈 KSE-100: <b>{cur:,.0f}</b> ({cur - pre:+,.0f} pts)\n\n"
            f"🟢 <b>Lifting:</b> {contrib_line(pos)}\n"
            f"🔴 <b>Dragging:</b> {contrib_line(neg)}\n\n"
            f"💡 Check the news feed for the trigger before reacting.\n"
            f"🔗 {link(SCS_URL + 'MarketStatistics/MS_IndexView.aspx', 'SCS Trade index view')}")
    rows = [("Lifting", r["company_code"], f"{r['NetIndexPoint']:+.0f} pts", r["NetIndexPoint"]) for r in pos] + \
           [("Dragging", r["company_code"], f"{r['NetIndexPoint']:+.0f} pts", r["NetIndexPoint"]) for r in neg]
    card = {"theme": "alert" if abs(pct) >= 3 else "psx", "kicker": f"Market alert · {now:%H:%M} PKT",
            "title": f"KSE-100 {direction} {abs(pct):.2f}% intraday",
            "stats": [("KSE-100", f"{cur:,.0f}", None), ("Points", f"{cur - pre:+,.0f}", cur - pre),
                      ("Change", f"{pct:+.2f}%", pct)],
            "rows_title": "Biggest index movers", "rows": rows,
            "why": "Check the news feed for the trigger before reacting.", "source": "PSX via SCS Trade"}
    if abs(pct) >= 2:   # a big day: the poster layout (research-note style only)
        bars = [(r["company_code"], r["NetIndexPoint"]) for r in (*pos[:3], *neg[-3:])]
        card["big"] = {"kind": f"KSE-100 at {now:%H:%M}", "value": f"{cur:,.0f}",
                       "tag": f"{'Up' if pct > 0 else 'Down'} {abs(cur - pre):,.0f} points",
                       "side": f"{abs(pct):.2f}% {'higher' if pct > 0 else 'lower'} so far",
                       "head": f"KSE-100 {'jumps' if pct > 0 else 'drops'} {abs(pct):.1f}% during the session",
                       "bars": sorted(bars, key=lambda b: -b[1]), "bars_title": "Points each stock added to or took from the index"}
    return [Alert(text, 10 if abs(pct) >= 3 else 9, f"kse:{hit}", tags=["KSE100", "MarketAlert"],
                  extra={"card": card})] + stock_alerts, view


def record_intraday(state: State, now, cur: float, pre: float) -> None:
    """KSE-100 level each run during the session -> intraday chart for midday/closing cards."""
    day = f"{now:%Y-%m-%d}"
    intra = state.data.setdefault("intraday", {})
    for d in sorted(intra)[:-3]:
        del intra[d]
    pts = intra.setdefault(day, {"prev": pre, "pts": []})
    stamp = f"{now:%H:%M}"
    if not pts["pts"] or pts["pts"][-1][0] != stamp:
        pts["pts"].append([stamp, round(cur, 2)])


def record_close(now, state: State) -> None:
    """After the session, store the KSE-100 close (holiday check, weekly change, AI context), each KSE-100
    stock's close (weekly review) and, once the all-stock table is today's, every stock's volume (history for
    the unusual-volume detector). The close comes from the LIVE index view: scstrade's index table can still
    show yesterday at 16:50 (13 and 19 Nov 2026). Nothing is marked done until the data is clearly today's."""
    if now.weekday() < 5 and 8 <= now.hour <= 23:
        sync_closes(state, now)  # hourly memo: fills days the live reading missed
    if now.weekday() > 4 or (now.hour, now.minute) < (16, 50):
        return
    day = f"{now:%Y-%m-%d}"
    view = None
    if not state.flag(f"closerec:{day}"):
        view = scs.kse100_view()
        sess = view_session(view, state, now)
        if sess is None:
            return  # cannot tell yet: try again next pass
        state.set_flag(f"closerec:{day}")
        if sess == "previous":
            log.info("no KSE-100 session today (holiday): close not recorded")
            return
        close = view[0]["CurrentIndex"]
        state.data["kse_closes"][day] = close
        state.set_snap("kse_session_date", day)  # a new session actually traded today
        state.set_snap("kse_last_close", close)
        px = {r["company_code"]: r["CurrentPrice"] for r in view if r.get("CurrentPrice")}
        if px:
            daily_rec(state, day)["px"] = px
    if state.snap("kse_session_date") != day or state.flag(f"volrec:{day}"):
        return
    view = view or scs.kse100_view_cached()
    act = scs.daily_activity()
    if not scs.activity_is_today(act, view):
        return  # the all-stock table still shows yesterday: volumes are stored once it is today's
    state.set_flag(f"volrec:{day}")
    vol = {r["company_code"]: r["trading_vol"] for r in act if r.get("trading_vol")}
    if vol:
        daily_rec(state, day)["vol"] = vol


def daily_rec(state: State, day: str) -> dict:
    """Per-session record (prices, FIPI) kept ~3 weeks for weekly reviews."""
    daily = state.data.setdefault("daily", {})
    for d in sorted(daily)[:-15]:
        del daily[d]
    return daily.setdefault(day, {})


# ---------------------------------------------------------------- stock moves
def _core_name(name: str) -> str:
    """'Lucky Cement Limited' -> 'Lucky Cement': the name as headlines usually write it ('' if too short)."""
    n = re.sub(r"\(.*?\)|\b(limited|ltd|company|co|plc|pakistan|pak)\b\.?", " ", name or "", flags=re.I)
    words = re.findall(r"[A-Za-z&-]+", n)[:2]
    core = " ".join(words)
    return core if len(words) == 2 and len(core) >= 9 else ""


def move_reasons(codes: list[str], names: dict[str, str], state: State, now) -> dict[str, str]:
    """For each stock, the public reason we can find for today's move (results, PSX filing, news), else ''."""
    from concurrent.futures import ThreadPoolExecutor

    from . import earnings
    from .sources import psx
    out = {c: "" for c in codes}
    since = now - timedelta(days=1)
    try:
        res = {r["company_code"]: r for r in scs.results()
               if r.get("company_code") in out and r.get("date") and r["date"] >= since.replace(hour=0, minute=0)}
    except Exception:  # noqa: BLE001
        res = {}
    for c, r in res.items():
        a = None
        try:
            a = earnings.assess(c, r.get("bm_quarter_number") or "")
        except Exception:  # noqa: BLE001
            pass
        out[c] = f"Results out ({(r.get('bm_quarter_number') or '').strip()}): " + (
            earnings.eps_line(a) if a else f"EPS {r.get('bm_eps_quarter') or 'see filing'}")
    todo = [c for c in codes if not out[c]]
    if todo:
        cut = f"{since:%Y-%m-%d}"
        with ThreadPoolExecutor(max_workers=6) as ex:
            pages = dict(zip(todo, ex.map(psx.company, todo)))
        for c, p in pages.items():
            fil = [f for f in (p or {}).get("filings", []) if f["date"] >= cut and not NOISE.search(f["title"])]
            if fil:
                out[c] = "PSX filing: " + fil[0]["title"][:110]
    recent = [h for h in state.data.get("headlines", []) if h.get("ts", 0) >= now.timestamp() - 24 * 3600]
    for c in [c for c in codes if not out[c]]:
        # the ticker in capitals, or the company's two-word name: single words ('Punjab') match too much
        core = _core_name(names.get(c, ""))
        pats = [re.compile(rf"\b{re.escape(c)}\b")] if len(c) >= 3 else []
        if core:
            pats.append(re.compile(rf"\b{re.escape(core)}\b", re.I))
        hit = next((h for h in recent if any(p.search(h.get("t", "")) for p in pats)), None)
        if hit:
            out[c] = f"In the news: {hit['t'][:110]}"
    return out


def stock_moves(now, state: State, cfg: dict, view: list[dict]) -> list[Alert]:
    """Big single-stock moves (KSE-100, watchlist and every liquid mid/small cap), with the reason if one is public."""
    if not view:
        return []
    big = cfg.get("big_stock_move_pct", 7.5)
    wl = {s.upper(): float(p) for s, p in (cfg.get("watchlist") or {}).items()}
    kse = {r.get("company_code") for r in view}
    quotes = {}  # code -> (price, previous close)
    names: dict[str, str] = {}
    today_ok = True  # if the wider list fails, KSE-100 moves are posted at once as before
    try:
        act = {r["company_code"]: r for r in scs.daily_activity() if r.get("company_code")}
        # the all-stock table is yesterday's until about 16:15; during the session mid/small caps come from the
        # PSX screener, used only while it agrees with the live KSE-100 view (scs.live_activity wide=True)
        today_ok = scs.activity_is_today(list(act.values()), view)
        live = act if today_ok else {r["company_code"]: r for r in scs.live_activity(view, wide=True)[0]
                                     if r.get("company_code")}
        min_val = float((cfg.get("swing") or {}).get("min_adtv", 10e6))
        for c, v in avg_values(state, act).items():
            names[c] = act[c].get("company_name") or ""
            r = live.get(c) or {}
            if v >= min_val and r.get("trading_close") and r.get("trading_change") is not None:
                quotes[c] = (r["trading_close"], r["trading_close"] - r["trading_change"])
    except Exception as e:  # noqa: BLE001  KSE-100 moves still work without the wider list
        log.warning("liquid stocks for big moves failed: %s", e)
    for r in view:
        if r.get("company_code") and r.get("CurrentPrice") and r.get("LDCP"):
            quotes[r["company_code"]] = (r["CurrentPrice"], r["LDCP"])
    if not today_ok:
        # during the session the all-stock table is yesterday's: a quote that still shows exactly yesterday's close
        # and yesterday's move comes from a source that has not rolled over yet (first minutes after the open)
        for c, (cur, ldcp) in list(quotes.items()):
            y = act.get(c) or {} if "act" in locals() else {}
            yc, ych = y.get("trading_close"), y.get("trading_change")
            if yc and ych is not None and abs(ych) > 0.006 and abs(cur - yc) < 0.006 and abs(ldcp - (yc - ych)) < 0.006:
                del quotes[c]
    hits = []
    for code, (cur, ldcp) in quotes.items():
        if not ldcp:
            continue
        pct = (cur / ldcp - 1) * 100
        th = min(big, wl.get(code, big))
        if abs(pct) < th:
            continue
        # PSX circuit: 10% or Rs1, whichever is higher; larger moves on Rs10+ stocks are bad data
        if abs(pct) > 10.5 and abs(cur - ldcp) > 1.05:
            continue
        k = f"stk:{now:%Y-%m-%d}:{code}:{'up' if pct > 0 else 'dn'}"
        if state.flag(k):
            continue
        state.set_flag(k)
        hits.append((code, pct, cur, code in wl, code in kse))
        log_price(state, code, cur, "big move")
    # Mid/small caps during the session (live from the PSX screener since 14 Nov 2026) cross the line one at a
    # time: collect them and post one card at most every `big_moves_batch_minutes`, or at 6 stocks. KSE-100 and
    # watchlist moves go at once and take the waiting ones along. After the close everything goes at once.
    if not today_ok:
        pend = state.data.setdefault("moves_pending", [])
        if pend and pend[0].get("d") != f"{now:%Y-%m-%d}":
            pend.clear()
        pend += [{"c": h[0], "t": time.time(), "d": f"{now:%Y-%m-%d}"} for h in hits if not (h[3] or h[4])]
        urgent = [h for h in hits if h[3] or h[4]]
        wait = float(cfg.get("big_moves_batch_minutes", 45)) * 60
        if urgent or len(pend) >= 6 or (pend and time.time() - pend[0]["t"] >= wait):
            got = {h[0] for h in urgent}
            for x in pend:
                q = quotes.get(x["c"])
                if q and q[1] and x["c"] not in got:
                    urgent.append((x["c"], (q[0] / q[1] - 1) * 100, q[0], False, False))
                    got.add(x["c"])
            pend.clear()
            hits = urgent
        else:
            hits = []
    if not hits:
        return []
    hits.sort(key=lambda h: (not h[4], -abs(h[1])))
    hits = hits[:12]
    try:
        why = move_reasons([h[0] for h in hits], names, state, now)
    except Exception as e:  # noqa: BLE001
        log.warning("move reasons failed: %s", e)
        why = {}
    # Pipeline 2.0 (30 Nov 2026 review: 8-10 "stocks moving sharply" cards a day, most with "no filing or news
    # found"): the channel gets a move only when a public reason was found (or a watchlist stock); the rest go to
    # the owner and show up in the opening, midday and closing cards' movers.
    out = []
    if cfg.get("big_moves_need_reason", True):
        quiet = [h for h in hits if not why.get(h[0]) and not h[3]]
        hits = [h for h in hits if why.get(h[0]) or h[3]]
        if quiet:
            out.append(Alert(header("⚡", "Big moves with no reason found (kept off the channel)", f"{now:%H:%M} PKT")
                             + "\n" + "\n".join(f"<b>{esc(c)}</b> {p:+.2f}% to Rs {cur:,.2f}"
                                                + (" (KSE-100)" if k else "") for c, p, cur, _, k in quiet),
                             6, "stocks_quiet", admin=True))
        if not hits:
            return out
    lines = []
    for code, pct, cur, mine, in_kse in hits:
        tags = ", ".join(t for t in ("KSE-100" if in_kse else "", "watchlist" if mine else "",
                                     "near circuit" if abs(pct) >= 9.5 else "") if t)
        reason = why.get(code) or "No company filing or news found so far."
        lines.append(f"<b>{esc(code)}</b> {pct:+.2f}% to Rs {cur:,.2f}" + (f" ({tags})" if tags else "")
                     + f"\n   {esc(reason)}")
    text = (header("⚡", "Big stock moves, and why", f"{now:%H:%M} PKT") + "\n" + "\n".join(lines) +
            "\n\nReasons come from PSX filings, today's results and news. When none is found, be careful with rumours.")
    card = {"theme": "psx", "kicker": f"Big stock moves · {now:%H:%M} PKT",
            "title": f"{count(len(hits), 'stock')} moving sharply",
            "rows_title": "Stock · reason found · change", "rows": [
                (code, (why.get(code) or "No filing or news found so far")[:150], f"{pct:+.2f}%", pct)
                for code, pct, cur, mine, in_kse in hits],
            "why": "Reasons come from PSX filings, today's results and news. When none is found, be careful with rumours.",
            "source": "PSX via SCS Trade, PSX filings, news"}
    return out + [Alert(text, 8, "stocks", tags=["StockAlert"], extra={"card": card})]


# ---------------------------------------------------------------- PBS: CPI / SPI with numbers
def pbs_releases(state: State) -> list[Alert]:
    from .sources import pbs

    alerts = []
    rels = []
    for rel in pbs.releases():
        t = rel["title"].lower()
        kind = "cpi" if "inflation report" in t else ("spi" if "sensitive price" in t else None)
        if kind and rel["url"]:
            rels.append((kind, rel))
    epoch = datetime.fromtimestamp(0, tz=timezone.utc)
    rels.sort(key=lambda kr: kr[1]["published"] or epoch)  # oldest -> newest
    latest = {k: r["url"] for k, r in rels}                 # newest url per kind
    for kind, rel in rels:
        url = rel["url"]
        fresh = not state.seen(url)
        is_latest = latest[kind] == url
        # the newest release not yet in our snapshot (e.g. it could not be read when it came out)
        behind = is_latest and (state.snap(kind) or {}).get("post") != url
        if not fresh and not behind:
            continue
        if not fresh and time.time() - _PBS_TRIED.get(url, 0) < 900:
            continue  # a catch-up read is tried at most every 15 minutes
        _PBS_TRIED[url] = time.time()
        state.mark(url)  # the generic news item for this release is now redundant
        recent = rel["published"] is None or (now_utc() - rel["published"]).days < 3
        if not is_latest and not (fresh and recent):
            continue
        d = pbs.cpi_details(url) if kind == "cpi" else pbs.spi_details(url)
        if not d:
            if kind == "cpi" and recent and not state.flag(f"pbsfail:{url}"):
                state.set_flag(f"pbsfail:{url}")
                alerts.append(Alert("<b>Data check</b>\nA new PBS inflation release was found but its numbers "
                                    f"could not be read (layout changed?). It will be retried.\n{esc(url)}",
                                    0, f"pbsfail:{url}", admin=True))
            continue
        d["post"] = url
        if kind == "cpi":
            old = (state.snap("cpi") or {}).get("general") or {}
            if not _cpi_consistent(old, d["general"]):
                if not state.flag(f"pbsodd:{url}"):
                    state.set_flag(f"pbsodd:{url}")
                    alerts.append(Alert(
                        "<b>Data check, not posted to channel</b>\nPBS CPI: the new release says last month was "
                        f"{d['general']['prev_yoy']:.1f}% but we recorded {old.get('yoy')}% for "
                        f"{old.get('month')}. Please check the release.\n{esc(url)}", 0, f"pbsodd:{url}", admin=True))
                continue
        if is_latest:
            state.set_snap(kind, d)
            if kind == "cpi":
                _record_cpi(state, d["general"])
        if kind == "cpi":
            posted = state.flag(f"cpi_post:{d['general']['month']}")
            if recent and not posted:
                state.set_flag(f"cpi_post:{d['general']['month']}")
                alerts.append(_cpi_alert(d, url, state))
            elif not recent and not posted:
                state.set_flag(f"cpi_post:{d['general']['month']}")
                from . import street
                called = street.score_cpi(state, d["general"]["yoy"], published=rel["published"])
                alerts.append(Alert(
                    f"<b>Caught up</b>\nPBS CPI for {esc(d['general']['month'])} ({d['general']['yoy']:.1f}%, "
                    f"previous {d['general']['prev_yoy']:.1f}%) was read late, so it updated the data the system "
                    "uses (real rate, AI context, briefs) but was NOT posted to the channel as news."
                    + (f"\n\n{called}" if called else ""), 0, f"cpilate:{url}", admin=True))
            continue
        if not (fresh and recent):
            continue
        if True:  # weekly SPI
            alerts.append(Alert(
                    header("🛒", "Weekly SPI (Sensitive Price Indicator)", f"Week ended {d['week']} · PBS") + "\n"
                    f"{trend(d['wow'])} SPI: <b>{d['index']:.2f}</b> ({d['wow']:+.2f}% WoW)\n\n"
                    f"💡 SPI tracks weekly prices of essential items — an early "
                    f"signal for monthly CPI and the SBP's rate path.\n"
                    f"🔗 {link(url, 'Pakistan Bureau of Statistics')}", 8, f"spi:{d['week']}",
                    tags=["SPI", "Inflation"],
                    extra={"card": {"theme": "economy", "kicker": "Inflation · weekly SPI",
                                    "title": f"Weekly SPI {'up' if d['wow'] > 0 else 'down'} {abs(d['wow']):.2f}% "
                                             f"(week ended {d['week']})",
                                    "stats": [("SPI index", f"{d['index']:.2f}", None),
                                              ("Week on week", f"{d['wow']:+.2f}%", None)],
                                    "why": "SPI tracks weekly prices of essential items — an early signal for "
                                           "monthly CPI and the SBP's rate path.",
                                    "source": "Pakistan Bureau of Statistics"}}))
    return alerts


_PBS_TRIED: dict = {}   # release url -> time of the last catch-up read in this job


def _cpi_consistent(old: dict, new: dict) -> bool:
    """The new release's 'previous month' must equal what we recorded for that month (PBS rarely revises)."""
    try:
        cur = datetime.strptime(new["month"], "%B %Y")
        was = datetime.strptime(old["month"], "%B %Y")
    except (KeyError, ValueError):
        return True
    prev = (cur.replace(day=1) - timedelta(days=1))
    if (was.year, was.month) != (prev.year, prev.month):
        return True  # nothing to compare with (gap or same month)
    return abs(float(old["yoy"]) - float(new["prev_yoy"])) <= 0.15


def _record_cpi(state: State, g: dict) -> None:
    try:
        cur = datetime.strptime(g["month"], "%B %Y")
    except ValueError:
        return
    prev = (cur.replace(day=1) - timedelta(days=1)).strftime("%Y-%m")
    h = state.data.get("hist", {}).get("cpi", {})
    if prev not in h and g.get("prev_yoy") is not None:
        record_hist(state, "cpi", prev, g["prev_yoy"])
    record_hist(state, "cpi", cur.strftime("%Y-%m"), g["yoy"])
    state.data["hist"]["cpi"] = dict(sorted(state.data["hist"]["cpi"].items()))


def _cpi_alert(d: dict, url: str, state: State) -> Alert:
    g = d["general"]
    lines = [header("📈", f"CPI Inflation · {g['month']}", "Official release · Pakistan Bureau of Statistics"),
             f"{trend(g['yoy'] - g['prev_yoy'])} National CPI: <b>{g['yoy']:.1f}% YoY</b> "
             f"(previous month {g['prev_yoy']:.1f}%) · MoM {g['mom']:+.1f}%"]
    for k in ("urban", "rural"):
        if v := d.get(k):
            lines.append(f"▫️ {k.title()}: {v['yoy']:.1f}% YoY (prev {v['prev_yoy']:.1f}%)")
    if d.get("spi_yoy") is not None:
        lines.append(f"▫️ SPI: {d['spi_yoy']:.1f}% YoY · WPI: {d.get('wpi_yoy', 0):.1f}% YoY")
    pr = (state.snap("sbp") or {}).get("policy_rate")
    if pr is not None:
        real = pr - g["yoy"]
        lines.append(f"🏦 Real policy rate: <b>{real:+.1f}%</b> (policy {pr:.2f}% − CPI {g['yoy']:.1f}%)")
    from . import street
    if called := street.score_cpi(state, g["yoy"]):
        lines += ["", called]
    lines += ["", "💡 Inflation is the main input for the SBP's next rate decision; "
              "a positive real rate gives room for cuts, a negative one pressure for hikes.",
              "🏭 In focus: Banks · Cement · FMCG · Autos",
              f"🔗 {link(url, 'Pakistan Bureau of Statistics')} · {link(d['doc'], 'full review')}"]
    rows = [(k.title(), "CPI inflation, YoY", f"{v['yoy']:.1f}%  (prev {v['prev_yoy']:.1f}%)", None)
            for k in ("urban", "rural") if (v := d.get(k))]
    if d.get("spi_yoy") is not None:
        rows.append(("SPI / WPI", "Sensitive price & wholesale indices, YoY",
                     f"{d['spi_yoy']:.1f}% / {d.get('wpi_yoy', 0):.1f}%", None))
    if pr is not None:
        rows.append(("Real rate", f"Policy {pr:.2f}% minus CPI {g['yoy']:.1f}%", f"{pr - g['yoy']:+.1f}%", None))
    card = {"theme": "economy", "kicker": "Inflation update · official",
            "title": f"CPI inflation at {g['yoy']:.1f}% in {g['month']} (previous {g['prev_yoy']:.1f}%)",
            "stats": [("CPI YoY", f"{g['yoy']:.1f}%", None, f"{g['yoy'] - g['prev_yoy']:+.1f} pp vs last month"),
                      ("Previous month", f"{g['prev_yoy']:.1f}%", None), ("Month on month", f"{g['mom']:+.1f}%", None)],
            "rows_title": "Breakdown", "rows": rows,
            "why": "Inflation is the main input for the SBP's next rate decision; a positive real rate gives "
                   "room for cuts, a negative one pressure for hikes.",
            "sectors": ["Banks", "Cement", "FMCG", "Autos"], "source": "Pakistan Bureau of Statistics"}
    return Alert("\n".join(lines), 10, f"cpi:{g['month']}", tags=["CPI", "Inflation", "SBP"], extra={"card": card})


# ---------------------------------------------------------------- MPC calendar
def mpc_watch(now, state: State) -> list[Alert]:
    """Refresh SBP's MPC calendar daily; remind the evening before a meeting."""
    from .sources.sbp import mpc_calendar

    today = f"{now:%Y-%m-%d}"
    snap = state.snap("mpc") or {}
    if snap.get("fetched") != today:
        dates = mpc_calendar()
        if dates:
            snap = {"fetched": today, "dates": dates}
            state.set_snap("mpc", snap)
    nxt = next_mpc(state, now)
    if not nxt:
        return []
    days = (nxt - now.date()).days
    if days == 0:  # remember the pre-decision rate, to score 'hold' calls the next morning
        at = state.snap("policy_rate_at") or {}
        if str(nxt) not in at and (pr0 := (state.snap("sbp") or {}).get("policy_rate")) is not None:
            at[str(nxt)] = pr0
            state.set_snap("policy_rate_at", at)
    k = f"mpc_remind:{nxt}"
    if days == 1 and now.hour >= 18 and not state.flag(k):
        state.set_flag(k)
        pr = (state.snap("sbp") or {}).get("policy_rate")
        cpi = (state.snap("cpi") or {}).get("general")
        ctx = []
        if pr is not None:
            ctx.append(f"🏦 Current policy rate: <b>{pr:.2f}%</b>")
        if cpi:
            ctx.append(f"📈 Latest CPI: {cpi['yoy']:.1f}% YoY ({cpi['month']})")
            if pr is not None:
                ctx.append(f"⚖️ Real policy rate: {pr - cpi['yoy']:+.1f}%")
        if sig := rate_signal(state.snap("sbp") or {}):
            ctx.append(sig)
        from . import street
        if calls := street.pending_calls(state, "mpc"):
            ctx.append(f"🧠 Street calls: {calls}")
        return [Alert(header("🏦", "SBP MPC meeting tomorrow", f"{nxt:%A %d %B %Y} · SBP Monetary Policy Committee")
                      + "\n" + "\n".join(ctx) +
                      "\n\n💡 The decision is usually announced in the afternoon/evening — we'll alert you "
                      "the moment it's out.\n🔗 " + link("https://www.sbp.org.pk/our-operations/monetary-policy",
                                                         "SBP MPC calendar"),
                      9, k, tags=["SBP", "MPC", "PolicyRate"],
                      extra={"card": {"theme": "economy", "kicker": "SBP monetary policy · reminder",
                                      "title": f"SBP MPC meeting tomorrow ({nxt:%A %d %B})",
                                      "stats": [x for x in (
                                          ("Policy rate", f"{pr:.2f}%", None) if pr is not None else None,
                                          ("Latest CPI", f"{cpi['yoy']:.1f}%", None, cpi["month"]) if cpi else None,
                                          ("Real rate", f"{pr - cpi['yoy']:+.1f}%", None)
                                          if cpi and pr is not None else None) if x],
                                      "why": "The decision is usually announced in the afternoon/evening — "
                                             "we'll alert you the moment it's out. " + _clean_sig(state),
                                      "sectors": ["Banks", "Cement", "Autos", "Steel"],
                                      "source": "SBP MPC calendar"}})]
    return []


def _clean_sig(state: State) -> str:
    sig = rate_signal(state.snap("sbp") or {})
    return sig.replace("📡 ", "") + "." if sig else ""


def rate_signal(sbp: dict) -> str:
    """What T-bill cut-offs say about rate expectations vs the policy rate (a market reading, not a forecast)."""
    pr, y = sbp.get("policy_rate"), ((sbp.get("mtb") or {}).get("yields") or {})
    if pr is None or not y.get("6-M"):
        return ""
    s3 = round((y["3-M"] - pr) * 100) if y.get("3-M") else None
    s6 = round((y["6-M"] - pr) * 100)
    if s6 <= -50:
        read = "market is pricing rate CUTS"
    elif s6 >= 50:
        read = "market is pricing NO cut (or a possible hike)"
    else:
        read = "market is broadly neutral on the next move"
    spreads = (f"3M {s3:+d} bps · " if s3 is not None else "") + f"6M {s6:+d} bps"
    return f"📡 T-bills vs policy rate: {spreads} → {read}"


def mpc_hold_check(now, state: State) -> None:
    """Morning after an MPC meeting: if the policy rate didn't change, score 'hold' forecasts."""
    from . import street

    nxt_prev = [d for d in (state.snap("mpc") or {}).get("dates", []) if d < f"{now:%Y-%m-%d}"]
    if not nxt_prev or now.hour < 10:
        return
    last = nxt_prev[-1]
    k = f"mpc_scored:{last}"
    if state.flag(k) or (now.date() - datetime.fromisoformat(last).date()).days > 3:
        return
    state.set_flag(k)
    pr_on = (state.snap("policy_rate_at") or {}).get(last)
    pr_now = (state.snap("sbp") or {}).get("policy_rate")
    if pr_now is not None and (pr_on is None or pr_on == pr_now):
        street.score_mpc(state, 0)


# ---------------------------------------------------------------- PSX company filings
NOISE = re.compile(r"transmission of|unclaimed|e-?dividend|zakat|change of (registered )?address|dividend warrant|"
                   r"credit of|duplicate|lost share|cdc|annual general meeting|notice of agm|closed period|"
                   r"resolutions passed|proxy|video recording|dissemination of", re.I)


def results_due(now, state: State) -> list[str]:
    """Companies whose board meeting (results) is today or was yesterday: their PSX page is checked on every
    pass, so the announcement is caught within a minute or two. The list is refreshed once an hour."""
    snap = state.snap("bm_due") or {}
    stamp = f"{now:%Y-%m-%d %H}"
    if snap.get("at") == stamp:
        return snap.get("syms", [])
    days = {f"{now:%Y-%m-%d}", f"{now - timedelta(days=1):%Y-%m-%d}"}
    syms = sorted({(r.get("company_code") or "").strip() for r in scs.board_meetings()
                   if r.get("date") and f"{r['date']:%Y-%m-%d}" in days and r.get("company_code")})
    state.set_snap("bm_due", {"at": stamp, "syms": syms})
    return syms


def filings_gap(now, holiday_: bool = False) -> int | None:
    """Minutes between looks at PSX's company pages; 0 = every pass, None = not now. Until 28 Dec 2026 the loop read ~28
    pages every pass day and night (3,920 on a Sunday) and PSX refused most of them, also in the session after."""
    m = now.hour * 60 + now.minute
    if now.weekday() > 4 or holiday_:
        return 180 if 10 * 60 <= m < 22 * 60 else None
    if 8 * 60 + 30 <= m < 18 * 60 + 45:
        return 0
    return 30 if 18 * 60 + 45 <= m < 22 * 60 else 60 if 7 * 60 + 30 <= m < 8 * 60 + 30 else None


def psx_filings(now, state: State, cfg: dict, view: list[dict], light: bool = False) -> list[Alert]:
    """New company filings on PSX (material information, results, corporate actions).

    Every pass checks your watchlist, some of the 10 heaviest index stocks and the companies with results due
    (board meeting today / yesterday); the rest rotates through the KSE-100 and then every liquid stock,
    so each company is checked regularly without hammering PSX. Light passes use a smaller rotation.
    """
    from concurrent.futures import ThreadPoolExecutor

    from .marketcal import holiday
    from .sources import psx

    gap = filings_gap(now, bool(holiday(now.date())))
    look = gap == 0 or (gap is not None and now.timestamp() - state.data.get("psx_look", 0) >= gap * 60 - 30)
    if not look and not state.data.get("filings_pending"):
        return []
    if look:
        state.data["psx_look"] = int(now.timestamp())
    wl = [s.upper() for s in (cfg.get("watchlist") or {})]
    ranked = [r["company_code"] for r in sorted(view, key=lambda r: -(r.get("IndexWeightCur") or 0))]
    if not ranked:
        return []
    # then every other liquid stock (mid and small caps), most traded first
    act: dict[str, dict] = {}
    vals: dict[str, float] = {}
    try:
        act = {r["company_code"]: r for r in scs.daily_activity() if r.get("company_code")}
        min_val = float((cfg.get("swing") or {}).get("min_adtv", 10e6))
        vals = avg_values(state, act)
        ranked += [c for c, v in sorted(vals.items(), key=lambda x: -x[1]) if v >= min_val and c not in ranked]
    except Exception as e:  # noqa: BLE001  KSE-100 rotation still works without it
        log.warning("liquid stock list for filings failed: %s", e)
    try:
        due = results_due(now, state) if look else []
    except Exception as e:  # noqa: BLE001
        log.warning("board meeting list failed: %s", e)
        due = (state.snap("bm_due") or {}).get("syms", [])
    per_run = cfg.get("psx_filings_per_pass_light", 5) if light else cfg.get("psx_filings_per_run", 15)
    cur = state.data.get("psx_cursor", 0) % len(ranked)
    batch = (ranked + ranked)[cur:cur + per_run]
    state.data["psx_cursor"] = cur + per_run
    # watchlist and results due every pass; the 10 heaviest index stocks a third at a time in light passes, so each is
    # still read every 3 minutes. Gentler since 24 Dec 2026: PSX dropped our connections for most of three sessions.
    top = ranked[:10][(cur // max(per_run, 1)) % 3::3] if light else ranked[:10]
    # results due: index and liquid companies every pass; the small ones a third at a time when there are many, and
    # nobody whose result is already out (about 25 names a pass, 22,000 pages a day, before 26 Dec 2026)
    out_already = state.data.get("results_posted") or {}
    due = [s for s in due if out_already.get(s, 0) < time.time() - 36 * 3600]
    small = [s for s in due if s not in set(ranked)]
    if light and len(small) > 4:
        due = [s for s in due if s in set(ranked)] + small[now.minute % 3::3]
    symbols = list(dict.fromkeys(wl + due + top + batch)) if look else []   # not now: only the waiting list is handled
    kse_set = {r["company_code"] for r in view}
    with ThreadPoolExecutor(max_workers=3) as ex:
        pages = [p for p in ex.map(psx.company, symbols) if p]
    ph = state.data.setdefault("psx_health", {})   # pages asked / answered per day, for the 23:45 self-audit
    a, b = ph.get(f"{now:%Y-%m-%d}") or (0, 0)
    ph[f"{now:%Y-%m-%d}"] = [a + len(symbols), b + len(pages)]
    for k in sorted(ph)[:-10]:
        del ph[k]
    known = set(state.data.setdefault("psx_known", []))
    # prices for the card: the all-stock table is yesterday's until about 16:15, so during the session only
    # live KSE-100 prices are shown (every stock once the table is today's)
    live_rows, _ = scs.live_activity(view, wide=True)
    px = {r["company_code"]: {"CurrentPrice": r["trading_close"], "LDCP": r["trading_close"] - r["trading_change"]}
          for r in live_rows if r.get("company_code") and r.get("trading_close") and r.get("trading_change") is not None}
    px.update({r["company_code"]: r for r in view})
    fresh = []
    since = f"{now - timedelta(days=2):%Y-%m-%d}"
    for p in pages:
        sym = p["symbol"]
        first_time = sym not in known
        for f in p["filings"]:
            key = f"psx:{sym}:{f['url'] or f['title']}"
            if state.seen(key):
                continue
            state.mark(key)
            if first_time or f["date"] < since or f["kind"] == "board" or NOISE.search(f["title"]):
                continue
            fresh.append((sym, f))
        if first_time:
            known.add(sym)
        state.set_snap(f"eps:{sym}", {"annual": p["annual_eps"], "quarterly": p["quarterly_eps"]})
    state.data["psx_known"] = sorted(known)
    alerts_fast: list[Alert] = []
    if not fresh and not state.data.get("filings_pending"):
        return []
    # Keep a log of insider dealings and material information with the price at the time, so these
    # events can be tested later (PSX pages only show a few recent filings, so history must be collected)
    ev = state.data.setdefault("events", [])
    for sym, f in fresh:
        kind = ("insider" if re.search(r"disclosure of interest|transactions? in (the )?shares|(purchase|sale|sell|buy)\w* of shares"
                                       r"|director'?s? (dealing|trading)", f["title"], re.I)
                else ("material" if "material" in f["title"].lower() else ""))
        r = px.get(sym, {})
        if kind:
            ev.append({"d": f["date"], "t": f"{now:%Y-%m-%d %H:%M}", "sym": sym, "kind": kind, "title": f["title"][:160],
                       "px": r.get("CurrentPrice"), "url": f["url"]})
    state.data["events"] = ev[-1500:]
    # Pending list: material information and results leave at once; routine filings wait for the
    # psx_filings_roundup card (see below).
    pend = state.data.setdefault("filings_pending", [])
    pend += [{"sym": sym, "f": f, "t": int(time.time())} for sym, f in fresh]
    # results filings: read the notice itself with the AI right away (private alert, minutes before data sites)
    if (cfg.get("fast_results") or {}).get("enabled", True):
        from . import quickresults
        done_q = state.data.setdefault("fast_results", {})
        live = {r["company_code"]: r for r in view}
        for sym, f in [(s_, f_) for s_, f_ in fresh if RESULTS_FILING.search(f_["title"]) and f_.get("url")][:3]:
            key = f"{sym}:{f['url']}"
            if key in done_q:
                continue
            done_q[key] = f"{now:%Y-%m-%d %H:%M}"
            try:
                rq = quickresults.read(sym, f["url"], cfg)
            except Exception as e:  # noqa: BLE001
                log.warning("fast results %s failed: %s", sym, e)
                rq = None
            if rq:
                lv = live.get(sym) or {}
                mv = (lv["CurrentPrice"] / lv["LDCP"] - 1) * 100 if lv.get("CurrentPrice") and lv.get("LDCP") else None
                alerts_fast.append(Alert(quickresults.message(rq, mv), 9, "fastresults", admin=True))
        for k in [k for k, v in done_q.items() if v[:10] < f"{now - timedelta(days=10):%Y-%m-%d}"]:
            del done_q[k]
    # Material information goes out at once, on its own card. A RESULTS filing waits up to
    # `results_filing_wait_minutes` for the full results card (EPS vs last year, payout, price move; from
    # scstrade, usually 2-5 minutes later) and is dropped if that card covers the company: 17-19 Nov 2026 every
    # result went out twice within minutes (AGIC 13:11 + 13:15, MWMP 15:15 + 15:17). The owner still gets the
    # AI-read numbers privately at once (fast results above). Everything else (insider dealing disclosures,
    # routine notices) waits for ONE "Company filings today" card after the close.
    covered = state.data.get("results_posted") or {}
    wait = float(cfg.get("results_filing_wait_minutes", 10)) * 60
    urgent, held, routine = [], [], []
    mat_at = {k: v for k, v in (state.data.get("material_at") or {}).items() if v > time.time() - 7200}
    for x in pend:
        title = x["f"]["title"]
        if RESULTS_FILING.search(title):
            if covered.get(x["sym"], 0) >= x["t"] - 6 * 3600:
                log.info("results filing %s covered by the results card", x["sym"])
            elif time.time() - x["t"] >= wait:
                urgent.append(x)
            else:
                held.append(x)
        elif _urgent_filing(title):
            # a second notice from the same company within 2 hours (ARPL 24 Dec 2026, 13:50 + 13:53) goes to the
            # owner's end-of-day list instead of a second channel card
            (routine if mat_at.get(x["sym"], 0) > time.time() - 7200 else urgent).append(x)
        else:
            routine.append(x)
    # notices of small, rarely traded companies: the owner's end-of-day list, not a channel card (26 Dec 2026)
    floor = float(cfg.get("filings_channel_min_value", 10e6))
    small = [x for x in urgent if _rarely_traded(x["sym"], vals, floor, kse_set | set(wl))]
    urgent, routine = [x for x in urgent if x not in small], routine + small
    out = list(alerts_fast)
    mat_at.update({x["sym"]: int(time.time()) for x in urgent if not RESULTS_FILING.search(x["f"]["title"])})
    state.data["material_at"] = mat_at
    if urgent:
        out.append(_filings_alert([(x["sym"], x["f"]) for x in urgent], px, wl, kse_set, roundup=False))
    rh, rm = (int(v) for v in str(cfg.get("psx_filings_roundup", "17:30")).split(":"))
    flag = f"filings_roundup:{now:%Y-%m-%d}"
    due = routine and ((now.weekday() < 5 and (now.hour, now.minute) >= (rh, rm) and not state.flag(flag))
                       or len(routine) >= int(cfg.get("psx_filings_roundup_max", 40)))
    if due:
        state.set_flag(flag)
        ra = _filings_alert([(x["sym"], x["f"]) for x in routine], px, wl, kse_set, roundup=True)
        # Pipeline 2.0: material information and results stay on the channel at once; the routine end-of-day
        # roundup (insider dealings, notices) goes to the owner unless switched back on
        ra.admin = not cfg.get("psx_filings_roundup_channel", False)
        out.append(ra)
        routine = []
    state.data["filings_pending"] = routine + held
    return out


def _rarely_traded(sym: str, vals: dict[str, float], floor: float, always: set[str]) -> bool:
    """Under `floor` rupees a day (10 sessions). KSE-100 and watchlist companies never count; without a full table
    of trading values nobody does."""
    return sym not in always and len(vals) >= 200 and vals.get(sym, 0) < floor


# a plant that stops or restarts, or a unit that closes, is price news whatever the notice is called: Agritech's
# "Suspension of RLNG Supply to Urea Plant" (29 Dec 2026) would have waited for the owner's evening list
PLANT_NEWS = re.compile(r"\b(suspen\w+|shut\s?-?down|shutting|clos(ure|ing)|halt\w*|stoppage|curtail\w*|resum\w+|restor\w+)\b"
                        r".{0,60}\b(plants?|productions?|operations?|gas|r?lng|mills?|factory|divisions?|units?|refinery|kilns?)\b|"
                        r"\b(plants?|productions?|factory|refinery|kilns?|mills?)\b.{0,40}\b(suspen\w+|shut\s?-?down|closure|halt\w*|resum\w+)\b", re.I)
_PLANT_NOT = re.compile(r"share transfer|transfer books|book closure|\btrading\b", re.I)


def _urgent_filing(title: str) -> bool:
    return "material" in title.lower() or "materail" in title.lower() or "infromation" in title.lower() \
        or bool(RESULTS_FILING.search(title)) or bool(PLANT_NEWS.search(title) and not _PLANT_NOT.search(title))


_INSIDER = re.compile(r"disclosure of interest", re.I)


def _filings_alert(fresh: list, px: dict, wl: list, kse_set: set, roundup: bool) -> Alert:
    """One card: either the instant material / results filings, or the day's routine filings (insider
    dealings grouped into one line)."""
    if roundup:
        ins = list(dict.fromkeys(s for s, f in fresh if _INSIDER.search(f["title"])))
        rest = [(s, f) for s, f in fresh if not _INSIDER.search(f["title"])]
    else:
        ins, rest = [], fresh
    lines, done = [], set()
    if ins:
        lines.append(f"👤 <b>Insider dealing disclosures</b> (director, executive or major shareholder traded "
                     f"shares): {esc(', '.join(ins))}")
    fresh = rest
    for sym, f in fresh:
        if (sym, f["title"].lower()) in done:  # same notice filed twice (e.g. daily buy-back reports)
            continue
        done.add((sym, f["title"].lower()))
        r = px.get(sym, {})
        price = ""
        if r.get("CurrentPrice") and r.get("LDCP"):
            pct = (r["CurrentPrice"] / r["LDCP"] - 1) * 100
            price = f" · Rs {r['CurrentPrice']:,.2f} ({pct:+.1f}%)"
        star = "👁️" if sym in wl else ("⭐" if sym in kse_set else "▫️")
        title = f["title"]
        if re.search(r"disclosure of interest", title, re.I):
            title = "👤 Insider dealing disclosure (director / executive / major shareholder traded shares)"
        elif "material" in title.lower():
            title = "📢 " + title
        doc = f" · {link(f['url'], 'view filing')}" if f["url"] else ""
        detail = " · ".join(x for x in (price.lstrip(" ·"), doc.lstrip(" ·")) if x)
        lines.append(f"{star} <b>{esc(sym)}</b> — {esc(title[:140])}" + (f"\n      {detail}" if detail else ""))
    n = len(done) + len(ins)
    if roundup:
        head = "Company filings today"
    elif all(RESULTS_FILING.search(f["title"]) for _, f in fresh):
        head = "Results filed on PSX"
    else:
        head = "Material information on PSX" if n == 1 else "New company filings on PSX"
    text = (header("📢", head, "Straight from the exchange") + "\n"
            + "\n".join(lines) +
            "\n\n💡 Company disclosures often reach PSX before the news media — open the filing for full details.")
    rows, links, seen = [], [], set()
    if ins:
        rows.append(("Insiders", f"Insider dealing disclosures: {', '.join(ins)}"[:150], "", None))
    for sym, f in fresh:
        if (sym, f["title"].lower()) in seen:
            continue
        seen.add((sym, f["title"].lower()))
        title = f["title"]
        if re.search(r"disclosure of interest", title, re.I):
            title = "Insider dealing disclosure (director / executive / major shareholder traded shares)"
        r = px.get(sym, {})
        pct = (r["CurrentPrice"] / r["LDCP"] - 1) * 100 if r.get("CurrentPrice") and r.get("LDCP") else None
        rows.append((sym, title[:150], f"{pct:+.1f}%" if pct is not None else "", pct))
        if f["url"]:
            links.append((sym, f["url"]))
    if roundup:
        title = f"Company filings today: {n} notice{'s' if n != 1 else ''} from {len({s for s, _ in fresh} | set(ins))} companies"
    elif n == 1 and rows:
        title = f"{rows[0][0]}: {rows[0][1][:90]}"
    else:
        title = f"{n} new filings on PSX"
    more = len(rows) - 10
    card = {"theme": "psx", "kicker": "PSX company filings" + (" · end of day" if roundup else ""), "title": title,
            "rows_title": "Company · filing · price today", "rows": rows[:10],
            "why": "Company disclosures often reach PSX before the news media — open the filing for full details."
                   + (f" {more} more in the post text." if more > 0 else ""),
            "source": "Pakistan Stock Exchange (dps.psx.com.pk)", "links": links[:8]}
    return Alert(text, 9, "psxfilings", tags=["PSXFilings", "MaterialInformation"], extra={"card": card})


# ---------------------------------------------------------------- unusual volume
def unusual_volume(now, state: State, cfg: dict, kse100: set[str]) -> list[Alert]:
    """Volume running at a multiple of the 10-session average — often a footprint of news or big money."""
    # volume for every stock exists only in the all-stock table, which is updated once, after the close
    # (about 16:15). Before 13 Nov 2026 this ran from 10:30 on YESTERDAY's volumes. Now: once the table is
    # today's, until 18:00.
    if now.weekday() > 4 or not in_window(now, "15:30", "18:00"):
        return []
    daily = state.data.get("daily", {})
    hist = []
    for d in sorted(daily):
        v = daily[d].get("vol")
        # a day stored from a stale table (before 20 Nov 2026) is an exact copy of the day before: count it once
        if v and d < f"{now:%Y-%m-%d}" and (not hist or v != hist[-1]):
            hist.append(v)
    hist = hist[-10:]
    if len(hist) < 5:
        return []  # needs about a week of history first
    act, full = scs.live_activity()
    if not full or view_session(scs.kse100_view_cached(), state, now) != "today":
        return []  # on a holiday the table and the view agree on the LAST session (25 Dec 2026: SSGC 'today')
    wl = {s.upper() for s in (cfg.get("watchlist") or {})}
    mult = cfg.get("unusual_volume_x", 3.0)
    hits = []
    for r in act:
        code, vol = r.get("company_code"), r.get("trading_vol") or 0
        if code not in kse100 and code not in wl:
            continue
        past = [h.get(code, 0) for h in hist]
        avg = sum(past) / len(past) if past else 0
        if avg < 50_000 or vol < max(mult * avg, 500_000):
            continue
        k = f"vol:{now:%Y-%m-%d}:{code}"
        if state.flag(k):
            continue
        state.set_flag(k)
        hits.append((code, vol, vol / avg, r.get("trading_close"), r.get("trading_change")))
    if not hits:
        return []
    hits.sort(key=lambda h: -h[2])
    lines = []
    for code, vol, x, close, chg in hits[:12]:
        pct = ""
        if close and chg is not None and close - chg:
            pct = f" · price {chg / (close - chg) * 100:+.1f}%"
        lines.append(f"🔎 <b>{esc(code)}</b> {vol / 1e6:,.2f}m shares — <b>{x:.1f}×</b> its 10-day average{pct}")
    text = (header("🔎", "Unusual volume today", f"KSE-100 / watchlist · after the close · {now:%d %b}") + "\n" + "\n".join(lines) +
            "\n\n💡 Volume spikes often come with news: check filings and headlines. On PSX a volume burst on its own "
            "has not predicted further gains (2010-2026 test), and after weak results it was followed by underperformance.")
    card = {"theme": "psx", "kicker": f"Unusual volume today · {now:%d %b}",
            "title": f"{count(len(hits), 'stock')} trading far above normal volume",
            "rows_title": "Stock · volume vs 10-day average · price", "rows": [
                (code, f"{vol / 1e6:,.2f}m shares · {x:.1f}x average",
                 f"{chg / (close - chg) * 100:+.1f}%" if close and chg is not None and close - chg else "",
                 chg if chg else None) for code, vol, x, close, chg in hits[:12]],
            "why": "Volume spikes often come with news: check filings and headlines. On PSX a volume burst on its own has "
                   "not predicted further gains (2010-2026 test), and after weak results it was followed by underperformance.",
            "source": "PSX via SCS Trade"}
    # Pipeline 2.0: volume alone tested with no edge (2010-2026) -> private unless switched back on
    return [Alert(text, 8, "volume", tags=["UnusualVolume", "KSE100"], extra={"card": card},
                  admin=not cfg.get("unusual_volume_channel", False))]


def next_mpc(state: State, now):
    from datetime import date

    for d in (state.snap("mpc") or {}).get("dates", []):
        dd = date.fromisoformat(d)
        if dd >= now.date():
            return dd
    return None


# ---------------------------------------------------------------- global markets
GLOBAL_WHY = {  # (when it rises, when it falls): the 12 Dec Brent card said "higher prices" under an 8.3% fall
    "BZ=F": ("Pakistan imports most of its oil: a higher price widens the import bill and lifts inflation; it helps "
             "E&P earnings (OGDC, PPL, POL, MARI).",
             "Pakistan imports most of its oil: a lower price eases the import bill, the rupee and inflation (room for "
             "rate cuts); it weighs on E&P earnings (OGDC, PPL, POL, MARI)."),
    "CL=F": ("A higher oil price raises Pakistan's import bill and inflation; good for E&P earnings.",
             "A lower oil price eases Pakistan's import bill and inflation; it weighs on E&P earnings."),
    "GC=F": ("Gold up: local gold prices rise; investors are paying for safety.",
             "Gold down: local gold prices fall; investors are less worried."),
    "DX-Y.NYB": ("A stronger dollar puts pressure on emerging-market currencies, the rupee included.",
                 "A weaker dollar takes pressure off emerging-market currencies, the rupee included."),
    "^GSPC": ("A big Wall Street rise lifts global risk appetite, which can spill into frontier markets.",
              "A big Wall Street fall hurts global risk appetite, which can spill into frontier markets."),
    "^TNX": ("Higher US yields can pull money out of emerging and frontier markets.",
             "Lower US yields make emerging and frontier markets more attractive to foreign money."),
    "^VIX": ("A VIX jump means global fear is rising (risk-off).", "A falling VIX means global fear is easing."),
    "CNY=X": ("Yuan moves matter for Pakistan's China trade and CPEC-linked financing.",) * 2,
    "BTC-USD": ("Large crypto swings reflect speculative risk appetite.",) * 2,
}


def global_why(sym: str, pct: float) -> str:
    w = GLOBAL_WHY.get(sym)
    return (w[0] if pct >= 0 else w[1]) if w else ""


GLOBAL_CHANNEL = ("BZ=F", "GC=F", "DX-Y.NYB")


def global_moves(mk: dict, state: State, cfg: dict) -> list[Alert]:
    alerts = []
    for sym, (name, unit, th) in cfg["global_markets"].items():
        d = mk.get(sym)
        if not d or d["pct"] is None or abs(d["pct"]) < th or abs(d["pct"]) > 30:
            continue
        k = f"g:{sym}:{d['date']}"
        if state.flag(k):
            continue
        # The same move came three times (Brent -3.3% Fri 13:40, -3.7% Mon 04:31, -3.0% Mon 12:00; gold Mon 06:33 and
        # 10:14): futures' daily bar date rolls overnight, so the date key alone re-alerts the same fall. One alert
        # per market per 18 hours unless the move has grown by another full threshold.
        last = (state.data.setdefault("g_last", {})).get(sym)
        if last and time.time() - last["ts"] < 18 * 3600 and not (
                (d["pct"] > 0) == (last["pct"] > 0) and abs(d["pct"]) >= abs(last["pct"]) + th):
            continue
        # Brent's one fall went out three times in 36 hours (30 Nov 04:17 -4.8% at $90.84, 22:26 -6.8% at $88.93,
        # 1 Dec 16:26 -6.7% at $89.21): each new daily bar still measured the move from the old close. Within 3 days
        # a market is alerted again only if the PRICE has moved another full threshold since the last alert.
        if last and last.get("px") and time.time() - last["ts"] < 72 * 3600 \
                and abs(d["last"] / last["px"] - 1) * 100 < th:
            continue
        state.set_flag(k)
        state.data["g_last"][sym] = {"ts": int(time.time()), "pct": float(d["pct"]), "px": float(d["last"])}
        # Pipeline 2.0: only oil, gold and the dollar index are separate channel posts; the rest go to the
        # owner (they still appear in the morning card)
        private = sym not in set(cfg.get("global_channel_markets") or GLOBAL_CHANNEL)
        val = f"{unit}{d['last']:,.2f}" if unit == "$" else f"{d['last']:,.2f}{unit if unit == '%' else ''}"
        alerts.append(Alert(
            header("🌐", f"{name} {fmt_pct(d['pct'], 1)}", "Global market move") + "\n"
            f"{arrow(d['pct'])} {esc(name)}: <b>{val}</b> ({fmt_pct(d['pct'], 1)} today)\n\n"
            f"💡 {global_why(sym, d['pct'])}", 8, k, tags=["GlobalMarkets"],
            extra={"card": {"theme": "commodity" if sym in ("BZ=F", "CL=F", "GC=F") else "us",
                            "kicker": "Global market move",
                            "title": f"{name} {'jumps' if d['pct'] > 0 else 'drops'} {abs(d['pct']):.1f}% to {val}",
                            "stats": [(name, val, None), ("Daily change", f"{d['pct']:+.1f}%", d["pct"])],
                            "why": global_why(sym, d["pct"]), "source": "Yahoo Finance"}}, admin=private))
    if alerts:
        log.info("global alerts: %d", len(alerts))
    return alerts


# ---------------------------------------------------------------- community poll before each SBP decision
POLL_OPTIONS = ["Cut 1% or more", "Cut less than 1%", "Hold", "Hike"]


def _outcome(change: float) -> int:
    if change <= -0.995:
        return 0
    if change < -0.005:
        return 1
    if change <= 0.005:
        return 2
    return 3


def mpc_poll(now, state: State, sender) -> None:
    """Two days before an MPC decision: post a poll. After the decision: close it and show how the community called it."""
    from datetime import date
    polls = state.data.setdefault("mpc_polls", {})
    pr = (state.snap("sbp") or {}).get("policy_rate")
    nxt = next_mpc(state, now)
    if nxt and (nxt - now.date()).days == 2 and now.hour >= 10 and pr is not None:
        p = polls.setdefault(str(nxt), {"pr": pr, "tries": 0})
        if not p.get("mid") and p["tries"] < 3:
            p["tries"] += 1
            mid = sender.send_poll(f"SBP announces its policy rate decision on {nxt:%A %d %B}. The rate is {pr:.2f}% now. "
                                   "What will SBP do?", POLL_OPTIONS)
            if mid is not None and mid >= 0:
                p.update(mid=mid, pr=pr, opened=int(time.time()))
    for d, p in list(polls.items()):
        day = date.fromisoformat(d)
        if (now.date() - day).days > 60:
            del polls[d]
            continue
        if not p.get("mid") or p.get("closed") or now.date() <= day or now.hour < 9:
            continue
        # The decision day has passed. Close once SBP's new rate is in our data; if the rate is unchanged
        # (a hold, or the website not updated yet), wait until the evening after the decision to be sure.
        days = (now.date() - day).days
        if pr is None or (pr == p["pr"] and not (days >= 2 or now.hour >= 18)):
            continue
        res = sender.stop_poll(p["mid"])
        p["closed"] = True
        if not res or not res["total"]:
            continue
        change = pr - p["pr"]
        right = _outcome(change)
        lines = [f"{text}: {votes / res['total'] * 100:.0f}%" for text, votes in res["options"]]
        what = ("held the rate at" if abs(change) < 0.005 else ("cut the rate by" if change < 0 else "raised the rate by"))
        decision = f"SBP {what} {pr:.2f}%" if abs(change) < 0.005 else f"SBP {what} {abs(change):.2f}% to {pr:.2f}%"
        called = res["options"][right][1] / res["total"] * 100
        sender.send(header("📊", "How our community called the SBP decision", f"{day:%d %B %Y}") + "\n"
                    + "\n".join(lines) + f"\n\n<b>{decision}.</b> {called:.0f}% of {res['total']} voters called it right."
                    "\n\nThanks for voting. The next poll opens two days before the next decision.")
