"""Daily swing scanner (private research, admin chat only).

Runs once per session after the close:
1. brings the price database up to date (prices.update_live)
2. finds today's signals for the rules that passed the backtest (live=True)
3. logs every signal and follows it until its holding period ends, measuring the
   result against similar-sized stocks exactly like the backtest does
4. sends a Swing Radar card (+ plain text copy) to the admin chat

The log lives in state/swing.json (with prices.csv.gz and meta.json); the workflow keeps
these in the Actions cache and an encrypted backup, because the signals are private.
"""
from __future__ import annotations

import json
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import pandas as pd

from . import backtest, earnings, edge, prices
from .common import ROOT, esc, log, now_pkt
from .signals import SIGNALS, detect, features
from .sources import scs

LOG_PATH = ROOT / "state" / "swing.json"
SPECS = backtest.SPECS
COST = backtest.DEFAULT_COST


# ---------------------------------------------------------------- state
def _load() -> dict:
    try:
        st = json.loads(LOG_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        st = {}
    st.setdefault("log", [])
    st.setdefault("done", {})
    return st


def _save(st: dict) -> None:
    cut = time.time() - 150 * 86400
    st["done"] = {k: v for k, v in st["done"].items() if v > cut}
    st["log"] = [e for e in st["log"] if e["status"] == "open" or e["date"] >= f"{now_pkt() - timedelta(days=400):%Y-%m-%d}"]
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp = LOG_PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(st, separators=(",", ":")), encoding="utf-8")
    tmp.replace(LOG_PATH)


def _signal(name: str, r: pd.Series, detail: str, **extra) -> dict:
    spec = SPECS[name]
    return {"id": f"{name}:{r['sym']}:{r['date']:%Y-%m-%d}", "sig": name, "kind": spec["kind"], "sym": r["sym"],
            "date": f"{r['date']:%Y-%m-%d}", "close": round(float(r["c"]), 2), "chg": round(float(r["chg"]), 4),
            "tier": r["tier"], "h": spec["h"], "detail": detail, "status": "open", **extra}


# ---------------------------------------------------------------- rules
def _price_signals(df: pd.DataFrame, sess: pd.Timestamp, min_adtv: float) -> list[dict]:
    out = []
    masks = detect(df, min_adtv)
    for name, spec in SIGNALS.items():
        if not spec.get("live"):
            continue
        for _, r in df[masks[name] & (df["date"] == sess)].iterrows():
            out.append(_signal(name, r, f"{r['chg'] * 100:+.1f}% today, closed at the {'upper' if r['chg'] > 0 else 'lower'} limit"))
    return out


def _history(syms: list[str]) -> dict[str, pd.DataFrame]:
    with ThreadPoolExecutor(6) as ex:
        rows = dict(zip(syms, ex.map(earnings.rows_for, syms)))
    return {s: earnings.classify(pd.DataFrame(r)) for s, r in rows.items() if r}


def _eps_text(h: pd.Series) -> str:
    if h.get("turnaround"):
        return f"back to profit (EPS {h['eps_q']:.2f} vs {h['eps_q_ly']:.2f} a year ago)"
    if h.get("to_loss"):
        return f"turned to a loss (EPS {h['eps_q']:.2f} vs {h['eps_q_ly']:.2f} a year ago)"
    if pd.notna(h.get("yoy_q")):
        return f"quarterly EPS {h['eps_q']:.2f} vs {h['eps_q_ly']:.2f} a year ago ({h['yoy_q'] * 100:+.0f}%)"
    return f"quarterly EPS {h['eps_q']:.2f}" if pd.notna(h.get("eps_q")) else "EPS not given"


def _results_signals(df: pd.DataFrame, sess: pd.Timestamp, since: pd.Timestamp, min_adtv: float, st: dict) -> list[dict]:
    """Results whose reaction session is today (announced today in market hours, or after the last session)."""
    sessions = sorted(df["date"].unique())
    today = df[df["date"] == sess].set_index("sym")
    todo = []
    for r in scs.results():
        sym, lab = (r.get("company_code") or "").strip(), earnings.norm_label(r.get("bm_quarter_number") or "")[0]
        if not r.get("date") or sym not in today.index or f"res:{sym}:{lab}" in st["done"]:
            continue
        d = pd.Timestamp(r["date"].strftime("%Y-%m-%d"))
        if d < since:
            continue
        ah = earnings.after_hours(r.get("bm_time") or "")
        react = next((s for s in sessions if (s > d if ah else s >= d)), None)
        if react == sess and today.at[sym, "adtv20"] >= min_adtv:
            todo.append((sym, lab))
    if not todo:
        return []
    hist = _history(sorted({s for s, _ in todo}))
    out = []
    for sym, lab in todo:
        st["done"][f"res:{sym}:{lab}"] = time.time()
        h = hist.get(sym)
        if h is None or h[h["label"] == lab].empty:
            continue
        h = h[h["label"] == lab].iloc[-1]
        r = today.loc[sym].copy()
        r["sym"] = sym
        react = float(r["chg"])
        detail = f"{lab} results: {_eps_text(h)}; stock {react * 100:+.1f}% on the day"
        if r.get("lock_up"):
            detail += " (closed at the upper limit, shares may be hard to buy at the open)"
        if h["cls"] in earnings.GOOD and react >= 0.03 and r["tier"] in earnings.EVENT_SIGNALS["results_momentum"]["tiers"]:
            out.append(_signal("results_momentum", r, detail, label=lab))
        if react >= 0.05:
            out.append(_signal("results_reaction", r, detail, label=lab))
        prev = h.get("prev_yoy_q")
        if pd.notna(h.get("yoy_q")) and pd.notna(prev) and h["yoy_q"] >= 0.2 and prev >= 0 and h["yoy_q"] - prev >= 0.3:
            out.append(_signal("earn_accel", r, f"{detail}; growth up from {prev * 100:+.0f}% last quarter", label=lab))
        if react <= -0.05 and earnings.EVENT_SIGNALS["results_drop"].get("live"):
            out.append(_signal("results_drop", r, detail, label=lab))
    return out


RESULT_LONGS = ("results_momentum", "results_reaction", "earn_accel")


def _chart_check(df: pd.DataFrame, sess: pd.Timestamp, new: list[dict]) -> None:
    """Tag each new results idea with the tested chart verdict (ta.py): confirm = stage 2 or relative strength
    top 30% (+6.5% to +8.1% vs similar stocks over 3 months, against +4.1% for all); weak = relative strength in the
    bottom half or price below the 200-day average (about 0%). Ideas stay logged and tracked either way."""
    from . import ta
    ideas = [e for e in new if e["sig"] in RESULT_LONGS]
    if not ideas:
        return
    f = ta.features(df.copy())
    today = f[f["date"] == sess].set_index("sym")
    for e in ideas:
        if e["sym"] not in today.index:
            continue
        r = today.loc[e["sym"]]
        rs = r.get("rs_rank")
        s2 = bool(r.get("stage2"))
        below = pd.notna(r.get("sma200")) and r["ac"] <= r["sma200"]
        if s2 or (pd.notna(rs) and rs >= 0.7):
            e["chart"] = "confirm"
            e["detail"] += (f"; chart confirms ({'stage 2 uptrend' if s2 else f'relative strength top {100 - rs * 100:.0f}%'}:"
                            " tested +6.5% to +8.1% vs similar stocks, against +4.1% for all)")
        elif (pd.notna(rs) and rs < 0.5) or below:
            e["chart"] = "weak"
            e["detail"] += ("; weak chart (" + ("relative strength bottom half" if pd.notna(rs) and rs < 0.5 else "below the 200-day average")
                            + "): tested about 0%, so skip this one")
        else:
            e["chart"] = "neutral"


