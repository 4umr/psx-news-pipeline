"""Scheduled briefs: morning, market close, week ahead (and the first-run snapshot).

Each builder returns (text, card_png_or_None, card_caption).
"""
from __future__ import annotations

import re
import time
from datetime import datetime, timedelta

from . import impact, marketcal
from . import watchers as w
from .common import arrow, count, esc, fmt_num, fmt_pct, link, log, now_pkt, parse_hhmm
from .sources import forex, scs
from .scoring import dedupe
from .state import State
from .style import footer, header, section

SBP_URL = "https://www.sbp.org.pk/"


# ---------------------------------------------------------------- blocks
def _kse(idx: list[dict], name: str = "KSE 100") -> dict | None:
    return next((r for r in idx if r["kse_index_type"] == name), None)


def fresh_indices(view: list[dict] | None, idx: list[dict] | None = None) -> list[dict]:
    """scstrade's index table (KSE-30, KMI-30, All Share...) only when it is TODAY's: its KSE-100 equals the live
    view's level. It is refreshed once a day after the close, so during the session it holds yesterday's numbers
    (the midday 'movers and sectors' card showed them as current until 20 Nov 2026). Else []."""
    idx = scs.indices() if idx is None else idx
    k, cur = _kse(idx), (view[0].get("CurrentIndex") if view else None)
    return idx if k and cur and abs(k["kse_index_close"] - cur) <= 1 else []


def psx_block(idx: list[dict]) -> str:
    lines = []
    for name, label in (("KSE 100", "KSE-100"), ("KSE 30", "KSE-30"), ("KMI 30", "KMI-30"), ("KSE ALL", "All Share")):
        r = _kse(idx, name)
        if not r:
            continue
        close, chg = r["kse_index_close"], r["kse_index_change"]
        prev = close - chg
        pct = chg / prev * 100 if prev else 0
        lines.append(f"{arrow(chg)} {label}: <b>{close:,.0f}</b> ({chg:+,.0f} | {pct:+.2f}%)")
    k = _kse(idx)
    if k:
        lines.append(f"▫️ KSE-100 day range: {k['kse_index_low']:,.0f} – {k['kse_index_high']:,.0f}")
    return "\n".join(lines) or "PSX data unavailable"


def movers_block(view: list[dict]) -> str:
    if not view:
        return ""
    pos, neg = w.contributors(view)
    rows = [r for r in view if r.get("LDCP")]
    for r in rows:
        r["_pct"] = (r["CurrentPrice"] / r["LDCP"] - 1) * 100
    rows.sort(key=lambda r: r["_pct"])
    gain = " · ".join(f"{esc(r['company_code'])} {r['_pct']:+.1f}%" for r in reversed(rows[-5:]) if r["_pct"] > 0)
    lose = " · ".join(f"{esc(r['company_code'])} {r['_pct']:+.1f}%" for r in rows[:5] if r["_pct"] < 0)
    return (f"{section('🎯', 'Index movers (points)')}\n🟢 {w.contrib_line(pos)}\n🔴 {w.contrib_line(neg)}\n\n"
            f"{section('📊', 'KSE-100 top % moves')}\n🟢 {gain or '—'}\n🔴 {lose or '—'}")


def upcoming_auctions(text: str) -> str:
    """Keep only auctions dated today or later from SBP's 'Upcoming Auction' panel."""
    today = now_pkt().date()
    out = []
    for name, d in re.findall(r"(.+?)\s+(\d{1,2}-[A-Za-z]{3}-\d{2})\s*", text or ""):
        try:
            when = datetime.strptime(d, "%d-%b-%y").date()
        except ValueError:
            continue
        if when >= today:
            out.append(f"{name.strip()} {when:%d %b}")
    return " · ".join(out)


def sbp_block(s: dict) -> str:
    if not s:
        return "SBP data unavailable"
    lines = [f"🏦 Policy rate: <b>{fmt_num(s.get('policy_rate'))}%</b>"
             + (f" · O/N repo {s['overnight_repo']['rate']:.2f}%" if s.get("overnight_repo") else "")]
    if k := s.get("kibor"):
        lines.append(f"📉 KIBOR: 3M {k['3M'][1]:.2f}% · 6M {k['6M'][1]:.2f}% · 12M {k['12M'][1]:.2f}%")
    if m := s.get("mtb"):
        y = " · ".join(f"{t} {v:.2f}%" if v else f"{t} rej." for t, v in m["yields"].items())
        lines.append(f"📜 T-bills ({esc(m['as_on'])}): {y}")
    if p := s.get("pib"):
        y = " · ".join(f"{t} {v:.2f}%" if v else f"{t} rej." for t, v in p["yields"].items())
        lines.append(f"📜 PIBs ({esc(p['as_on'])}): {y}")
    if r := s.get("reserves"):
        lines.append(f"💵 Reserves ({esc(r['as_on'])}): SBP {w.usd_bn(r['sbp'])} · Total {w.usd_bn(r['total'])}")
    if u := s.get("usdpkr"):
        lines.append(f"💱 USD/PKR: <b>{u['m2m']:.2f}</b> (bid {u['bid']:.2f} / offer {u['offer']:.2f})")
    if a := upcoming_auctions(s.get("upcoming_auctions", "")):
        lines.append(f"🗓️ Next auctions: {esc(a)}")
    return "\n".join(lines)


def macro_block(state: State, fx: dict | None = None) -> str:
    """CPI, real rate, next MPC and open-market FX — the macro context in one block."""
    lines = []
    s = state.snap("sbp") or {}
    cpi = (state.snap("cpi") or {}).get("general")
    if cpi:
        lines.append(f"📈 CPI ({esc(cpi['month'])}): <b>{cpi['yoy']:.1f}% YoY</b> (prev {cpi['prev_yoy']:.1f}%) · MoM {cpi['mom']:+.1f}%")
        if s.get("policy_rate") is not None:
            lines.append(f"⚖️ Real policy rate: <b>{s['policy_rate'] - cpi['yoy']:+.1f}%</b>")
    if spi := state.snap("spi"):
        lines.append(f"🛒 Weekly SPI ({esc(spi['week'])}): {spi['index']:.2f} ({spi['wow']:+.2f}% WoW)")
    nxt = w.next_mpc(state, now_pkt())
    if nxt:
        days = (nxt - now_pkt().date()).days
        when = "TODAY" if days == 0 else ("tomorrow" if days == 1 else f"in {days} days")
        lines.append(f"🗓️ Next MPC meeting: <b>{nxt:%a %d %b}</b> ({when})")
    if sig := w.rate_signal(s):
        lines.append(sig)
    from . import street
    if calls := street.pending_calls(state, "mpc", days=30):
        lines.append(f"🧠 Street calls for MPC: {calls}")
    if calls := street.pending_calls(state, "cpi", days=20):
        lines.append(f"🧠 Street CPI forecasts: {calls}")
    if fx and (u := fx.get("USD")):
        inter = (s.get("usdpkr") or {}).get("m2m")
        spread = f" · spread vs interbank {u['sell'] - inter:+.2f}" if inter else ""
        lines.append(f"💵 Open market USD: {u['buy']:.2f} / {u['sell']:.2f}{spread}")
        others = [f"{k} {fx[k]['sell']:.2f}" for k in ("SAR", "AED", "GBP", "EUR") if k in fx]
        if others:
            lines.append(f"   Other (selling): {' · '.join(others)}")
    return "\n".join(lines)


def commodities_block(cfg: dict, mk: dict | None = None) -> str:
    from .sources import markets

    com, reg = cfg.get("commodities") or {}, cfg.get("regional") or {}
    mk = mk if mk is not None else markets.snapshot(list(com) + list(reg))
    lines = []
    for sym, (name, sector) in com.items():
        if d := mk.get(sym):
            lines.append(f"{arrow(d['pct'])} {esc(name)} {d['last']:,.2f} ({fmt_pct(d['pct'], 1)}) → <i>{esc(sector)}</i>")
    reg_parts = [f"{esc(name)} {fmt_pct(mk[sym]['pct'], 1)}" for sym, name in reg.items() if sym in mk]
    out = []
    if lines:
        out.append(f"{section('🧪', 'Sector commodities')}\n" + "\n".join(lines))
    if reg_parts:
        out.append(f"{section('🌏', 'Overnight & regional cues')}\n" + " · ".join(reg_parts))
    return "\n\n".join(out)


def breadth_block(act: list[dict]) -> str:
    if not act:
        return ""
    up = sum(1 for r in act if (r.get("trading_change") or 0) > 0)
    dn = sum(1 for r in act if (r.get("trading_change") or 0) < 0)
    unch = len(act) - up - dn
    vol = sum(r.get("trading_vol") or 0 for r in act)
    lead = sorted(act, key=lambda r: -(r.get("trading_vol") or 0))[:5]
    leaders = " · ".join(f"{esc(r['company_code'])} {r['trading_vol'] / 1e6:.1f}m" for r in lead)
    return (f"{section('🔢', 'Market breadth & volume')}\n"
            f"🟢 {up} advanced · 🔴 {dn} declined · ⚪ {unch} unchanged\n"
            f"📦 Total volume: <b>{vol / 1e6:,.1f}m shares</b>\n"
            f"🔥 Volume leaders: {leaders}")