def _pre_results(df: pd.DataFrame, sess: pd.Timestamp, min_adtv: float, st: dict) -> list[dict]:
    """Board meeting within ~5 sessions (7 calendar days) and the previous result was bad."""
    today = df[df["date"] == sess].set_index("sym")
    todo = {}
    for b in scs.board_meetings():
        sym = (b.get("company_code") or "").strip()
        if not b.get("date") or sym not in today.index or today.at[sym, "adtv20"] < min_adtv:
            continue
        d = pd.Timestamp(b["date"].strftime("%Y-%m-%d"))
        if sess < d <= sess + pd.Timedelta(days=7) and f"pre:{sym}:{d:%Y-%m-%d}" not in st["done"]:
            todo[sym] = (d, (b.get("bm_quarter_number") or "").strip())
    if not todo:
        return []
    hist = _history(sorted(todo))
    out = []
    for sym, (d, lab) in todo.items():
        st["done"][f"pre:{sym}:{d:%Y-%m-%d}"] = time.time()
        h = hist.get(sym)
        if h is None or h.empty:
            continue
        last = h.sort_values("date").iloc[-1]
        if last["cls"] not in earnings.BAD:
            continue
        r = today.loc[sym].copy()
        r["sym"] = sym
        what = f"{lab} results" if lab else "Board meeting"
        out.append(_signal("pre_results_risk", r, f"{what} on {d:%a %d %b}; last result ({last['label']}): {_eps_text(last)}",
                           meeting=f"{d:%Y-%m-%d}"))
    return out


def _spillover_signals(df: pd.DataFrame, sess: pd.Timestamp, min_adtv: float, st: dict,
                       sectors: dict[str, str]) -> list[dict]:
    """The day a sector's results this season first reach 2+ reported with 2 in 3 strong: a warning for the
    sector's liquid stocks that have not reported yet and whose board meeting is within 14 days
    (backtest: they lagged similar stocks by about 1.4% over the next 2 weeks). Once per sector per season."""
    today = df[df["date"] == sess].set_index("sym")
    sessions = sorted(df["date"].unique())
    window = sess - pd.Timedelta(days=edge.SEASON_DAYS)
    sec_of = {s: (sec or "").strip().upper() for s, sec in sectors.items()}

    def public(d, ah) -> pd.Timestamp | None:
        d = pd.Timestamp(pd.Timestamp(d).strftime("%Y-%m-%d"))
        return next((s for s in sessions if (s > d if ah else s >= d)), None)

    # sectors with a result that became public today (scs.results lists only the latest ~200 announcements,
    # so the season's full tally is built from each member's own history below)
    today_secs = set()
    for r in scs.results():
        sym = (r.get("company_code") or "").strip()
        if r.get("date") and sec_of.get(sym) and public(r["date"], earnings.after_hours(r.get("bm_time") or "")) == sess:
            today_secs.add(sec_of[sym])
    last_fire: dict[str, str] = {}
    for k in st["done"]:
        if k.startswith("spill:"):
            _, sec, d = k.split(":", 2)
            last_fire[sec] = max(last_fire.get(sec, ""), d)
    cand = sorted(sec for sec in today_secs if not last_fire.get(sec) or pd.Timestamp(last_fire[sec]) < window)
    if not cand:
        return []
    members = {sec: sorted(s for s, x in sec_of.items() if x == sec) for sec in cand}
    hist = _history(sorted({s for lst in members.values() for s in lst}))
    recent: dict[str, list[tuple]] = {}  # sector -> (sym, label, public-by-close date) this season
    for sec, syms in members.items():
        for sym in syms:
            h = hist.get(sym)
            if h is None or h.empty:
                continue
            for _, row in h.iterrows():
                pub = public(row["date"], bool(row.get("after_hours")))
                if pub is not None and window <= pub <= sess:
                    recent.setdefault(sec, []).append((sym, row["label"], pub))
    meetings: dict[str, tuple] = {}
    for b in scs.board_meetings():
        sym = (b.get("company_code") or "").strip()
        if b.get("date") and sym:
            d = pd.Timestamp(b["date"].strftime("%Y-%m-%d"))
            if sess < d <= sess + pd.Timedelta(days=14):
                meetings[sym] = (d, (b.get("bm_quarter_number") or "").strip())
    out = []
    for sec in cand:
        tally, seen = [], set()
        for sym, lab, pub in sorted(recent.get(sec, []), key=lambda t: t[2], reverse=True):
            h = hist[sym]
            row = h[h["label"] == lab]
            if sym in seen or row.empty or row.iloc[-1]["cls"] == "n/a":
                continue
            seen.add(sym)  # one announcement per company this season (the latest usable one)
            tally.append((sym, row.iloc[-1]["cls"], pub))

        def strong(items):
            return len(items) >= edge.MIN_PEERS and sum(c in earnings.GOOD for _, c, _ in items) / len(items) >= edge.PEER_SHARE

        n_good_all = sum(c in earnings.GOOD for _, c, _ in tally)
        log.info("peer spillover: %s has %d reported this season, %d strong", sec, len(tally), n_good_all)
        if not strong(tally):
            continue
        st["done"][f"spill:{sec}:{sess:%Y-%m-%d}"] = time.time()
        if strong([t for t in tally if t[2] < sess]):
            log.info("peer spillover: %s was already strong before today, no signal", sec)
            continue  # the tally was already strong before today: the signal day has passed
        reported = {sym for sym, _, _ in recent.get(sec, [])}
        good = [sym for sym, c, _ in tally if c in earnings.GOOD]
        n_good = len(good)
        for sym, sec2 in sec_of.items():
            if sec2 != sec or sym in reported or sym not in today.index or sym not in meetings:
                continue
            if today.at[sym, "adtv20"] < min_adtv:
                continue
            r = today.loc[sym].copy()
            r["sym"] = sym
            d, lab = meetings[sym]
            what = f"{lab} results" if lab else "Board meeting"
            detail = (f"{sec.title()}: {len(tally)} peers reported this season, {n_good} strong ({', '.join(good[:4])}); "
                      f"{what} on {d:%a %d %b}")
            out.append(_signal("peer_spillover", r, detail, meeting=f"{d:%Y-%m-%d}"))
    return out


def fresh(new: list[dict], logged: list[dict], sessions: list) -> list[dict]:
    """Drop repeats: the same rule on the same stock within its quiet period (as in the backtest)."""
    pos = {f"{pd.Timestamp(d):%Y-%m-%d}": i for i, d in enumerate(sessions)}
    last: dict[tuple, int] = {}
    for e in logged:
        k = (e["sig"], e["sym"])
        last[k] = max(last.get(k, -10**6), pos.get(e["date"], -10**6))
    ids = {e["id"] for e in logged}
    out = []
    for e in new:
        k, i = (e["sig"], e["sym"]), pos.get(e["date"], 0)
        if e["id"] in ids or i - last.get(k, -10**6) < SPECS[e["sig"]].get("gap", 1):
            continue
        last[k] = i
        out.append(e)
    return out