def _sector_name(s: str) -> str:
    s = (s or "").strip().title()
    return {"Oil & Gas Exploration Companies": "E&P", "Oil & Gas Marketing Companies": "OMCs",
            "Inv. Banks / Inv. Cos. / Securities Cos.": "Inv. Banks/Brokers",
            "Power Generation & Distribution": "Power", "Technology & Communication": "Tech & Telecom",
            "Automobile Assembler": "Autos", "Automobile Parts & Accessories": "Auto Parts",
            "Food & Personal Care Products": "Food & FMCG", "Pharmaceuticals": "Pharma",
            "Cable & Electrical Goods": "Cables & Electrical", "Leather & Tanneries": "Leather",
            "Textile Composite": "Textile Composite", "Glass & Ceramics": "Glass & Ceramics",
            "Chemical": "Chemicals", "Miscellaneous": "Misc.", "Close - End Mutual Fund": "Closed-end Funds",
            "Commercial Banks": "Banks"}.get(s, s)


def sector_rows(view: list[dict], act: list[dict]) -> list[tuple[str, float, float]]:
    """(sector, free-float-weighted % change, index points) for KSE-100 sectors, best first."""
    if not view or not act:
        return []
    sec = {r["company_code"]: r.get("sector_name", "") for r in act}
    agg: dict[str, list[float]] = {}
    for r in view:
        s, ldcp, cur = sec.get(r.get("company_code")), r.get("LDCP"), r.get("CurrentPrice")
        if not s or not ldcp or not cur:
            continue
        wgt = (r.get("freeflooat") or 0) * ldcp
        a = agg.setdefault(_sector_name(s), [0.0, 0.0, 0.0])
        a[0] += wgt
        a[1] += wgt * (cur / ldcp - 1)
        a[2] += r.get("NetIndexPoint") or 0
    rows = [(name, (v[1] / v[0] * 100) if v[0] else 0.0, v[2]) for name, v in agg.items()]
    rows.sort(key=lambda x: -x[2])
    return rows


def sector_block(view: list[dict], act: list[dict]) -> str:
    """KSE-100 sector performance: free-float-weighted % change and index points, like the index itself."""
    if not view or not act:
        return ""
    sec = {r["company_code"]: r.get("sector_name", "") for r in act}
    agg: dict[str, list[float]] = {}
    for r in view:
        s, ldcp, cur = sec.get(r.get("company_code")), r.get("LDCP"), r.get("CurrentPrice")
        if not s or not ldcp or not cur:
            continue
        wgt = (r.get("freeflooat") or 0) * ldcp
        a = agg.setdefault(_sector_name(s), [0.0, 0.0, 0.0])
        a[0] += wgt
        a[1] += wgt * (cur / ldcp - 1)
        a[2] += r.get("NetIndexPoint") or 0
    rows = [(name, (v[1] / v[0] * 100) if v[0] else 0.0, v[2]) for name, v in agg.items()]
    rows.sort(key=lambda x: -x[2])
    top = [x for x in rows[:3] if x[2] > 0]
    bot = [x for x in reversed(rows[-3:]) if x[2] < 0]
    fmt = lambda x: f"{esc(x[0])} {x[1]:+.2f}% ({x[2]:+.0f} pts)"  # noqa: E731
    return (f"{section('🏭', 'Sector performance (KSE-100)')}\n"
            f"🟢 {' · '.join(fmt(x) for x in top) or '—'}\n🔴 {' · '.join(fmt(x) for x in bot) or '—'}")


def highs_lows_block(kse100: set[str]) -> str:
    out = []
    for kind, field_, icon in (("high52", "NearHigh", "🏔️"), ("low52", "NearLow", "🕳️")):
        rows = [r for r in scs._post(f"MarketStatistics/MS_NearHighLow.aspx/{kind}")
                if r.get(field_) == 0 and "DELISTED" not in (r.get("company_name") or "").upper()]
        if not rows:
            continue
        majors = [r["company_code"] for r in rows if r["company_code"] in kse100]
        label = "52-week HIGH" if kind == "high52" else "52-week LOW"
        names = ", ".join(majors[:10]) if majors else "none in KSE-100"
        out.append(f"{icon} {len(rows)} stocks at {label} · KSE-100: {esc(names)}")
    return (f"{section('📏', '52-week highs & lows')}\n" + "\n".join(out)) if out else ""


def week_movers(state: State, now: datetime) -> tuple[list, list, list[float]]:
    """(top KSE-100 gainers, top losers, daily foreign flows) over the last 7 days."""
    daily = state.data.get("daily", {})
    cut = f"{now - timedelta(days=7):%Y-%m-%d}"
    week = sorted(d for d in daily if d > cut and daily[d].get("px"))
    base = sorted(d for d in daily if d <= cut and daily[d].get("px"))
    gain, lose = [], []
    if week and base:
        p0, p1 = daily[base[-1]]["px"], daily[week[-1]]["px"]
        ch = sorted(((c, (p1[c] / p0[c] - 1) * 100) for c in p1 if c in p0 and p0[c]), key=lambda x: x[1])
        gain = [(c, p) for c, p in reversed(ch[-5:]) if p > 0]
        lose = [(c, p) for c, p in ch[:5] if p < 0]
    flows = [daily[d]["fipi"] for d in sorted(daily) if d > cut and "fipi" in daily[d]]
    return gain, lose, flows


def week_review_block(state: State, now: datetime) -> str:
    gain, lose, flows = week_movers(state, now)
    lines = []
    if gain:
        lines.append("🟢 Top KSE-100 gainers: " + " · ".join(f"{esc(c)} {p:+.1f}%" for c, p in gain))
    if lose:
        lines.append("🔴 Top KSE-100 losers: " + " · ".join(f"{esc(c)} {p:+.1f}%" for c, p in lose))
    if flows:
        tot = sum(flows)
        lines.append(f"🌍 Foreign investors this week: net {'buy' if tot > 0 else 'sell'} "
                     f"<b>${abs(tot):.2f}m</b> over {count(len(flows), 'session')}")
    return "\n".join(lines)


def global_block(mk: dict, cfg: dict) -> str:
    lines = []
    for sym, (name, unit, _th) in cfg["global_markets"].items():
        d = mk.get(sym)
        if not d:
            continue
        val = f"${d['last']:,.2f}" if unit == "$" else (f"{d['last']:.2f}%" if unit == "%" else f"{d['last']:,.2f}")
        lines.append(f"{arrow(d['pct'])} {esc(name)}: {val} ({fmt_pct(d['pct'], 1)})")
    return "\n".join(lines) or "Global data unavailable"


def headlines_block(state: State, hours: int, n: int = 8) -> str:
    cutoff = time.time() - hours * 3600
    hs = [h for h in state.data["headlines"] if h["ts"] >= cutoff]
    hs = dedupe(sorted(hs, key=lambda h: (-h["sc"], -h["ts"])))
    lines = []
    for i, h in enumerate(hs[:n], 1):
        src = f" — {link(h['u'], h['s'])}" if h.get("u") else ""
        lines.append(f"{i}. {esc(h['t'])}{src}")
    return "\n".join(lines) or "No major headlines."


def _payout(r: dict) -> str:
    return " ".join(x for x in (f"Div {r['bm_dividend']}" if r.get("bm_dividend") else "",
                                f"Bonus {r['bm_bonus']}" if r.get("bm_bonus") else "",
                                f"Right {r['bm_right_per']}" if r.get("bm_right_per") else "") if x)


def calendar_data(start: datetime, days: int) -> tuple[dict[str, list[str]], list[dict]]:
    """(board meetings by day -> company codes, payout ex-dates) in [start, start + days)."""
    s0 = start.replace(hour=0, minute=0, second=0, microsecond=0, tzinfo=None)
    e0 = s0 + timedelta(days=days)
    bms = [r for r in scs.board_meetings() if r.get("date") and s0 <= r["date"].replace(tzinfo=None) < e0]
    bms.sort(key=lambda r: r["date"])
    by_day: dict[str, list[str]] = {}
    for r in bms:
        codes = by_day.setdefault(r["date"].strftime("%a %d %b"), [])
        if r["company_code"] not in codes:
            codes.append(r["company_code"])
    bcs = [r for r in scs.book_closures() if r.get("date") and s0 <= r["date"] < e0]
    bcs.sort(key=lambda r: r["date"])
    return by_day, bcs


def calendar_block(start: datetime, days: int, data=None) -> tuple[str, int, int]:
    by_day, bcs = data or calendar_data(start, days)
    out = []
    n_board = sum(len(c) for c in by_day.values())
    if by_day:
        out.append("🧾 <b>Board meetings (results expected)</b>")
        for d, codes in by_day.items():
            shown = ", ".join(codes[:25]) + (f" +{len(codes) - 25}" if len(codes) > 25 else "")
            out.append(f"   {d}: {esc(shown)}")
    if bcs:
        out.append("💰 <b>Payout ex-dates (buy before this date to receive it)</b>")
        for r in bcs[:20]:
            out.append(f"   {r['date']:%d %b}: {esc(r['company_code'])} {esc(_payout(r))}")
        if len(bcs) > 20:
            out.append(f"   …and {len(bcs) - 20} more")
    return "\n".join(out) or "No board meetings or payout ex-dates scheduled.", n_board, len(bcs)


def _rate(state: State) -> float:
    return ((state.snap("sbp") or {}).get("usdpkr") or {}).get("m2m") or 280.0


def fipi_section(state: State) -> str:
    f = state.snap("fipi_last")
    if not f:
        return ""
    return f"\n\n{section('🌍', 'Investor flows (' + f['date'] + ')')}\n" + w.fipi_block(f, _rate(state))


def glance(idx: list[dict], state: State, mk: dict) -> str:
    """Auto-generated 'at a glance' bullets from the numbers (no opinions)."""
    return "\n".join(f"• {esc(x)}" for x in glance_lines(idx, state, mk))


def glance_lines(idx: list[dict], state: State, mk: dict) -> list[str]:
    out = []
    k = _kse(idx)
    if k:
        chg = k["kse_index_change"]
        pct = chg / (k["kse_index_close"] - chg) * 100 if k["kse_index_close"] != chg else 0
        verb = "gained" if chg > 0 else ("lost" if chg < 0 else "was flat at")
        out.append(f"KSE-100 {verb} {abs(chg):,.0f} pts ({pct:+.2f}%) to {k['kse_index_close']:,.0f}")
    f = state.snap("fipi_last")
    if f and (net := f["summary"].get("FIPI", {}).get("net")) is not None:
        out.append(f"Foreigners were net {'buyers' if net > 0 else 'sellers'} of ${abs(net):.2f}m ({f['date']})")
    s = state.snap("sbp") or {}
    cpi = (state.snap("cpi") or {}).get("general")
    if cpi and s.get("policy_rate") is not None:
        out.append(f"CPI {cpi['yoy']:.1f}% YoY ({cpi['month']}) → real policy rate {s['policy_rate'] - cpi['yoy']:+.1f}%")
    nxt = w.next_mpc(state, now_pkt())
    if nxt and (nxt - now_pkt().date()).days <= 7:
        days = (nxt - now_pkt().date()).days
        out.append("SBP MPC decision due TODAY" if days == 0 else f"Next SBP MPC meeting {nxt:%a %d %b} ({count(days, 'day')})")
    if s.get("policy_rate") is not None and (m := s.get("mtb")):
        y3 = m["yields"].get("3-M")
        if y3:
            spread = round((y3 - s["policy_rate"]) * 100)
            out.append(f"3M T-bill at {y3:.2f}% vs policy rate {s['policy_rate']:.2f}% ({spread:+d} bps)")
    if (b := mk.get("BZ=F")) and b.get("pct") is not None:
        out.append(f"Brent at ${b['last']:.2f} ({b['pct']:+.1f}%)")
    return out


# ---------------------------------------------------------------- briefs
def _scoreboard(state: State) -> str:
    from . import street
    return street.scoreboard(state)


def _mpc_note(state: State) -> str:
    nxt = w.next_mpc(state, now_pkt())
    if not nxt:
        return ""
    days = (nxt - now_pkt().date()).days
    when = "TODAY" if days == 0 else ("tomorrow" if days == 1 else f"in {days} days")
    return f"Next SBP MPC meeting: {nxt:%a %d %b} ({when})"


def card_headlines(cfg: dict, state: State, hours: int, n: int = 5) -> list[dict]:
    """Top headlines for image cards, with impact level and sectors in focus."""
    cutoff = time.time() - hours * 3600
    hs = dedupe(sorted((h for h in state.data["headlines"] if h["ts"] >= cutoff), key=lambda h: (-h["sc"], -h["ts"])))
    out = []
    for h in hs[:n]:
        m = (cfg.get("topic_meta") or {}).get(h.get("topic", ""), {}) or {}
        label = h.get("l", "")
        out.append({**h, "topic_label": label.split(" ", 1)[-1] if " " in label else label,
                    "sectors": ", ".join(m.get("sectors", [])[:3]),
                    "impact": impact.assess(h["t"], h.get("topic", ""), h.get("sc", 0), cfg)})
    # most market-moving first: High > Medium > Low, then score
    out.sort(key=lambda h: ({"High": 0, "Medium": 1, "Low": 2}[h["impact"]["level"]], -h["sc"], -h["ts"]))
    return out


def _sector_ctx(view, act) -> dict:
    """For the research-note cards: every sector's index points, and which sector each stock belongs to."""
    return {"sector_pts": sector_rows(view, act),
            "secmap": {r["company_code"]: _sector_name(r.get("sector_name", "")) for r in act or []}}