def _valuation_signals(df: pd.DataFrame, sess: pd.Timestamp, min_adtv: float) -> list[dict]:
    """Weekly (Friday): most expensive 20% of liquid stocks by trailing P/E whose last result showed EPS down 20%+."""
    from . import research
    res = earnings.classify(earnings.load_all(sorted(df["sym"].unique())))
    v = research.valuation(df, res)
    t = v[(v["date"] == sess) & (v["adtv20"] >= min_adtv) & v["pe"].notna()].copy()
    if len(t) < 50:  # too few stocks with a usable P/E: something is wrong with the data, skip
        log.warning("swing: only %d stocks with a P/E, valuation rule skipped", len(t))
        return []
    t["pct"] = t["pe"].rank(pct=True)
    out = []
    if t["date"].min() - df["date"].min() < pd.Timedelta(days=700):
        log.warning("swing: price history shorter than 2 years, valuation rule skipped until it is backfilled")
        return []
    for _, r in t[(t["pct"] >= 0.8) & (t["last_yoy"] <= -0.2)].iterrows():
        last = "turned to a loss" if r["last_yoy"] <= -1 else f"EPS {r['last_yoy'] * 100:+.0f}% vs a year ago"
        out.append(_signal("dear_worsening", r, f"P/E {r['pe']:.0f} on trailing 12-month EPS of Rs {r['ttm']:.2f} "
                           f"(most expensive fifth of liquid stocks); last result {last}"))
    return out


# ---------------------------------------------------------------- tracking
def _track(st: dict, df: pd.DataFrame, min_adtv: float) -> list[dict]:
    """Update open signals; close those whose holding period has ended. Returns newly closed."""
    ao = df.pivot_table(index="date", columns="sym", values="ao")
    ac = df.pivot_table(index="date", columns="sym", values="ac")
    info = df.set_index(["date", "sym"])[["tier", "adtv20"]]
    closed = []
    for e in st["log"]:
        if e["status"] != "open" or e["sym"] not in ac.columns:
            continue
        sig_d = pd.Timestamp(e["date"])
        rows = ac[e["sym"]].dropna()
        after = rows[rows.index > sig_d]
        if after.empty:
            continue  # entry is tomorrow's open
        entry_d = after.index[0]
        held = min(len(after), e["h"])
        exit_d = after.index[held - 1]
        entry = ao.at[entry_d, e["sym"]]
        ret = float(ac.at[exit_d, e["sym"]] / entry - 1)
        # same-size liquid stocks over the same window
        try:
            day = info.xs(sig_d, level="date")
            peers = day[(day["tier"] == e["tier"]) & (day["adtv20"] >= min_adtv)].index
        except KeyError:
            peers = []
        peers = [p for p in peers if p in ac.columns]
        base = float((ac.loc[exit_d, peers] / ao.loc[entry_d, peers] - 1).mean()) if peers else 0.0
        cost = COST.get(e["tier"], 0.013) if e["kind"] == "long" else 0.0
        e.update({"entry_date": f"{entry_d:%Y-%m-%d}", "held": int(held), "ret": round(ret, 4),
                  "base": round(base, 4), "edge": round(ret - cost - base, 4)})
        if held >= e["h"]:
            e["status"] = "closed"
            e["exit_date"] = f"{exit_d:%Y-%m-%d}"
            closed.append(e)
    return closed


# ---------------------------------------------------------------- output
def _pct(x: float) -> str:
    return f"{x * 100:+.1f}%"


def _track_record(name: str, stats: dict) -> str:
    s = stats.get(name)
    if not s:
        return ""
    months = {60: "3 months", 20: "1 month", 10: "2 weeks", 4: "the days before results"}.get(s["h"], f"{s['h']} sessions")
    if SPECS[name]["kind"] == "risk":
        return (f"{SPECS[name]['name']} ({s['verdict'].lower()}): {(1 - s['beat']) * 100:.0f}% of {s['n']} cases did worse "
                f"than similar stocks over {months}, typical gap {abs(s['med_edge']) * 100:.1f}%")
    return (f"{SPECS[name]['name']}: beat similar stocks by {s['edge'] * 100:.1f}% on average over {months} after costs "
            f"({s['n']} cases). Only {s['beat'] * 100:.0f}% beat them, so gains come from fewer, bigger winners; "
            f"1 in 10 lost {abs(s['p10']) * 100:.0f}% or more")


def plan_check(cfg: dict, open_: list[dict], new_longs: list[dict]) -> list[str]:
    """Turn the signals into the tested plan: equal slots, fixed holding period, results dates to watch."""
    slots = int(cfg.get("swing", {}).get("plan_slots", 10))
    held = {e["sym"]: e for e in open_}
    out = [f"Slots in use: {len(held)} of {slots} (the tested plan: equal amounts, up to {slots} ideas at once, "
           "each held for its rule's period, no stop-loss)."]
    free = slots - len(held)
    fresh = [e["sym"] for e in new_longs if e["sym"] not in held]
    if fresh:
        out.append(f"New today: {', '.join(fresh)}. " + (f"{min(free, len(fresh))} fit in free slots; " if free > 0 else
                   "no free slot: the test skipped ideas when all slots were full; ") + "the test bought at the next open.")
    ending = sorted((e["h"] - e["held"], e["sym"]) for e in held.values() if e["h"] - e["held"] <= 5)
    if ending:
        out.append("Holding period ends within a week: " + ", ".join(f"{s} ({n} sessions left)" for n, s in ending) + ".")
    try:
        today = pd.Timestamp(now_pkt().strftime("%Y-%m-%d"))
        soon = {}
        for b in scs.board_meetings():
            sym = (b.get("company_code") or "").strip()
            if sym in held and b.get("date"):
                d = pd.Timestamp(b["date"].strftime("%Y-%m-%d"))
                if today <= d <= today + pd.Timedelta(days=7):
                    soon[sym] = d
        if soon:
            out.append("Results due for open ideas: " + ", ".join(f"{s} on {d:%a %d %b}" for s, d in sorted(soon.items())) + ".")
    except Exception:  # noqa: BLE001  the plan check works without the calendar
        pass
    return out


def radar(cfg: dict, sess: pd.Timestamp, new: list[dict], st: dict, closed: list[dict]) -> tuple[list[bytes], str]:
    from .cards import swing_cards
    stats = backtest.load_stats().get("rules", {})
    longs = [e for e in new if e["kind"] == "long"]
    risks = [e for e in new if e["kind"] == "risk"]
    # one line per stock: merge rules that fired together (e.g. strong results + big reaction)
    def merge(items):
        by: dict[str, dict] = {}
        for e in items:
            if e["sym"] in by:
                by[e["sym"]]["names"].append(SPECS[e["sig"]]["name"])
            else:
                by[e["sym"]] = {**e, "names": [SPECS[e["sig"]]["name"]]}
        return list(by.values())
    longs, risks = merge(longs), merge(risks)
    open_ = sorted([e for e in st["log"] if e["status"] == "open" and e["kind"] == "long" and "held" in e],
                   key=lambda e: e["date"], reverse=True)
    done = [e for e in st["log"] if e["status"] == "closed"]
    used = sorted({e["sig"] for e in new})
    plan = plan_check(cfg, open_, [e for e in longs if e.get("chart") != "weak"])   # weak-chart ideas take no slot
    ctx = {"date": sess, "longs": longs, "risks": risks, "open": open_, "done": done, "closed_today": closed,
           "names": {k: v["name"] for k, v in SPECS.items()}, "plan": plan,
           "notes": [_track_record(n, stats) for n in used if _track_record(n, stats)]}
    cards = swing_cards(cfg, ctx)
    # plain text copy (caption of the first card is short; the full text follows as a message)
    lines = [f"<b>Swing Radar</b> · {sess:%a %d %b %Y} · private research", ""]
    if longs:
        lines.append("<b>Ideas to research</b>")
        lines += [f"{e['sym']} ({e['tier']} cap, Rs {e['close']:,.2f}): {' + '.join(e['names'])}. {esc(e['detail'])}." for e in longs]
        lines.append("")
    if risks:
        lines.append("<b>Caution</b>")
        lines += [f"{e['sym']} ({e['tier']} cap): {' + '.join(e['names'])}. {esc(e['detail'])}." for e in risks]
        lines.append("")
    if closed:
        lines.append("<b>Finished today</b>")
        lines += [f"{e['sym']}, {SPECS[e['sig']]['name']}: {_pct(e['ret'])} ({_pct(e['edge'])} vs similar stocks"
                  f"{' after costs' if e['kind'] == 'long' else ''})" for e in closed]
        lines.append("")
    if plan:
        lines.append("<b>Plan check</b>")
        lines += [esc(x) for x in plan]
        lines.append("")
    if ctx["notes"]:
        lines.append("<b>Track record</b>")
        lines += [esc(n) for n in ctx["notes"]]
        lines.append("")
    lines.append("Research only, not investment advice. Entry is assumed at the next open.")
    return cards, "\n".join(lines)


QUIET_FROM = "2026-12-28"   # ideas found from this session on were never sent, so their end is not sent either


def engines_state() -> dict:
    from . import engines
    return engines.load()


def _quiet_text(risks: list[dict], closed: list[dict], sess, hv: dict) -> str | None:
    from . import houseview
    done = [e for e in closed if e["kind"] == "long" and str(e.get("date", "")) < QUIET_FROM]
    if not risks and not done:
        return None
    L = []
    if risks:
        L += [f"<b>Be careful · {sess:%a %d %b %Y}</b>", ""]
        by: dict[str, list[dict]] = {}
        for e in risks:
            by.setdefault(e["sym"], []).append(e)
        L += [f"{x}: {' + '.join(SPECS[e['sig']]['name'] for e in es)}. {esc(es[0]['detail'])}." for x, es in by.items()]
        ours = houseview.split(list(by), hv)[1]
        L += ["", esc(houseview.ours_line(ours))] if ours else []
    if done:
        L += ([""] if L else []) + ["<b>Earlier ideas that reached the end of their holding period</b>"]
        L += [f"{e['sym']}, {SPECS[e['sig']]['name']}: {_pct(e['ret'])} ({_pct(e['edge'])} vs similar stocks after costs)" for e in done]
    return "\n".join(L + ["", "For information only, not investment advice."])


# ---------------------------------------------------------------- main
def active_rules(st: dict) -> dict[str, str]:
    """Rules the scanner may use now -> why not, for the others ('' = on).

    A rule is on only if it is marked live, its latest re-test verdict still qualifies, and its
    live track record has not failed (see _monitor)."""
    stats = backtest.load_stats().get("rules", {})
    out = {}
    for name, spec in SPECS.items():
        if not spec.get("live"):
            continue
        v = (stats.get(name) or {}).get("verdict", "")
        if v not in backtest.ACTIVE:
            out[name] = f"re-test verdict: {v or 'none'}"
        elif name in st.get("paused", {}):
            out[name] = st["paused"][name]
        else:
            out[name] = ""
    return out


def _band_ok(df: pd.DataFrame, sess: pd.Timestamp) -> bool:
    """PSX price limits are coded from history (10% since Jun 2024). If several stocks moved beyond the
    limit today, PSX has probably changed it: circuit-based rules pause until the code is updated."""
    d = df[(df["date"] == sess) & (df["c"] > 20)]
    beyond = (d["chg"].abs() > d["limit"] + 0.012).sum()
    return beyond < 3


def _monitor(st: dict, notes: list[str]) -> None:
    """Live track record per rule. Warn when it falls short of the backtest; pause a rule that keeps failing."""
    paused = st.setdefault("paused", {})
    for name, spec in SPECS.items():
        if not spec.get("live") or name in paused:
            continue
        done = [e["edge"] for e in st["log"] if e["sig"] == name and e["status"] == "closed"]
        if len(done) < 20:
            continue
        avg = sum(done) / len(done)
        failing = avg < 0 if spec["kind"] == "long" else avg > 0
        if not failing:
            continue
        if len(done) >= 40 and abs(avg) >= 0.01:
            paused[name] = f"paused: live record {avg * 100:+.1f}% vs similar stocks over {len(done)} cases"
            notes.append(f"{spec['name']} is now PAUSED: after {len(done)} live cases it did {avg * 100:+.1f}% vs "
                         "similar stocks, the opposite of the backtest.")
        else:
            notes.append(f"Watch: {spec['name']} has done {avg * 100:+.1f}% vs similar stocks over {len(done)} live "
                         "cases, weaker than the backtest. It pauses itself if this continues to 40 cases.")


def _positions() -> dict:
    """The owner's saved positions (/bought), from the news loop's state on the public 'state' branch: they sit in
    its sealed part, opened with the bot token. {} when unavailable; only used to mark 'you hold it' on cards."""
    try:
        import json as _json
        import os as _os

        from .common import http
        from .pf import decrypt
        repo = _os.getenv("GITHUB_REPOSITORY") or "4umr/psx-news-pipeline"
        r = http().get(f"https://raw.githubusercontent.com/{repo}/state/state.json", timeout=30)
        blob = r.json().get("_private") if r.status_code == 200 else None
        return (_json.loads(decrypt(blob)).get("my_pos") or {}) if blob else {}
    except Exception:  # noqa: BLE001
        return {}


def engines_only(cfg: dict, dry: bool = False, force: bool = True) -> None:
    """Only the two-engine portfolio + the calls file (menu 'swing --engines'): the day's card again, without
    re-running the rest of the scan (which would repeat its other messages)."""
    from . import callwatch, engines
    from .telegram import Sender
    s = Sender(dry)
    raw = prices.update_live(now_pkt())
    if raw.empty or raw.attrs.get("stale"):
        s.send_admin("<b>Two-engine portfolio</b>\nPrices could not be loaded completely; nothing decided. It retries.")
        return
    sess = raw["date"].max()
    df = prices.adjust(raw)
    engines.run(cfg, df, sess, s, force, positions=_positions())
    callwatch.export(_load(), sess)