def _sector_rows_for_card(view, act, n=6):
    rows = sector_rows(view, act)
    pick = rows[: n // 2] + rows[-(n // 2):] if len(rows) > n else rows
    seen, out = set(), []
    for r in pick:
        if r[0] not in seen:
            seen.add(r[0])
            out.append((r[0], r[1]))
    return out


def _agenda(state: State, n_board: int, n_bc: int) -> list[str]:
    out = []
    if note := _mpc_note(state):
        out.append(note)
    if n_board or n_bc:
        out.append(f"Today: {count(n_board, 'board meeting')} · {count(n_bc, 'payout ex-date')}")
    if a := upcoming_auctions((state.snap("sbp") or {}).get("upcoming_auctions", "")):
        out.append(f"Next govt securities auctions: {a}")
    return out


def _safe_card(fn, *a, **kw):
    try:
        return fn(*a, **kw)
    except Exception:  # noqa: BLE001 — a card failure must never block the text brief
        log.exception("card render failed")
        return None


def _ai_points(cfg: dict, state: State, what: str, facts: list[str], view=None, mk=None) -> list[str]:
    """AI commentary from today's facts + the market context pack ([] -> keep rule-based highlights)."""
    from . import analysis, context
    if not analysis.available(cfg):
        return []
    try:
        data = "TODAY'S FACTS:\n" + "\n".join(f"- {f}" for f in facts if f) + "\n\n" + context.build(state, view, mk)
        return analysis.narrate(cfg, what, data)
    except Exception:  # noqa: BLE001 — commentary is optional
        log.exception("AI commentary failed")
        return []


def brief_caption(cfg: dict, head: str, state: State, hours: int, n: int = 4, intro: list[str] | None = None) -> str:
    """Album caption: title + the top stories with visible source links (links can't live in an image)."""
    from .telegram import Sender
    cutoff = time.time() - hours * 3600
    hs = sorted((h for h in state.data["headlines"] if h["ts"] >= cutoff and h.get("u")),
                key=lambda h: (-h["sc"], -h["ts"]))
    hs = dedupe(hs)
    for k in range(min(n, len(hs)), -1, -1):
        lines = [head] + (["", *[esc(p) for p in intro]] if intro else [])
        if k:
            lines += ["", "📰 <b>Top stories · sources</b>"]
            lines += [f"{i}. {esc(h['t'])}\n{link(h['u'], h['s'])}" for i, h in enumerate(hs[:k], 1)]
        cap = "\n".join(lines) + footer(cfg, compact=True)
        if Sender.fits_caption(cap):
            return cap
    return head


def _volume_line(act: list[dict], n: int = 3) -> str:
    lead = sorted(act, key=lambda r: -(r.get("trading_vol") or 0))[:n]
    return ("Volume leaders: " + " · ".join(f"{r['company_code']} {r['trading_vol'] / 1e6:.1f}m" for r in lead)
            if lead else "")


def _movers_line(view: list[dict]) -> str:
    pos, neg = w.contributors(view, 3)
    if not pos and not neg:
        return ""
    fmt = lambda rows: ", ".join(f"{r['company_code']} {r['NetIndexPoint']:+.0f}" for r in rows) or "none"  # noqa: E731
    return f"Index lifted by {fmt(pos)} · dragged by {fmt(neg)} (pts)"


def _sector_line(view: list[dict], act: list[dict]) -> str:
    secs = sector_rows(view, act)
    if not secs:
        return ""
    return f"Leading sector: {secs[0][0]} ({secs[0][2]:+.0f} pts) · Lagging: {secs[-1][0]} ({secs[-1][2]:+.0f} pts)"


def fuel_line(state: State, days: int = 3) -> str:
    """'Fuel: petrol Rs 310.00 (down Rs 2.00), diesel Rs 340.00 (down Rs 1.00) from 2 Dec' for the morning card.
    Pipeline 2.0: small fuel changes no longer get their own channel post, so the morning card carries them."""
    st = (state.data.get("official") or {}).get("fuel") or {}
    d, chg = st.get("data"), st.get("chg")
    if not d or chg is None or not d.get("effective"):
        return ""
    eff = datetime.strptime(d["effective"], "%Y-%m-%d")
    if (now_pkt().replace(tzinfo=None) - eff).days > days:
        return ""

    def mv(k: str) -> str:
        c = chg.get(k)
        return "unchanged" if not c else f"{'up' if c > 0 else 'down'} Rs {abs(c):,.2f}"

    p = d.get("prices") or {}
    if "petrol" not in p or "diesel" not in p:
        return ""
    return (f"Fuel: petrol Rs {p['petrol']:,.2f} ({mv('petrol')}), diesel Rs {p['diesel']:,.2f} ({mv('diesel')}) "
            f"from {eff.day} {eff:%b}")


def _auctions(state: State) -> list[tuple[str, str]]:
    """[(date, auction name)] from SBP's upcoming-auction panel, today or later."""
    today = now_pkt().date()
    out = []
    text = (state.snap("sbp") or {}).get("upcoming_auctions", "")
    for name, d in re.findall(r"(.+?)\s+(\d{1,2}-[A-Za-z]{3}-\d{2})\s*", text or ""):
        try:
            when = datetime.strptime(d, "%d-%b-%y").date()
        except ValueError:
            continue
        if when >= today:
            n = name.strip()
            label = {"MTB": "T-bill auction (MTB)", "PIB": "Fixed-rate PIB auction",
                     "PFL": "Floating-rate PIB auction"}.get(n.upper(), n)
            if "sukuk" in n.lower() or "gis" in n.lower() or "ijara" in n.lower():
                label = f"Govt Ijara Sukuk auction ({n})"
            out.append((f"{when:%a %d %b}", label))
    return out


def morning(cfg: dict, state: State, mk: dict, view=None, title: str = "Morning Brief"):
    now = now_pkt()
    idx = scs.indices()
    caldata = calendar_data(now, 1)
    cal, n_board, n_bc = calendar_block(now, 1, caldata)
    try:
        evs = marketcal.events(now.date(), 15, state)
    except Exception:  # noqa: BLE001  the brief goes out without the calendar rather than not at all
        log.exception("morning: market calendar failed")
        evs = []
    econ_today = [marketcal.line(e, with_day=False) for e in evs
                  if e["d"] == now.date() and e["kind"] not in ("results", "payout")]
    if econ_today:
        cal = "📌 <b>Economy and markets</b>\n" + "\n".join(f"   {esc(x)}" for x in econ_today) + "\n" + cal
    g = glance(idx, state, mk)
    if fl := fuel_line(state):
        g = (g + chr(10) if g else "") + f"• {esc(fl)}"
    macro = macro_block(state, forex.open_market())
    gmk = {}
    if cfg.get("brand", {}).get("cards", True):
        from .cards import COMMOD_MAIN, CUES, MEGA, US_SYMS
        from .sources import markets
        gmk = markets.snapshot(US_SYMS + MEGA + [c[0] for c in CUES] + [c[0] for c in COMMOD_MAIN] + ["CL=F"]
                               + list(cfg.get("commodities") or {}) + list(cfg.get("regional") or {}))
    text = (header("☀️", f"PSX {title}", f"{now:%A, %d %B %Y}") + "\n"
            + (f"{section('⚡', 'At a glance')}\n{g}\n\n" if g else "")
            + f"{section('📈', 'PSX — last close')}\n{psx_block(idx)}"
            f"{fipi_section(state)}\n\n"
            f"{section('🏦', 'SBP · Rates · PKR')}\n{sbp_block(state.snap('sbp') or {})}\n\n"
            + (f"{section('🧭', 'Macro · Inflation · MPC · Open market')}\n{macro}\n\n" if macro else "") +
            f"{section('🌐', 'Global markets')}\n{global_block(mk, cfg)}\n\n"
            + (f"{cb}\n\n" if (cb := commodities_block(cfg, gmk or None)) else "") +
            f"{section('📅', 'Today on the corporate calendar')}\n{cal}\n\n"
            f"{section('📰', 'Top headlines (last 16h)')}\n{headlines_block(state, 16)}"
            + footer(cfg, ["MorningBrief", "KSE100"]))
    cards = None
    if cfg.get("brand", {}).get("cards", True):
        from .cards import morning_cards
        hl = [x for x in glance_lines(idx, state, mk) if not x.startswith("KSE-100")]
        if sig := w.rate_signal(state.snap("sbp") or {}):
            hl.append(sig)
        hl += [a for a in _agenda(state, n_board, n_bc) if not ("MPC" in a and any("MPC" in x for x in hl))]
        if fl := fuel_line(state):
            hl.append(fl)
        ctx = {"title2": "Morning brief" if title == "Morning Brief" else title, "idx": idx,
               "sbp": state.snap("sbp") or {}, "cpi": state.snap("cpi"), "mk": mk, "gmk": {**gmk, **mk},
               "hist": scs.index_history(45)[-22:], "headlines": card_headlines(cfg, state, 16, 8),
               "fipi": state.snap("fipi_last"), "highlights": hl,
               "calendar": marketcal.today_groups(evs, now.date()) if evs else None}
        pts = _ai_points(cfg, state, "a short 'What to watch today' note for PSX investors before the market opens",
                         hl + _agenda(state, n_board, n_bc) + [f"Today: {x}" for x in econ_today], view,
                         {**gmk, **mk})
        if pts:
            ctx["highlights"], ctx["highlights_title"] = pts, "What to watch today"
            if (fl := fuel_line(state)) and not any("petrol" in x.lower() for x in pts):
                ctx["highlights"] = pts[:4] + [fl]
        cards = _safe_card(morning_cards, cfg, now, ctx)
    else:
        pts = []
    head = f"<b>PSX {esc(title)}</b> · {now:%A %d %b %Y}"
    return text, cards, brief_caption(cfg, head, state, 16, intro=pts)


def close(cfg: dict, state: State, mk: dict, view: list[dict] | None = None):
    now = now_pkt()
    nxt = now + timedelta(days=1 if now.weekday() < 4 else 7 - now.weekday())
    view = view or scs.kse100_view()
    # Holiday only when the live view never rolled over to today (it still shows the last session). Before
    # 20 Nov 2026 this read our own 16:50 record, which a late scstrade table left stale: "PSX closed today"
    # went out on normal trading days (13 and 19 Nov) instead of the closing card.
    sess = w.view_session(view, state, now)
    if sess is None and state.snap("kse_session_date") != f"{now:%Y-%m-%d}":
        log.warning("close brief: cannot tell yet whether PSX traded today; trying again next pass")
        return None, None, ""
    if sess == "previous":
        # No trading session today -> market holiday; don't republish old numbers
        state.set_flag(f"holiday_notice:{now:%Y-%m-%d}")  # the 23:45 self-audit cross-checks this
        cal, _, _ = calendar_block(nxt, 1)
        text = (header("🏖️", "PSX closed today", f"{now:%A, %d %B %Y}") + "\n"
                f"No trading session today (public holiday / market closure). Last close data is unchanged.\n\n"
                f"{section('📅', f'Next session · {nxt:%a %d %b}')}\n{cal}"
                + footer(cfg, ["PSX"]))
        return text, None, ""
    # the closing numbers (index closes, breadth, volume) come from scstrade's end-of-day tables, refreshed once
    # after the close (13 and 19 Nov 2026: still yesterday's at 16:50). Wait until both are today's: no card is
    # better than yesterday's numbers presented as today's. The brief retries every pass for 3 hours.
    act = scs.daily_activity()
    idx = fresh_indices(view)
    if not idx or not scs.activity_is_today(act, view):
        log.info("close brief waits: scstrade's end-of-day tables still show the previous session")
        return None, None, ""
    fipi_today = (state.snap("fipi_last") or {}).get("date") == f"{now:%Y-%m-%d}"
    caldata = calendar_data(nxt, 1)
    cal, _, _ = calendar_block(nxt, 1, caldata)
    st = state if fipi_today else _NoFipi(state)
    g = glance(idx, st, mk)
    long_text = (header("🔔", "PSX Closing Wrap", f"{now:%A, %d %B %Y}") + "\n"
            + (f"{section('⚡', 'At a glance')}\n{g}\n\n" if g else "")
            + f"{section('📈', 'Indices')}\n{psx_block(idx)}\n\n"
            + (f"{breadth_block(act)}\n\n" if act else "")
            + (f"{sector_block(view, act)}\n\n" if sector_block(view, act) else "") +
            f"{movers_block(view)}"
            + (f"\n\n{hl}" if (hl := highs_lows_block({r.get('company_code') for r in view})) else "")
            + (fipi_section(state) if fipi_today else
               "\n\n🌍 FIPI/LIPI for today will be posted as soon as NCCPL publishes it.")
            + f"\n\n{section('🏦', 'Rates · PKR')}\n{sbp_block(state.snap('sbp') or {})}\n"
            + (f"{macro_block(state, forex.open_market())}\n" if state.snap("cpi") else "") +
            f"\n{section('🌐', 'Global')}\n{global_block(mk, cfg)}\n\n"
            f"{section('📅', f'Next session · {nxt:%a %d %b}')}\n{cal}\n\n"
            f"{section('📰', 'Key headlines today')}\n{headlines_block(state, 10, 10)}"
            + footer(cfg, ["ClosingWrap", "KSE100"]))
    cards = None
    if cfg.get("brand", {}).get("cards", True):
        from .cards import close_cards
        hl = [x for x in (_sector_line(view, act), _movers_line(view), _volume_line(act)) if x]
        hl += [x for x in glance_lines(idx, st, mk) if not x.startswith("KSE-100")][:3]
        if not fipi_today:
            hl.append("Foreign/local investor flows (FIPI/LIPI) follow this evening")
        ctx = {"idx": idx, "view": view, "act": act, "sbp": state.snap("sbp") or {}, "cpi": state.snap("cpi"),
               "mk": mk, "fipi": state.snap("fipi_last") if fipi_today else None, "hist": scs.index_history(45),
               "intraday": (state.data.get("intraday") or {}).get(f"{now:%Y-%m-%d}"), **_sector_ctx(view, act),
               "sectors": _sector_rows_for_card(view, act), "headlines": card_headlines(cfg, state, 10, 8),
               "highlights": hl}
        k = _kse(idx)
        facts = ([f"KSE-100 closed at {k['kse_index_close']:,.0f}, {k['kse_index_change']:+,.0f} points, "
                  f"day range {k['kse_index_low']:,.0f} to {k['kse_index_high']:,.0f}"] if k else [])
        if act:
            up, dn = sum(1 for r in act if (r.get("trading_change") or 0) > 0), sum(1 for r in act if (r.get("trading_change") or 0) < 0)
            facts.append(f"{up} stocks advanced and {dn} declined; volume {sum(r.get('trading_vol') or 0 for r in act) / 1e6:,.0f} million shares")
        facts += [f"Sector {n}: {p:+.2f}% ({pts_:+.0f} index points)" for n, p, pts_ in sector_rows(view, act)[:4] + sector_rows(view, act)[-3:]]
        facts += hl
        pts = _ai_points(cfg, state, "a short 'Why the market moved today' explanation of today's PSX session", facts, view, mk)
        if pts:
            ctx["highlights"], ctx["highlights_title"] = pts, "Why the market moved"
        cards = _safe_card(close_cards, cfg, now, ctx)
    else:
        pts = []
    if not cfg.get("brand", {}).get("market60", True):
        return long_text, cards, brief_caption(cfg, f"<b>PSX Market Close</b> · {now:%A %d %b %Y}", state, 10, intro=pts)
    # Pipeline 2.0: the closing text (and so the WhatsApp copy) is the short 'Market in 60 Seconds'; the long wrap
    # is no longer sent. The album caption carries the same text when it fits Telegram's caption limit.
    text = market60(cfg, state, now, idx, view, act, pts, fipi_today, nxt, caldata)
    from .telegram import Sender
    cap = text if Sender.fits_caption(text) else brief_caption(
        cfg, f"<b>PSX Market in 60 Seconds</b> · {now:%A %d %b %Y}", state, 10, intro=pts)
    return text, cards, cap


def market60(cfg: dict, state: State, now: datetime, idx: list[dict], view: list[dict], act: list[dict],
             why: list[str], fipi_today: bool, nxt: datetime, caldata=None) -> str:
    """Pipeline 2.0 'PSX Market in 60 Seconds': the closing post written to be read and forwarded on WhatsApp
    (Umer copies our text into his groups). Short lines, numbers first, one idea per line."""
    k = _kse(idx)
    out = [header("📊", "PSX Market in 60 Seconds", f"{now:%A, %d %B %Y}")]
    if k:
        chg, close = k["kse_index_change"], k["kse_index_close"]
        pct = chg / (close - chg) * 100 if close != chg else 0
        out.append(f"<b>KSE-100: {close:,.0f}</b> ({chg:+,.0f} pts, {pct:+.2f}%)")
        out.append(f"Day range {k['kse_index_low']:,.0f} to {k['kse_index_high']:,.0f}")
    if act:
        up = sum(1 for r in act if (r.get("trading_change") or 0) > 0)
        dn = sum(1 for r in act if (r.get("trading_change") or 0) < 0)
        vol = sum(r.get("trading_vol") or 0 for r in act) / 1e6
        out.append(f"{up} stocks up, {dn} down · volume {vol:,.0f}m shares")
    if why:
        out += ["", "<b>Why it moved</b>"] + [f"• {esc(x)}" for x in why[:3]]
    pos, neg = w.contributors(view, 3)
    if pos or neg:
        fmt = lambda rows: ", ".join(f"{r['company_code']} {r['NetIndexPoint']:+.0f}" for r in rows) or "none"  # noqa: E731
        out += ["", f"Lifted the index: {esc(fmt(pos))} pts", f"Dragged it: {esc(fmt(neg))} pts"]
    secs = sector_rows(view, act)
    if len(secs) >= 2:
        out.append(f"Best sector: {esc(secs[0][0])} ({secs[0][1]:+.1f}%) · Worst: {esc(secs[-1][0])} ({secs[-1][1]:+.1f}%)")
    rows = [r for r in view if r.get("LDCP") and r.get("CurrentPrice")]
    rows.sort(key=lambda r: r["CurrentPrice"] / r["LDCP"])
    pc = lambda r: f"{r['company_code']} {(r['CurrentPrice'] / r['LDCP'] - 1) * 100:+.1f}%"  # noqa: E731
    if g := [r for r in reversed(rows[-3:]) if r["CurrentPrice"] > r["LDCP"]]:
        out.append("Top KSE-100 gainers: " + esc(", ".join(pc(r) for r in g)))
    if lo := [r for r in rows[:3] if r["CurrentPrice"] < r["LDCP"]]:
        out.append("Top KSE-100 losers: " + esc(", ".join(pc(r) for r in lo)))
    f = state.snap("fipi_last") if fipi_today else None
    if f and (net := (f.get("summary") or {}).get("FIPI", {}).get("net")) is not None:
        out.append(f"Foreign investors: net {'buyers' if net > 0 else 'sellers'} of ${abs(net):.2f}m")
    by_day, bcs = caldata or calendar_data(nxt, 1)
    boards = [c for codes in by_day.values() for c in codes]
    nl = []
    if boards:
        nl.append("results due from " + ", ".join(boards[:8]) + (f" and {len(boards) - 8} more" if len(boards) > 8 else ""))
    if bcs:
        nl.append(count(len(bcs), "payout ex-date"))
    if (m := w.next_mpc(state, now)) and (m - now.date()).days <= 7:
        nl.append(f"SBP rate decision {m:%a %d %b}")
    if nl:
        out += ["", f"<b>Next session ({nxt:%a %d %b})</b>: " + esc("; ".join(nl))]
    return "\n".join(out) + footer(cfg)


class _NoFipi:
    """State view that hides a stale FIPI snapshot from the closing 'at a glance'."""

    def __init__(self, state: State):
        self._s = state

    def snap(self, name, default=None):
        return None if name == "fipi_last" else self._s.snap(name, default)


def _releases(monday: datetime) -> list[tuple[str, str]]:
    """Regular data releases due in the week starting `monday`."""
    days = [monday + timedelta(days=i) for i in range(7)]
    out = [(f"{days[3]:%a %d %b}", "SBP forex reserves (weekly)"), (f"{days[4]:%a %d %b}", "PBS weekly SPI inflation")]
    if any(d.day <= 5 for d in days):
        out.append(("Early month", "CPI inflation for last month (PBS)"))
    if any(d.day in (15, 16) or (d + timedelta(days=1)).day == 1 for d in days):
        out.append(("15th / month-end", "Petrol & diesel price revision"))
    if any(15 <= d.day <= 20 for d in days):
        out.append(("Mid-month", "Current account & remittances (SBP)"))
    return out


def week_ahead(cfg: dict, state: State, mk: dict, view=None):
    now = now_pkt()
    closes = state.data["kse_closes"]
    week = ""
    wk = None
    cut = f"{now - timedelta(days=7):%Y-%m-%d}"
    recent = [(d, c) for d, c in closes.items() if d >= cut]
    prior = [(d, c) for d, c in closes.items() if d < cut]
    if recent and prior:
        a, b = prior[-1][1], recent[-1][1]
        wk = {"close": b, "chg": b - a, "pct": (b / a - 1) * 100}
        week = f"{arrow(b - a)} KSE-100 this week: <b>{b:,.0f}</b> ({b - a:+,.0f} | {(b / a - 1) * 100:+.2f}%)\n\n"
    monday = now + timedelta(days=(7 - now.weekday()) % 7 or 1)
    caldata = calendar_data(monday, 7)
    cal, _, _ = calendar_block(monday, 7, caldata)
    try:
        wk_evs = marketcal.events(monday.date(), 7, state, company=False)
    except Exception:  # noqa: BLE001
        log.exception("week ahead: market calendar failed")
        wk_evs = []
    rel = "\n".join(f"   • {esc(marketcal.line(e))}" for e in wk_evs) or (
        "   • SBP reserves: every Thursday\n   • PBS SPI (weekly inflation): every Friday")
    review = week_review_block(state, now)
    text = (header("📅", "PSX Week in Review & Week Ahead", f"Week of {monday:%d %B %Y}") + "\n"
            + (f"{section('🔙', 'The week that was')}\n" if week or review else "")
            + f"{week.rstrip()}" + (f"\n{review}" if review else "") + ("\n\n" if week or review else "") +
            f"{section('🗓️', 'Corporate calendar (next 7 days)')}\n{cal}\n\n"
            f"{section('🏦', 'Rates snapshot')}\n{sbp_block(state.snap('sbp') or {})}\n\n"
            + (f"{section('🧭', 'Macro · Inflation · MPC · Open market')}\n{macro_block(state, forex.open_market())}\n\n"
               if state.snap("cpi") or state.snap("mpc") else "") +
            f"{section('🔁', 'Economic calendar (expected = the usual release day)')}\n{rel}\n\n"
            f"{section('🌐', 'Global')}\n{global_block(mk, cfg)}\n\n"
            + (f"{board}\n<i>Scored automatically when official CPI / SBP decisions are released.</i>\n\n"
               if (board := _scoreboard(state)) else "") +
            f"{section('📰', 'Biggest stories of the last 36h')}\n{headlines_block(state, 36, 10)}"
            + footer(cfg, ["WeekAhead", "KSE100"]))
    cards = None
    if cfg.get("brand", {}).get("cards", True):
        from .cards import DOWN, UP, week_cards
        hist = scs.index_history(45)
        gain, lose, flows = week_movers(state, now)
        cut_d = (now - timedelta(days=7)).date()
        this_wk = [r for r in hist if r["date"].date() > cut_d]
        before = [r for r in hist if r["date"].date() <= cut_d]
        if this_wk and before:  # official PSX history: the week's change doesn't depend on our own records
            a, b = before[-1]["kse_index_close"], this_wk[-1]["kse_index_close"]
            wk = {"close": b, "chg": b - a, "pct": (b / a - 1) * 100}
        closes_wk = [r["kse_index_close"] for r in this_wk]
        strip = [("Week high", f"{max(closes_wk):,.0f}", None), ("Week low", f"{min(closes_wk):,.0f}", None)] \
            if closes_wk else []
        if flows:
            tot = sum(flows)
            strip.append(("Foreign flow", f"{tot:+.1f}m $", UP if tot > 0 else DOWN))
        if this_wk:
            strip.append(("Sessions", str(len(this_wk)), None))
        hl = [x for x in glance_lines(scs.indices(), state, mk) if not x.startswith(("KSE-100", "Foreigners"))]
        if sig := w.rate_signal(state.snap("sbp") or {}):
            hl.append(sig)
        if board := _scoreboard(state):
            hl += ["Forecast scoreboard: " + " · ".join(re.sub(r"^\d+\.\s*", "", ln) for ln in board.split("\n")[1:3])]
        ahead = []
        key = marketcal.rows([e for e in wk_evs if e["kind"] in ("holiday", "policy", "auction", "global")])
        if (nxt := w.next_mpc(state, now)) and 7 <= (nxt - monday.date()).days <= 14:
            key.append((f"{nxt:%a %d %b}", "SBP monetary policy decision (MPC), the week after"))
        ahead.append(("Key dates", key[:6]))
        by_day, bcs = caldata
        ahead.append(("Results expected · board meetings",
                      [(d, ", ".join(c[:9]) + (f" +{len(c) - 9} more" if len(c) > 9 else "")) for d, c in by_day.items()][:5]))
        ahead.append(("Payouts · ex-dates", [(f"{r['date']:%a %d %b}", f"{r['company_code']}  {_payout(r)}")
                                                  for r in bcs[:5]]))
        ahead.append(("Data releases", marketcal.rows([e for e in wk_evs if e["kind"] in ("data", "fuel")])[:6]
                      or _releases(monday)))
        ctx = {"hist": hist[-22:], "week": wk, "week_label": f"Week ending {now:%d %b %Y}", "week_strip": strip,
               "week_gain": gain, "week_lose": lose, "week_highlights": hl,
               "ahead": ahead, "ahead_label": f"Week of {monday:%d %b %Y}"}
        facts = ([f"KSE-100 this week: {wk['close']:,.0f}, {wk['chg']:+,.0f} points ({wk['pct']:+.2f}%)"] if wk else [])
        facts += [f"Top gainer {c} {p:+.1f}%" for c, p in gain[:3]] + [f"Top loser {c} {p:+.1f}%" for c, p in lose[:3]]
        if flows:
            facts.append(f"Foreign investors net {sum(flows):+.2f} million USD over {len(flows)} sessions")
        facts += hl + [f"{d}: {t}" for title_, rows in ahead for d, t in rows][:12]
        pts = _ai_points(cfg, state, "'The big picture': a short weekly note on what drove PSX this week and what "
                         "matters in the week ahead", facts, None, mk)
        if pts:
            ctx["week_highlights"], ctx["highlights_title"] = pts, "The big picture"
        cards = _safe_card(week_cards, cfg, now, ctx)
        from .cards import street_card
        if cards and (sc := _safe_card(street_card, cfg, now, street_ctx(state))):
            cards.append(sc)
    head = f"<b>PSX Week in Review and Week Ahead</b> · week of {monday:%d %b}"
    return text, cards, brief_caption(cfg, head, state, 36,
                                      intro=(ctx.get("week_highlights") if cards and ctx.get("highlights_title") else None))


def midday(cfg: dict, state: State, mk: dict, view=None):
    """12:30 PKT pulse: where the market stands mid-session, where the volume is, news so far."""
    now = now_pkt()
    view = view or scs.kse100_view()
    if not view:
        return None, None, ""
    cur, pre = view[0].get("CurrentIndex"), view[0].get("PreIndex")
    if not cur or not pre or w.view_session(view, state, now) == "previous":
        return None, None, ""  # market closed today (holiday) - skip
    # the all-stock table is yesterday's until about 16:15: breadth from the live KSE-100, no volume figures
    act, full = scs.live_activity(view)
    chg = cur - pre
    up = sum(1 for r in act if (r.get("trading_change") or 0) > 0)
    dn = sum(1 for r in act if (r.get("trading_change") or 0) < 0)
    vol = sum(r.get("trading_vol") or 0 for r in act)
    gl = [f"KSE-100 at {cur:,.0f}, {'up' if chg > 0 else 'down'} {abs(chg):,.0f} pts ({chg / pre * 100:+.2f}%)",
          (f"{up} stocks up · {dn} down · {vol / 1e6:,.0f}m shares traded so far" if full
           else f"KSE-100 stocks: {up} up · {dn} down")]
    secs = sector_rows(view, act)
    if secs:
        gl.append(f"Leading: {secs[0][0]} ({secs[0][2]:+.0f} pts) · Lagging: {secs[-1][0]} ({secs[-1][2]:+.0f} pts)")
    hours = max(now.hour - 6, 3)
    text = (header("🕐", "PSX Midday Pulse", f"{now:%A, %d %B %Y} · {now:%H:%M} PKT") + "\n"
            + f"{section('⚡', 'At a glance')}\n" + "\n".join(f"• {esc(x)}" for x in gl) + "\n\n"
            + (f"{breadth_block(act)}\n\n" if act and full else "")
            + (f"{sector_block(view, act)}\n\n" if secs else "")
            + f"{movers_block(view)}\n\n"
            + f"{section('📰', 'News so far today')}\n{headlines_block(state, hours, 8)}"
            + footer(cfg))
    cards = None
    if cfg.get("brand", {}).get("cards", True):
        from .cards import midday_cards
        hl = [x for x in (_sector_line(view, act), _movers_line(view), _volume_line(act) if full else "") if x]
        ctx = {"view": view, "act": act if full else [], "idx": fresh_indices(view), "sbp": state.snap("sbp") or {}, "cpi": state.snap("cpi"),
               "hist": scs.index_history(45),
               "mk": mk, "intraday": (state.data.get("intraday") or {}).get(f"{now:%Y-%m-%d}"), **_sector_ctx(view, act),
               "sectors": _sector_rows_for_card(view, act), "headlines": card_headlines(cfg, state, hours, 8),
               "highlights": hl}
        pts = _ai_points(cfg, state, "a short 'What is driving the market so far today' midday note", gl + hl, view, mk)
        if pts:
            ctx["highlights"], ctx["highlights_title"] = pts, "What is driving the market"
        cards = _safe_card(midday_cards, cfg, now, ctx)
    else:
        pts = []
    head = f"<b>PSX Midday Pulse</b> · {now:%A %d %b} · {now:%H:%M} PKT"
    return text, cards, brief_caption(cfg, head, state, hours, intro=pts)


def opening(cfg: dict, state: State, mk: dict, view=None):
    """~10:00 PKT: how the session opened (first 30 minutes)."""
    now = now_pkt()
    view = view or scs.kse100_view()
    if not view:
        return None, None, ""
    cur, pre = view[0].get("CurrentIndex"), view[0].get("PreIndex")
    if not cur or not pre or w.view_session(view, state, now) == "previous":
        return None, None, ""  # market closed today (holiday)
    act, full = scs.live_activity(view)  # KSE-100 live; the all-stock table is yesterday's until ~16:15
    chg = cur - pre
    intra = (state.data.get("intraday") or {}).get(f"{now:%Y-%m-%d}") or {}
    pts = intra.get("pts") or []
    hl = []
    if pts:
        first = pts[0][1]
        hl.append(f"First reading {pts[0][0]}: {first:,.0f} ({first - pre:+,.0f} pts vs yesterday's close)")
    hl += [x for x in (_sector_line(view, act), _movers_line(view), _volume_line(act) if full else "") if x]
    text = (header("🔔", "PSX Opening Bell", f"{now:%A, %d %B %Y} · {now:%H:%M} PKT") + "\n"
            f"KSE-100 at <b>{cur:,.0f}</b> ({chg:+,.0f} pts, {chg / pre * 100:+.2f}%)\n"
            + "\n".join(f"• {esc(x)}" for x in hl) + footer(cfg))
    cards = None
    if cfg.get("brand", {}).get("cards", True):
        from .cards import opening_cards
        ctx = {"view": view, "act": act if full else [], "idx": fresh_indices(view), "intraday": intra, "hist": scs.index_history(45),
               **_sector_ctx(view, act),
               "highlights": hl}
        cards = _safe_card(opening_cards, cfg, now, ctx)
    return text, cards, brief_caption(cfg, f"<b>PSX Opening Bell</b> · {now:%A %d %b} · {now:%H:%M} PKT", state, 4, 2)


def results(cfg: dict, state: State, mk: dict, view=None):
    """Results-season tracker (evening): today's results, EPS vs last year, season tally."""
    now = now_pkt()
    today = now.date()
    rows = [r for r in scs.results() if r.get("date") and r["date"].date() == today]
    if not rows:
        return None, None, ""
    kse = {r.get("company_code") for r in (view or scs.kse100_view())}
    by: dict[str, dict] = {}
    for r in rows:
        c = r.get("company_code") or ""
        b = by.setdefault(c, {"code": c, "per": "", "eps": "", "pay": [], "raw": r})
        if (r.get("bm_quarter_number") or "").strip():
            fy = (r.get("bm_quarter_number") or "").strip().upper().startswith("FY")
            b.update(per=r["bm_quarter_number"].strip(), raw=r,
                     eps=((r.get("bm_eps_cum") if fy else r.get("bm_eps_quarter")) or r.get("bm_eps_quarter") or "").strip())
        for k, lab in (("bm_dividend", "Div"), ("bm_bonus", "Bonus"), ("bm_right_per", "Right")):
            if (r.get(k) or "").strip() and f"{lab} {r[k].strip()}" not in b["pay"]:
                b["pay"].append(f"{lab} {r[k].strip()}")
    items = sorted(by.values(), key=lambda b: (b["code"] not in kse, b["code"]))
    n_kse = sum(1 for b in items if b["code"] in kse)
    if n_kse == 0 and len(items) < 5:
        return None, None, ""  # quiet day: nothing worth a tracker post
    # Same period last year from each company's results history (all companies, not only KSE-100)
    from . import earnings
    assessed = w._assess_all([b["raw"] for b in items if b["per"]][:40])
    try:  # today's prices for every stock (the all-stock table only once it is today's; else the live sources)
        act = {r["company_code"]: r for r in scs.live_activity(wide=True)[0] if r.get("company_code")}
    except Exception:  # noqa: BLE001
        act = {}

    def move(code):
        r = act.get(code) or {}
        c, ch = r.get("trading_close"), r.get("trading_change")
        return ch / (c - ch) * 100 if c and ch is not None and c - ch else None

    season = state.data.setdefault("season", {})
    for b in items:
        if (a := assessed.get(b["code"])) and a["yoy"] is not None:
            season[b["code"]] = {"d": f"{today}", "per": b["per"], "eps": a["eps"], "prev": a["eps_ly"],
                                 "yoy": a["yoy"] * 100, "kse": b["code"] in kse}
    cutoff = f"{today - timedelta(days=60)}"
    for c in [c for c, v in season.items() if v["d"] < cutoff]:
        del season[c]
    table = []
    for b in items:
        a = assessed.get(b["code"])
        eps = f"EPS {a['eps']:.2f} vs {a['eps_ly']:.2f}" if a and a["eps_ly"] == a["eps_ly"] and a["eps"] == a["eps"] \
            else (f"EPS {b['eps']}" if b["eps"] else "")
        pm = move(b["code"])
        mid = " · ".join(x for x in (b["per"], eps, " ".join(b["pay"]), f"stock {pm:+.1f}%" if pm is not None else "") if x)
        if a and a["yoy"] is not None:
            right, sign = f"{a['yoy'] * 100:+.0f}%", a["yoy"]
        elif a and a["turnaround"]:
            right, sign = "Profit", 1
        elif a and a["to_loss"]:
            right, sign = "Loss", -1
        elif a and a["eps"] < 0:
            right, sign = "Still loss", -1
        else:
            right, sign = "", None
        table.append((b["code"], mid or "see filing", right, sign))
    grew = [(c, v["yoy"]) for c, v in season.items() if v.get("yoy") is not None]
    up = sum(1 for _, p in grew if p > 0)
    stats = [("Reported today", str(len(items)), None), ("KSE-100 names", str(n_kse), None),
             ("Payouts today", str(sum(1 for b in items if b["pay"])), None)]
    if grew:
        from .cards import DOWN, UP
        stats.append(("Season: EPS up", f"{up} of {len(grew)}", UP if up >= len(grew) - up else DOWN))
    hl = []
    today_yoy = sorted([(c, a["yoy"] * 100) for c, a in assessed.items() if a["yoy"] is not None], key=lambda x: -x[1])
    if today_yoy:
        hl.append(f"Strongest EPS growth today: {today_yoy[0][0]} {today_yoy[0][1]:+.0f}% vs last year")
        if today_yoy[-1][1] < 0:
            hl.append(f"Weakest: {today_yoy[-1][0]} {today_yoy[-1][1]:+.0f}% vs last year")
    agree = [c for c, a in assessed.items() if a["cls"] in earnings.GOOD and (move(c) or 0) >= 3]
    if agree:
        hl.append("Profit up strongly and the stock rose 3%+ today: " + ", ".join(agree[:8]))
    from . import expectations
    vs = [f"{c} {expectations.compare(state, c, a['label'], a).split(' expected')[0]}" for c, a in assessed.items()
          if expectations.compare(state, c, a["label"], a)]
    if vs:
        hl.append("Vs analysts' expected EPS: " + ", ".join(vs[:6]))
    pays = [b for b in items if b["pay"]]
    if pays:
        hl.append("Payouts announced: " + ", ".join(f"{b['code']} ({' '.join(b['pay'])})" for b in pays[:5]))
    if grew:
        hl.append(f"Season so far (last 60 days): {up} of {len(grew)} companies grew EPS vs last year")
    from . import season as _season
    try:  # the season by sector (3+ companies reported in the last 60 days)
        sec = _season.sector_lines(state)
    except Exception:  # noqa: BLE001
        sec = []
    if sec:
        hl.append("Best sector so far: " + sec[0])
    hl.append("EPS in Rs vs the same period last year (quarter for quarterly results, full year for annual).")
    text = (header("📊", "Results Tracker", f"{now:%A, %d %B %Y}") + "\n"
            + "\n".join(f"{esc(code)}: {esc(mid)}" + (f" ({esc(right)} YoY)" if right and "%" in right else "")
                        for code, mid, right, _ in table[:25])
            + ("\n\n<b>Season by sector</b> (last 60 days)\n" + "\n".join(esc(x) for x in sec) if sec else "")
            + footer(cfg))
    cards = None
    if cfg.get("brand", {}).get("cards", True):
        from .cards import results_card
        cards = _safe_card(lambda: [results_card(cfg, now, {"stats": stats, "rows": table, "highlights": hl})])
    links = [f"{esc(b['code'])}: {link(b['raw']['bm_PDFLink'], 'filing')}" for b in items[:6] if b["raw"].get("bm_PDFLink")]
    head = f"<b>Results Tracker</b> · {now:%A %d %b %Y}" + ("\n" + "\n".join(links) if links else "")
    from .telegram import Sender
    while links and not Sender.fits_caption(head + footer(cfg, compact=True)):
        links.pop()
        head = f"<b>Results Tracker</b> · {now:%A %d %b %Y}" + ("\n" + "\n".join(links) if links else "")
    return text, cards, head + footer(cfg, compact=True)


def macro(cfg: dict, state: State, mk: dict, view=None):
    """Monthly macro dashboard (sent right after the CPI release, or on demand)."""
    from .sources import markets

    now = now_pkt()
    s = state.snap("sbp") or {}
    g = (state.snap("cpi") or {}).get("general")
    pr = s.get("policy_rate")
    if not g and pr is None:
        return None, None, ""
    gm = markets.snapshot(["BZ=F"])
    hist = scs.index_history(45)
    tiles = []
    if g:
        tiles.append((f"CPI inflation ({g['month'][:3]})", f"{g['yoy']:.1f}%", None))
    if pr is not None:
        tiles.append(("SBP policy rate", f"{pr:.2f}%", None))
        if g:
            tiles.append(("Real policy rate", f"{pr - g['yoy']:+.1f}%", None))
    if r := s.get("reserves"):
        rh = list(((state.data.get("hist") or {}).get("reserves") or {}).values())
        chg = (r["sbp"] / rh[-5] - 1) * 100 if len(rh) >= 5 and rh[-5] else None
        tiles.append(("SBP reserves", f"${r['sbp'] / 1000:.2f}bn", chg))
    if u := s.get("usdpkr"):
        # SBP's own interbank rate history (recorded daily); shown as the rupee's move, so a weaker rupee is red
        ph = list(((state.data.get("hist") or {}).get("usdpkr") or {}).items())
        old = next((v for d, v in ph if d <= f"{(now - timedelta(days=30)).date()}"), None) if len(ph) >= 20 else None
        tiles.append(("USD/PKR · rupee 1M move", f"{u['m2m']:.2f}", (old / u["m2m"] - 1) * 100 if old else None))
    if len(hist) >= 5:
        a, b = hist[-22 if len(hist) >= 22 else 0]["kse_index_close"], hist[-1]["kse_index_close"]
        tiles.append(("KSE-100 (1 month)", f"{b:,.0f}", (b / a - 1) * 100))
    cpi_hist = []
    for k, v in ((state.data.get("hist") or {}).get("cpi") or {}).items():
        try:
            cpi_hist.append((datetime.strptime(k, "%Y-%m").strftime("%b %y"), v))
        except ValueError:
            continue
    hl = []
    if g:
        trend = "up" if g["yoy"] > g["prev_yoy"] else ("down" if g["yoy"] < g["prev_yoy"] else "unchanged")
        hl.append(f"Inflation {trend}: {g['yoy']:.1f}% in {g['month']} vs {g['prev_yoy']:.1f}% a month earlier "
                  f"(month on month {g['mom']:+.1f}%)")
        if pr is not None:
            real = pr - g["yoy"]
            hl.append(f"Real policy rate {real:+.1f}%: the policy rate is "
                      + ("above" if real > 0 else "below") + " inflation")
    if sig := w.rate_signal(s):
        hl.append(sig)
    if nxt := w.next_mpc(state, now):
        hl.append(f"Next SBP policy meeting: {nxt:%A %d %B} ({(nxt - now.date()).days} days)")
    from . import street
    if calls := street.pending_calls(state, "mpc", days=30):
        hl.append(f"Street calls for the MPC: {calls}")
    if (bz := gm.get("BZ=F")) and len(bz.get("hist") or []) >= 2:
        hl.append(f"Brent ${bz['last']:.2f}, {(bz['hist'][-1] / bz['hist'][0] - 1) * 100:+.1f}% over the month")
    label = (g["month"] if g else f"{now:%B %Y}") + f" · updated {now:%d %b}"
    text = (header("🧭", "Macro Dashboard", label) + "\n"
            + "\n".join(f"{esc(lab)}: <b>{esc(val)}</b>" for lab, val, _ in tiles) + "\n\n"
            + "\n".join(f"• {esc(x)}" for x in hl) + footer(cfg))
    cards = None
    if cfg.get("brand", {}).get("cards", True):
        from .cards import macro_card
        cards = _safe_card(lambda: [macro_card(cfg, now, {"tiles": tiles, "cpi_hist": cpi_hist[-10:],
                                                          "highlights": hl, "label": label})])
    return text, cards, f"<b>Macro Dashboard</b> · {esc(label)}" + footer(cfg, compact=True)


def street_ctx(state: State) -> dict:
    from . import street
    sc = state.data.get("street", {}).get("scores", {})
    rows = sorted([(b, s) for b, s in sc.items() if s["n"] >= 2],
                  key=lambda x: (-(x[1]["hits"] / x[1]["n"]), -x[1]["n"]))
    table = [(f"#{i}", b + (f" · CPI avg error {s['abs_err'] / s['cpi_n']:.2f}pp" if s.get("cpi_n") else ""),
              f"{s['hits']}/{s['n']} ({s['hits'] / s['n'] * 100:.0f}%)", None) for i, (b, s) in enumerate(rows[:8], 1)]
    pending = []
    if c := street.pending_calls(state, "cpi", days=20):
        pending.append(f"Next CPI, brokerage forecasts: {c}")
    if c := street.pending_calls(state, "mpc", days=30):
        pending.append(f"Next SBP decision, brokerage calls: {c}")
    return {"rows": table, "pending": [esc_free(p) for p in pending]}


def esc_free(s: str) -> str:
    import html as _h
    return _h.unescape(s)


_BROKER_SHORT = [(r"arif habib|\bahl\b", "AHL"), (r"\bakd\b", "AKD"), (r"js global", "JS Global"),
                 (r"topline", "Topline"), (r"taurus", "Taurus"), (r"darson", "Darson"), (r"\bbma\b", "BMA"),
                 (r"rafi", "Rafi"), (r"insight", "Insight"), (r"optimus", "Optimus"), (r"awt", "AWT"),
                 (r"stockintel|ahcml|al habib", "AHCML"), (r"sherman", "Sherman"), (r"chase", "Chase"),
                 (r"igi", "IGI"), (r"foundation", "Foundation"), (r"pearl", "Pearl"), (r"ismail iqbal", "Ismail Iqbal")]


def _broker_short(name: str) -> str:
    for rx, short in _BROKER_SHORT:
        if re.search(rx, name, re.I):
            return short
    return re.sub(r"\s+(securities|capital|limited|research|ltd\.?)\b", "", name, flags=re.I).strip()[:16]


def brokers(cfg: dict, state: State, mk: dict, view=None):
    """13:00 PKT: today's broker research headlines, credited (public notes listed on KSE Alert and Karachi Stocks)."""
    from .common import NewsItem
    from .sources import brokers as src

    now = now_pkt()
    notes = [r for r in src.reports() if r["date"].date() == now.date()]
    if len(notes) < 3:
        return None, None, ""
    order = {"daily": 0, "technical": 1, "company": 2}
    seen, items = set(), []
    for r in sorted(notes, key=lambda r: (order.get(r["kind"], 3), r["date"])):
        short = _broker_short(r["broker"])
        key = (short, r["kind"])
        if key in seen and r["kind"] != "company":
            continue  # e.g. AHL's technical note listed twice under two names
        seen.add(key)
        items.append({**r, "short": short})
    # brokerage forecasts (CPI, policy rate) feed the Street View scoreboard, credited to the broker
    from . import street
    street.capture([NewsItem(title=f"{r['broker']}: {r['title']}", url=r["url"], source=r["broker"]) for r in notes],
                   state)
    text = (header("", "Broker Views", f"{now:%A, %d %B %Y}") + "\n"
            + "\n".join(f"<b>{esc(i['short'])}</b>: {esc(i['title'])}" for i in items)
            + "\n\n<i>Views belong to the respective brokers.</i>" + footer(cfg))
    cards = None
    if cfg.get("brand", {}).get("cards", True):
        from .cards import broker_card
        cards = _safe_card(lambda: [broker_card(cfg, now, items[:8])])
    from .telegram import Sender
    lines = [f"<b>{esc(i['short'])}</b>: {esc(i['title'])}" for i in items[:8]]
    while True:
        cap = (f"<b>Broker Views</b> · {now:%A %d %b}\n\n" + "\n".join(lines)
               + "\n\nViews belong to the respective brokers. Compiled from their public research notes."
               + footer(cfg, compact=True))
        if Sender.fits_caption(cap) or len(lines) <= 2:
            return text, cards, cap
        lines.pop()


def _learn(cfg: dict, state: State, mk: dict, view=None):
    from . import learn
    return learn.build(cfg, state, mk, view)


BUILDERS = {"morning": morning, "opening": opening, "midday": midday, "close": close, "results": results,
            "macro": macro, "brokers": brokers, "week_ahead": week_ahead, "learn": _learn}


def due(cfg: dict, state: State, now: datetime, grace_hours: int = 3) -> list[str]:
    """Briefs whose scheduled time has passed today and haven't been sent yet."""
    out = []
    for name, b in cfg.get("briefs", {}).items():
        if now.weekday() not in b["days"]:
            continue
        h, m = parse_hhmm(b["time"])
        sched = now.replace(hour=h, minute=m, second=0, microsecond=0)
        if sched <= now <= sched + timedelta(hours=b.get("grace", grace_hours)) and state.data["briefs"].get(name) != f"{now:%Y-%m-%d}":
            out.append(name)
    return out