def calls_only(cfg: dict, dry: bool = False) -> None:
    """Only the value swing calls + the calls file (menu 'swing --calls')."""
    from . import callwatch, swingcall
    from .telegram import Sender
    s = Sender(dry)
    raw = prices.update_live(now_pkt())
    if raw.empty or raw.attrs.get("stale"):
        s.send_admin("<b>Value swing calls</b>\nPrices could not be loaded completely; nothing decided. It retries.")
        return
    sess, st = raw["date"].max(), _load()
    swingcall.scan(cfg, prices.adjust(raw), sess, s, st, True)
    if not dry:
        _save(st)
    callwatch.export(st, sess)


def cycle_only(cfg: dict, dry: bool = False) -> None:
    """Only the teacher's dividend cycle card + the calls file (menu 'swing --cycle')."""
    from . import callwatch, cycle
    from .telegram import Sender
    s = Sender(dry)
    raw = prices.update_live(now_pkt())
    if raw.empty or raw.attrs.get("stale"):
        s.send_admin("<b>Dividend cycle</b>\nPrices could not be loaded completely; nothing decided. It retries.")
        return
    sess, st = raw["date"].max(), _load()
    cycle.scan(cfg, prices.adjust(raw), sess, s, st, True)
    if not dry:
        _save(st)
    callwatch.export(st, sess)


def scan(cfg: dict, dry: bool = False, force: bool = False) -> None:
    from .telegram import Sender
    sw = cfg.get("swing", {})
    if not sw.get("enabled", True):
        return
    min_adtv = float(sw.get("min_adtv", 10e6))
    now = now_pkt()
    s = Sender(dry)
    started_fresh = not LOG_PATH.exists()
    raw = prices.update_live(now)
    if raw.empty:
        log.warning("swing: no price data")
        s.send_admin("<b>Swing scanner check</b>\nNo price data could be loaded today (scstrade). It retries automatically.")
        return
    if raw.attrs.get("stale"):
        s.send_admin("<b>Swing scanner check</b>\nToday's prices could not be loaded completely (scstrade). "
                     "The database was not changed; the next run retries.")
        return
    sess = raw["date"].max()
    st = _load()
    if st.get("price_check") != f"{sess:%Y-%m-%d}":
        try:  # second source: PSX's own closing file must agree with what was stored (once per session)
            warn = prices.cross_check(raw)
            if warn is not None:  # None = PSX's file not out yet: try again on the next run
                if warn:
                    s.send_admin("<b>Swing scanner check</b>\n" + esc(warn))
                st["price_check"] = f"{sess:%Y-%m-%d}"
                _save(st)
        except Exception:  # noqa: BLE001
            log.exception("swing: price cross-check failed")
    if st.get("last_scan") == f"{sess:%Y-%m-%d}" and not force:
        log.info("swing: session %s already scanned", sess.date())
        return
    if sess < pd.Timestamp(now.strftime("%Y-%m-%d")) - pd.Timedelta(days=4) and not force:
        log.info("swing: latest session %s is old (holiday?), nothing to scan", sess.date())
        return
    notes: list[str] = []
    if started_fresh:
        notes.append("Swing log started fresh (no saved data was found). Earlier open ideas, if any, are not tracked.")
    n_today = int((raw["date"] == sess).sum())
    if n_today < 250:
        notes.append(f"Only {n_today} stocks have prices for {sess:%d %b}; the data source may be incomplete today.")
    meta = prices.meta(sorted(raw["sym"].unique()))
    if sum(1 for m in meta.values() if m.get("shares")) < 0.8 * raw["sym"].nunique():
        notes.append("Company share counts are missing for many stocks (PSX pages); size groups may be wrong today.")
    df = features(prices.adjust(raw), meta)
    on = active_rules(st)
    if not _band_ok(df, sess):
        for name in ("lower_lock", "upper_lock2"):
            if name in on and not on[name]:
                on[name] = "paused today: PSX price limit looks different from 10%"
        notes.append("Several stocks moved beyond the 10% price limit today: has PSX changed the limit? "
                     "Circuit-based rules are paused until the code is checked.")
    use = {k for k, why in on.items() if not why}
    if not use:
        notes.append("All swing rules are switched off (re-test verdicts or live record). No new signals until one qualifies again.")
    since = pd.Timestamp(st.get("last_scan") or sorted(df["date"].unique())[-2])
    new: list[dict] = []
    groups = [("price rules", lambda: _price_signals(df, sess, min_adtv)),
              ("results rules", lambda: _results_signals(df, sess, since, min_adtv, st))]
    if "pre_results_risk" in use:
        groups.append(("pre-results rule", lambda: _pre_results(df, sess, min_adtv, st)))
    if "peer_spillover" in use:
        sectors = raw.attrs.get("sectors") or prices.universe()[1]
        groups.append(("peer spillover rule", lambda: _spillover_signals(df, sess, min_adtv, st, sectors)))
    if "dear_worsening" in use and (sess.dayofweek == 4 or force):
        groups.append(("valuation rule", lambda: _valuation_signals(df, sess, min_adtv)))
    for label, part in groups:
        try:
            new += part()
        except Exception as e:  # noqa: BLE001  one failing source must not stop the scan
            log.exception("swing: %s failed", label)
            notes.append(f"{label} failed today ({type(e).__name__}); the other rules still ran.")
    new = [e for e in new if e["sig"] in use]
    new = fresh(new, st["log"], sorted(df["date"].unique()))
    try:  # chart check on the results ideas (tested 2012-2026: a strong chart doubles the edge, a weak one cancels it)
        _chart_check(df, sess, new)
    except Exception as e:  # noqa: BLE001
        log.exception("swing: chart check failed")
        notes.append(f"Chart check on results ideas failed today ({type(e).__name__}).")
    st["log"].extend(new)
    try:
        closed = _track(st, df, min_adtv)
    except Exception as e:  # noqa: BLE001
        log.exception("swing: tracking failed")
        notes.append(f"Tracking of open ideas failed today ({type(e).__name__}).")
        closed = []
    _monitor(st, notes)
    off = [f"{SPECS[k]['name']}: {why}" for k, why in on.items() if why]
    log.info("swing: %s, %d new signals, %d closed, rules off: %s", sess.date(), len(new), len(closed), off or "none")
    if not sw.get("send_ideas", True) and not force:
        # 28 Dec 2026 (houseview.py): ideas are logged and followed; only warnings and the end of ideas sent earlier go out
        from . import houseview
        text = _quiet_text([e for e in new if e["kind"] == "risk"], closed, sess, houseview.build(st, engines_state(), {}))
        if text:
            s.send_admin(text)
    elif new or closed or sess.dayofweek == 4 or force:
        cards, text = radar(cfg, sess, new, st, closed)
        for i, png in enumerate(cards, 1):
            s.send_admin_photo(png, "Swing Radar" if i == 1 else "", name=f"swing_{i}")
        if off:
            text += "\n\n<b>Rules switched off</b>\n" + "\n".join(esc(x) for x in off)
        s.send_admin(text)
    try:  # live paper test of the model portfolios that tested best (modelpf.py); frozen 14 Dec 2026 for Core 20
        from . import modelpf
        if (cfg.get("model_pf") or {}).get("enabled", True):
            modelpf.run(df, sess, s, force)
    except Exception as e:  # noqa: BLE001
        log.exception("swing: model portfolios failed")
        notes.append(f"Model portfolio update failed today ({type(e).__name__}).")
    try:  # trade cards: follow-up of earlier cards, then today's ready setups (tradecard.py)
        from . import tradecard
        tradecard.scan(cfg, df, sess, s, st, min_adtv, force)
    except Exception as e:  # noqa: BLE001
        log.exception("swing: trade cards failed")
        notes.append(f"Trade cards failed today ({type(e).__name__}).")
    try:  # Conviction Stack: tested results calls (conviction.py)
        from . import conviction
        conviction.scan(cfg, df, sess, s, st, force)
    except Exception as e:  # noqa: BLE001
        log.exception("swing: conviction stack failed")
        notes.append(f"Conviction Stack failed today ({type(e).__name__}).")
    try:  # trap watch: rallies fuelled by margin money or futures (smartmoney.py, docs/smart-money.md)
        from . import smartmoney
        smartmoney.scan(cfg, df, sess, s, st, force)
    except Exception as e:  # noqa: BLE001
        log.exception("swing: smart money watch failed")
        notes.append(f"Trap watch failed today ({type(e).__name__}).")
    try:  # two-engine portfolio (engines.py): month-end decisions, every call re-stated daily, paper record
        from . import engines
        engines.run(cfg, df, sess, s, force, positions=_positions())
    except Exception as e:  # noqa: BLE001
        log.exception("swing: two-engine portfolio failed")
        notes.append(f"Two-engine portfolio failed today ({type(e).__name__}).")
    try:  # value swing calls: the swing setup that survived the test (swingcall.py, docs/swing-calls.md)
        from . import swingcall
        swingcall.scan(cfg, df, sess, s, st, force)
    except Exception as e:  # noqa: BLE001
        log.exception("swing: value swing calls failed")
        notes.append(f"Value swing calls failed today ({type(e).__name__}).")
    try:  # teacher's dividend cycle cards (cycle.py): buy after the ex-date drop, sell back at the pre-dividend price
        from . import cycle
        cycle.scan(cfg, df, sess, s, st, force)
    except Exception as e:  # noqa: BLE001
        log.exception("swing: dividend cycle failed")
        notes.append(f"Dividend cycle cards failed today ({type(e).__name__}).")
    try:  # open trade cards + Conviction calls + two-engine calls for the news loop (callwatch.py, encrypted)
        from . import callwatch
        callwatch.export(st, sess)
    except Exception:  # noqa: BLE001
        log.exception("call watch export failed")
    try:  # monthly Top 20 / Avoid 20 from the prediction model (predict.py), scored at 21 / 63 sessions
        from . import predict
        predict.monthly(cfg, df, sess, s, force)
    except Exception:  # noqa: BLE001
        log.exception("monthly prediction list failed")
    try:  # the Money System paper portfolio + owner instructions (moneysys.py, docs/money-system.md)
        from . import moneysys
        moneysys.run(df, sess, s, st, cfg, force)
    except Exception as e:  # noqa: BLE001
        log.exception("swing: money system failed")
        notes.append(f"Money System failed today ({type(e).__name__}).")
    try:  # Core 20: the long-term core portfolio (core20.py, research/system/core_portfolio.py)
        from . import core20
        core20.run(cfg, df, sess, s, force)
    except Exception as e:  # noqa: BLE001
        log.exception("swing: core 20 failed")
        notes.append(f"Core 20 portfolio failed today ({type(e).__name__}).")
    if notes:
        s.send_admin("<b>Swing scanner check</b>\n" + "\n".join(esc(n) for n in notes))
    st["last_scan"] = f"{sess:%Y-%m-%d}"
    _save(st)


# ---------------------------------------------------------------- Sunday public cards (data only)
def _no_recent_filing(syms: list[str], days: int = 14) -> set[str]:
    from .sources import psx
    cut = f"{now_pkt() - timedelta(days=days):%Y-%m-%d}"
    with ThreadPoolExecutor(6) as ex:
        pages = dict(zip(syms, ex.map(psx.company, syms)))
    return {s for s, p in pages.items() if p is not None and not any(f["date"] >= cut for f in p["filings"])}


def weekly(cfg: dict, dry: bool = False, force: bool = False) -> None:
    """Sunday: 'Mid & small caps this week' + 'Results week ahead' to the public channel."""
    from .cards import _p, _col, weekly_cards
    from .telegram import Sender
    now = now_pkt()
    st = _load()
    week_id = f"{now:%G-W%V}"
    if st.get("weekly") == week_id and not force:
        log.info("weekly cards already posted for %s", week_id)
        return
    min_adtv = float(cfg.get("swing", {}).get("min_adtv", 10e6))
    raw = prices.update_live(now)
    meta = prices.meta(sorted(raw["sym"].unique()))
    df = features(prices.adjust(raw), meta)
    sessions = sorted(df["date"].unique())
    wk = pd.Series(sessions).dt.to_period("W")
    this_week = [s for s, w in zip(sessions, wk) if w == wk.iloc[-1]]
    if not this_week or (pd.Timestamp(now.strftime("%Y-%m-%d")) - pd.Timestamp(this_week[-1])).days > 6:
        log.info("weekly: no session this week")
        return
    end, start = pd.Timestamp(this_week[-1]), pd.Timestamp(sessions[sessions.index(this_week[0]) - 1])
    last = df[df["date"] == end].set_index("sym")
    prev = df[df["date"] == start].set_index("sym")["ac"]
    pool = last[(last["adtv20"] >= min_adtv) & last["tier"].isin(["Mid", "Small", "Micro"])].copy()
    pool["wk"] = (pool["ac"] / prev.reindex(pool.index) - 1) * 100
    pool = pool.dropna(subset=["wk"])
    big = last[last["tier"] == "Large"].copy()
    big_wk = ((big["ac"] / prev.reindex(big.index) - 1) * 100).dropna()
    up, down = int((pool["wk"] > 0).sum()), int((pool["wk"] < 0).sum())
    strip = [("Liquid mid & small", str(len(pool)), None), ("Up / down", f"{up} / {down}", None),
             ("Typical move", f"{pool['wk'].median():+.1f}%", _col(pool["wk"].median()))]
    if len(big_wk):
        strip.append(("Large caps typical", f"{big_wk.median():+.1f}%", _col(big_wk.median())))
    srt = pool.sort_values("wk")
    gain = [(s, float(v)) for s, v in srt["wk"][::-1].head(5).items() if v > 0]
    lose = [(s, float(v)) for s, v in srt["wk"].head(5).items() if v < 0]
    # trading value this week vs the 4 weeks before
    wk_rows = df[df["date"].isin(this_week)].groupby("sym")["val"].mean()
    before = df[(df["date"] < this_week[0]) & (df["date"] >= sessions[max(0, sessions.index(this_week[0]) - 20)])]
    usual = before.groupby("sym")["val"].mean()
    ratio = (wk_rows / usual).reindex(pool.index).dropna().sort_values(ascending=False)
    active = [(s, pool.at[s, "tier"], f"{x:.1f}x", (_p(pool.at[s, "wk"] / 100), _col(pool.at[s, "wk"])))
              for s, x in ratio.head(5).items() if x >= 1.5]
    movers = [s for s in pool.index if abs(pool.at[s, "wk"]) >= 15][:10]
    quiet = []
    if movers:
        for s in sorted(_no_recent_filing(movers), key=lambda s: -abs(pool.at[s, "wk"])):
            quiet.append((s, f"{pool.at[s, 'wk']:+.1f}% this week", "No company filing on PSX in the last 2 weeks. "
                          "Check the facts before acting on rumours.", f"Rs {pool.at[s, 'c']:,.2f}", pool.at[s, "wk"]))
    notes = ["Mid and small caps: stocks ranked 31st and below by market value, trading Rs 10m+ a day.",
             "Week = last close of the previous week to this week's close; dividends and bonuses included."]
    # Results week ahead: board meetings in the next 7 days for liquid stocks
    nxt = now + timedelta(days=(7 - now.weekday()) % 7 or 7)
    s0 = pd.Timestamp(nxt.strftime("%Y-%m-%d"))
    meetings = {}
    for b in scs.board_meetings():
        sym = (b.get("company_code") or "").strip()
        if not b.get("date") or sym not in last.index or last.at[sym, "adtv20"] < min_adtv:
            continue
        d = pd.Timestamp(b["date"].strftime("%Y-%m-%d"))
        if s0 <= d < s0 + pd.Timedelta(days=7):
            meetings[sym] = min(meetings.get(sym, d), d)
    cal, n_more = [], 0
    if meetings:
        with ThreadPoolExecutor(6) as ex:
            last_res = dict(zip(meetings, ex.map(lambda s: earnings.assess(s), meetings)))
        order = sorted(meetings, key=lambda s: (meetings[s], -(last.at[s, "mcap"] if pd.notna(last.at[s, "mcap"]) else 0)))
        for s in order:
            a = last_res.get(s)
            txt, chg = "no earlier result found", ""
            if a and pd.notna(a["eps"]):
                txt = f"{a['label']}: EPS {a['eps']:.2f}" + (f" vs {a['eps_ly']:.2f}" if pd.notna(a["eps_ly"]) else "")
                if a["yoy"] is not None:
                    chg = (f"{a['yoy'] * 100:+,.0f}%" if abs(a["yoy"]) >= 1 else _p(a["yoy"]), _col(a["yoy"]))
                elif a["turnaround"]:
                    chg = ("Profit", _col(1))
                elif a["eps"] < 0:
                    chg = ("Loss", _col(-1))
            cal.append((f"{meetings[s]:%a %d}", s, txt, chg))
        n_more = max(0, len(cal) - 17)
    cal_notes = ["Board meeting dates from PSX notices; most are for quarterly results.",
                 "Last result = the latest announcement, compared with the same period a year earlier."]
    if n_more:
        cal_notes.insert(0, f"{n_more} more liquid companies also meet next week.")
    if meetings:  # strong quarters tend to repeat (PSX 2012-2026): say how many of next week's names had one
        strong = sum(1 for s in meetings if (last_res.get(s) or {}).get("cls") in earnings.GOOD)
        weak = sum(1 for s in meetings if (last_res.get(s) or {}).get("cls") in earnings.BAD)
        if strong or weak:
            cal_notes.append(f"{strong} of these had a strong last result and {weak} a weak one. On PSX (2012-2026) a strong "
                             "quarter was followed by another 41% of the time (23% for all companies); a weak one by "
                             "another weak quarter 36% of the time.")
    ctx = {"label": f"Week ending {end:%d %b %Y}", "strip": strip, "gain": gain, "lose": lose, "active": active,
           "quiet": quiet, "notes": notes, "calendar": cal, "cal_notes": cal_notes,
           "cal_label": f"Week of {s0:%d %b %Y}"}
    cards = weekly_cards(cfg, ctx)
    _, sectors = prices.universe()
    extra, problems = weekly_extras(cfg, df, last, this_week, end, start, now, min_adtv, sectors, force)
    cards = (cards + extra)[:10]  # Telegram albums hold up to 10 images
    caption = (f"<b>The week for PSX investors</b> · week ending {end:%d %b}\n"
               f"{len(cards)} cards: mid and small caps"
               + (f", results due next week ({len(cal)} liquid companies)" if cal else "")
               + (", market health, payouts and more" if extra else "") + "\nData only, not investment advice.")
    s = Sender(dry)
    if problems:
        s.send_admin("<b>Sunday cards check</b>\n" + "\n".join(esc(p) for p in problems))
    if s.send_album(cards, caption, name="weekly_midsmall"):
        st["weekly"] = week_id
        _save(st)


# ---------------------------------------------------------------- more Sunday cards (each optional and independent)
def _health(cfg, df: pd.DataFrame, min_adtv: float, this_week: list, end, start) -> bytes | None:
    from .cards import _col, market_health_card
    liq = df["adtv20"] >= min_adtv
    d = df[liq & df["sma200"].notna()]
    share = (d["ac"] > d["sma200"]).groupby(d["date"]).mean()
    share = share[share.index >= end - pd.Timedelta(days=365)]
    if share.empty:
        return None
    g = df.groupby("sym", sort=False)
    ll250 = g["al"].shift(1).groupby(df["sym"]).rolling(250, min_periods=230).min().reset_index(level=0, drop=True)
    in_week = df["date"].isin(this_week) & liq
    hi = df[in_week & (df["ac"] > df["hh250"])].groupby("sym")["chg"].size()
    lo = df[in_week & (df["ac"] < ll250)].groupby("sym")["chg"].size()
    last = df[(df["date"] == end) & liq].set_index("sym")["ac"]
    base = df[df["date"] == start].set_index("sym")["ac"]
    move = (last / base.reindex(last.index) - 1) * 100  # same week definition as the mid & small caps card
    wk_ret = lambda syms: [(s, float(move[s])) for s in syms if s in move.index and pd.notna(move[s])]  # noqa: E731
    highs = sorted(wk_ret(hi.index), key=lambda x: -x[1])[:4]
    lows = sorted(wk_ret(lo.index), key=lambda x: x[1])[:4]
    now = share.iloc[-1]
    month = share.iloc[-21] if len(share) > 21 else share.iloc[0]
    strip = [("Above 200-day avg", f"{now * 100:.0f}%", _col(now - 0.5)),
             ("A month ago", f"{month * 100:.0f}%", None),
             ("52-week highs", str(len(hi)), None), ("52-week lows", str(len(lo)), None)]
    notes = ["Above 50%: most stocks are in an uptrend. Index up but this down: fewer stocks carry it.",
             "Liquid stocks only (Rs 10m+ a day); % next to a stock = its move this week."]
    return market_health_card(cfg, {"label": f"Week ending {end:%d %b %Y}", "strip": strip, "series": share,
                                    "highs": highs, "lows": lows, "notes": notes})


def _payouts(cfg, last: pd.DataFrame, min_adtv: float, now) -> bytes | None:
    from .cards import payouts_card
    s0 = pd.Timestamp(now.strftime("%Y-%m-%d"))
    rows = []
    from .earnings import _pct
    try:  # face value per share from PSX's company pages (prices.meta), so the payout can be shown in rupees
        faces = {k: v.get("face_value") for k, v in json.loads(prices.META_PATH.read_text(encoding="utf-8")).items()}
    except Exception:  # noqa: BLE001
        faces = {}
    n_rs = 0
    for b in scs.book_closures():
        sym = (b.get("company_code") or "").strip()
        if not b.get("date") or not (s0 <= pd.Timestamp(b["date"]) < s0 + pd.Timedelta(days=15)):
            continue
        div = (b.get("bm_dividend") or "").strip()
        dtxt = f"Dividend {div}" if div else ""
        pct, fvl = _pct(div), faces.get(sym)
        if div and pct and fvl and sym in last.index and last.at[sym, "c"]:
            rs = pct / 100 * fvl  # % of face value -> rupees per share, and as a yield on today's price
            dtxt = f"Dividend Rs {rs:,.2f} ({rs / last.at[sym, 'c'] * 100:.1f}%)"
            n_rs += 1
        pay = " ".join(x for x in (dtxt,
                                    f"Bonus {b['bm_bonus'].strip()}" if (b.get("bm_bonus") or "").strip() else "",
                                    f"Right {b['bm_right_per'].strip()}" if (b.get("bm_right_per") or "").strip() else "") if x)
        if not pay:
            continue
        liquid = sym in last.index and last.at[sym, "adtv20"] >= min_adtv
        price = f"Rs {last.at[sym, 'c']:,.2f}" if sym in last.index else ""
        rows.append((not liquid, pd.Timestamp(b["date"]), sym, pay, price))
    if not rows:
        return None
    rows.sort(key=lambda r: (r[0], r[1]))
    shown = rows[:15]
    n_more = len(rows) - len(shown)
    notes = (["Cash dividends in rupees a share and as % of the price, from the announced % of face value and each "
              "company's face value on PSX."] if n_rs else []) +         (["Others: % of face value as announced (face value Rs 10 for most companies, not all)."] if n_rs < len(rows) else []) +         ["On the ex-date the price usually drops by about the payout."]
    if n_more:
        notes.insert(0, f"{n_more} more payouts (thinly traded stocks) are not shown.")
    return payouts_card(cfg, {"label": f"Next two weeks from {s0:%d %b %Y}",
                              "rows": [(f"{d:%a %d %b}", s, p, pr) for _, d, s, p, pr in sorted(shown, key=lambda r: r[1])],
                              "notes": notes})


def _sector_results(cfg, res: pd.DataFrame, sectors: dict, now) -> bytes | None:
    from .cards import _col, _p, sector_results_card
    since = pd.Timestamp(now.strftime("%Y-%m-%d")) - pd.Timedelta(days=7)
    r = res[pd.to_datetime(res["date"]) >= since].copy()
    if len(r) < 8:
        return None  # not results season
    r["sector"] = r["sym"].map(lambda s: (sectors.get(s) or "Other").strip().title())
    annual = r["kind"].isin(["FY", "CY"])
    r["g"] = r["yoy_cum"].where(annual, r["yoy_q"])
    eps, ly = r["eps_cum"].where(annual, r["eps_q"]), r["eps_cum_ly"].where(annual, r["eps_q_ly"])
    r["up"] = (r["g"] > 0) | ((eps > 0) & (ly < 0))
    r["down"] = (r["g"] < 0) | ((eps < 0) & (ly > 0))
    rows = []
    for sec, g in r.groupby("sector"):
        med = g["g"].median()
        rows.append((len(g), sec[:34], str(len(g)), f"{int(g['up'].sum())} / {int(g['down'].sum())}",
                     (_p(med) if pd.notna(med) else "-", _col(med) if pd.notna(med) else None)))
    rows.sort(key=lambda x: -x[0])
    up, down = int(r["up"].sum()), int(r["down"].sum())
    strip = [("Results this week", str(len(r)), None), ("Profit up", str(up), _col(1)), ("Profit down", str(down), _col(-1)),
             ("Typical change", _p(r["g"].median()), _col(r["g"].median()))]
    notes = ["Compared with the same quarter a year earlier (full year for annual results). Typical = median company.",
             "Back to profit counts as up, a new loss as down."]
    return sector_results_card(cfg, {"label": f"{since:%d %b} to {now:%d %b %Y}", "strip": strip,
                                     "rows": [x[1:] for x in rows], "notes": notes})


def _sector_values(cfg, v_now: pd.DataFrame, sectors: dict, min_adtv: float, end) -> bytes | None:
    from . import research
    from .cards import DOWN, UP, sector_value_card
    hist = research.load_sector_history()
    now_pe = research.sector_pe(v_now, sectors, min_adtv, weekly=False)
    if hist is None or now_pe.empty:
        return None
    t = research.sector_table(now_pe[["sector", "median", "count"]], hist)
    rows = []
    for _, r in t.iterrows():
        if pd.isna(r["cheaper_share"]):
            continue
        pct = r["cheaper_share"] * 100
        vs = ((f"cheaper than {100 - pct:.0f}% of weeks", UP) if pct <= 30 else
              (f"dearer than {pct:.0f}% of weeks", DOWN) if pct >= 70 else ("near usual", None))
        rows.append((r["sector"][:30], f"{r['pe']:.1f}", f"{r['usual']:.1f}", vs))
    if not rows:
        return None
    notes = ["P/E = price / last 12 months EPS; median of liquid stocks with profits. Usual = median since 2018.",
             "Low can mean cheap, or that profits are expected to fall. Split or bonus in the last two years: left out."]
    return sector_value_card(cfg, {"label": f"{end:%B %Y}", "rows": rows, "notes": notes})


def weekly_extras(cfg, df, last, this_week, end, start, now, min_adtv, sectors, force=False) -> tuple[list[bytes], list[str]]:
    """The extra Sunday cards; each one is skipped (with a note) if its data is missing or fails."""
    from . import research
    cards, notes = [], []
    res = None
    try:
        res = earnings.classify(earnings.load_all(sorted(df["sym"].unique())))
    except Exception as e:  # noqa: BLE001
        notes.append(f"results history unavailable ({type(e).__name__}): results and valuation cards skipped")
    jobs = [("market health", lambda: _health(cfg, df, min_adtv, this_week, end, start)),
            ("payouts", lambda: _payouts(cfg, last, min_adtv, now))]
    if res is not None:
        jobs.append(("results by sector", lambda: _sector_results(cfg, res, sectors, now)))
        if now.day <= 7 or force:  # first Sunday of the month
            jobs.append(("sector valuations",
                         lambda: _sector_values(cfg, research.valuation(df, res).query("date == @end"), sectors, min_adtv, end)))
    for name, job in jobs:
        try:
            if png := job():
                cards.append(png)
        except Exception as e:  # noqa: BLE001
            log.exception("weekly card %s failed", name)
            notes.append(f"{name} card skipped ({type(e).__name__})")
    return cards, notes
