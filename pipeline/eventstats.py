"""'What history says' (Umer, 5 Dec 2026): what PSX did after SBP rate cuts and hikes, big oil moves and sharp
rupee falls, 2008-2026. Public card on the main channel right after every SBP decision (watchers.sbp_changes).

BUILD (`python -m pipeline eventstats --build`, local only: needs data/history_long.csv.gz) -> pipeline/event_stats.json
(committed). Events: SBP changes from pf.data.POLICY (effective dates; entry = close of the session BEFORE, so a
decision announced the evening before is inside the window); Brent 20-day move +-15% and USD/PKR 20-day rise 4%+
(yfinance, first day, then 60 sessions apart). KSE-100 from scstrade index history; base = every session's forward
return. Sectors = equal-weight liquid stocks (Rs 2m+/day) of today's sector minus all liquid stocks, at 20 / 60
sessions; a sector "held" when n >= 8, |avg| >= 2 points, |t| >= 2 and the same sign in both halves of the events.

FINDINGS (5 Dec 2026): cuts later in an easing run (23, 5 cycles): KSE-100 +4.5% over 20 sessions (up 83%), +9.2%
over 60 (78%) vs any day +1.4% (61%) / +4.2% (65%); the FIRST cut of a run often came in a crisis (2009, 2011, 2020):
-3.4% over 20 sessions (2 of 5 up). Hikes later in a run: +0.1% / -2.4% (44% / 48% up). After cuts autos +11.4% and
cement +5.2% vs other liquid stocks over 60 sessions (both halves); cables, auto parts, glass lagged. Banks: -2.5%
after cuts, +1.0% after hikes (not significant). Oil +-15% and rupee -4% months: the market did what it does on any
day; no sector pattern survived except a few small ones that look like coincidence with rate cycles (not shown).
Overlapping windows within a cycle: the cases are not independent; say so on the card.
"""
from __future__ import annotations

import json
from pathlib import Path

from .common import esc, log

PATH = Path(__file__).with_name("event_stats.json")
H = (5, 20, 60)
_S: dict = {}


def stats() -> dict:
    if not _S and PATH.exists():
        _S.update(json.loads(PATH.read_text(encoding="utf-8")))
    return _S


# ---------------------------------------------------------------- build (local)
def build() -> dict:
    import warnings

    import numpy as np
    import pandas as pd

    from . import prices
    from .pf.data import POLICY
    from .sources import scs
    warnings.filterwarnings("ignore")
    raw = pd.read_csv(Path(__file__).parents[1] / "data" / "history_long.csv.gz", parse_dates=["date"])
    df = prices.adjust(raw)
    _, sectors = prices.universe()
    df["sector"] = df["sym"].map(sectors)
    df = df[df["sector"].fillna("") != ""]
    df["val"] = df["ac"] * df["v"]
    df["adtv"] = df.groupby("sym")["val"].transform(lambda s: s.rolling(20, min_periods=10).mean())
    ac = df.pivot(index="date", columns="sym", values="ac").sort_index()
    liq = df.pivot(index="date", columns="sym", values="adtv").reindex(ac.index) >= 2e6
    dates = ac.index
    kse = pd.Series({pd.Timestamp(r["date"].strftime("%Y-%m-%d")): r["kse_index_close"]
                     for r in scs.index_history(7300)}).sort_index()
    kd = kse.index
    fwd = {h: ac.shift(-h) / ac - 1 for h in H}
    sec_of = pd.Series(sectors)

    def market(days):
        out = {}
        for h in H:
            x = []
            for d in days:
                i = kd.searchsorted(pd.Timestamp(d)) - 1
                if 0 <= i and i + h < len(kd):
                    x.append(kse.iloc[i + h] / kse.iloc[i] - 1)
            x = np.array(x)
            out[str(h)] = {"avg": float(x.mean()) if len(x) else None, "up": float((x > 0).mean()) if len(x) else None,
                           "n": int(len(x))}
        return out

    def sectors_after(days):
        rows = []
        for d in days:
            i = dates.searchsorted(pd.Timestamp(d)) - 1
            if i < 0 or i + 5 >= len(dates):
                continue
            names = liq.iloc[i][liq.iloc[i]].index
            if len(names) < 40:
                continue
            rec = {}
            for h in (20, 60):
                if i + h >= len(dates):
                    continue
                r = fwd[h].iloc[i][names].dropna().clip(-0.9, 3)
                g = r.groupby(sec_of.reindex(r.index))
                m, c = g.mean(), g.count()
                rec.update({f"{s}|{h}": m[s] - r.mean() for s in m.index if c[s] >= 4})
            rows.append(rec)
        e = pd.DataFrame(rows)
        out = {}
        for col in e.columns:
            s, h = col.split("|")
            x = e[col].dropna()
            if len(x) < 8:
                continue
            a, b = x.iloc[:len(x) // 2], x.iloc[len(x) // 2:]
            t = float(x.mean() / (x.std(ddof=1) / np.sqrt(len(x)))) if x.std() > 0 else 0.0
            held = abs(x.mean()) >= 0.02 and abs(t) >= 2 and np.sign(a.mean()) == np.sign(b.mean())
            out.setdefault(s, {})[h] = {"avg": float(x.mean()), "beat": float((x > 0).mean()), "n": int(len(x)),
                                        "h1": float(a.mean()), "h2": float(b.mean()), "t": t, "held": bool(held)}
        return out

    pol = [(d, r) for d, r in POLICY]
    ev = {"cut": {"first": [], "later": []}, "hike": {"first": [], "later": []}}
    prev = None
    for (d0, r0), (d1, r1) in zip(pol, pol[1:]):
        k = "cut" if r1 < r0 else "hike"
        ev[k]["first" if prev != k else "later"].append(d1)
        prev = k
    res = {"built": f"{pd.Timestamp.now():%Y-%m-%d}", "period": f"{dates[0]:%Y}-{dates[-1]:%Y}",
           "base": {str(h): {"avg": float((kse.shift(-h) / kse - 1).mean()), "up": float(((kse.shift(-h) / kse - 1) > 0)
                                                                                      .sum() / (kse.shift(-h) / kse - 1).notna().sum())}
                    for h in H}}
    for k in ("cut", "hike"):
        alld = sorted(ev[k]["first"] + ev[k]["later"])
        res[k] = {"n": len(alld), "first": {"n": len(ev[k]["first"]), "dates": ev[k]["first"], "market": market(ev[k]["first"])},
                  "later": {"n": len(ev[k]["later"]), "market": market(ev[k]["later"])},
                  "all": {"market": market(alld)}, "sectors": sectors_after(alld),
                  "cycles": len(ev[k]["first"])}
    try:
        import yfinance as yf

        def big(tk, thr, up):
            s = yf.download(tk, start="2007-06-01", progress=False, auto_adjust=True)["Close"]
            s = (s.iloc[:, 0] if isinstance(s, pd.DataFrame) else s).dropna()
            r20 = s / s.shift(20) - 1
            hit = (r20 >= thr) if up else (r20 <= -thr)
            out, last = [], None
            for d in s.index[hit.fillna(False).values]:
                if last is None or (d - last).days > 87:
                    out.append(f"{d + pd.Timedelta(days=1):%Y-%m-%d}")
                    last = d
            return out
        for k, tk, thr, up in (("oil_up", "BZ=F", 0.15, True), ("oil_down", "BZ=F", 0.15, False),
                               ("pkr_down", "PKR=X", 0.04, True)):
            d = big(tk, thr, up)
            res[k] = {"n": len(d), "market": market(d), "sectors": sectors_after(d)}
    except Exception as e:  # noqa: BLE001
        log.warning("eventstats: oil / rupee events skipped (%s)", e)
    PATH.write_text(json.dumps(res, indent=1), encoding="utf-8")
    _S.clear()
    return res


# ---------------------------------------------------------------- live
def _name(s: str) -> str:
    from .season import _title
    short = {"Automobile Assembler": "Autos", "Automobile Parts & Accessories": "Auto parts",
             "Oil & Gas Exploration Companies": "E&P", "Oil & Gas Marketing Companies": "OMCs",
             "Inv. Banks / Inv. Cos. / Securities Cos.": "Inv. cos.", "Commercial Banks": "Banks",
             "Power Generation & Distribution": "Power", "Technology & Communication": "Technology",
             "Cable & Electrical Goods": "Cables", "Food & Personal Care Products": "Food",
             "Paper, Board & Packaging": "Packaging", "Glass & Ceramics": "Glass", "Pharmaceuticals": "Pharma",
             "Textile Composite": "Textiles", "Textile Spinning": "Spinning", "Engineering": "Engineering"}
    t = _title(s)
    return short.get(t, t)


def first_of_run(move: str, pr_old: float, snap_sbp: dict | None = None) -> bool:
    """Is this decision the first move in its direction (the previous change went the other way)?"""
    from .pf.data import policy_schedule
    sched = policy_schedule(snap_sbp)
    rates = [r for _, r in sched]
    # the last change that ended at the old rate
    for i in range(len(rates) - 1, 0, -1):
        if abs(rates[i] - pr_old) < 1e-9 and rates[i] != rates[i - 1]:
            prev = "cut" if rates[i] < rates[i - 1] else "hike"
            return prev != move
    return True


def rate_card(cfg: dict, move: str, first: bool, now) -> tuple[dict, str] | None:
    """(card spec, WhatsApp text) for 'What history says' after an SBP cut or hike."""
    S = stats()
    if not S or move not in S:
        return None
    e, base = S[move], S["base"]
    part = e["first" if first else "later"]
    m20, m60 = part["market"]["20"], part["market"]["60"]
    b20, b60 = base["20"], base["60"]
    word = "cut" if move == "cut" else "hike"
    which = (f"the first {word} after a run of {'hikes' if move == 'cut' else 'cuts'}" if first
             else f"a {word} that continues a run of {word}s")
    p = lambda x: f"{x * 100:+.1f}%"  # noqa: E731
    stats_ = [("KSE-100, 20 sessions", p(m20["avg"]), m20["avg"] * 100, f"rose {m20['up'] * 100:.0f}% of the time"),
              ("Next 60 sessions", p(m60["avg"]), m60["avg"] * 100, f"rose {m60['up'] * 100:.0f}% of the time"),
              ("Any 60 sessions", p(b60["avg"]), None, f"rose {b60['up'] * 100:.0f}% of the time")]
    held = sorted(((s, v["60"]) for s, v in e["sectors"].items() if "60" in v and v["60"]["held"]),
                  key=lambda z: -z[1]["avg"])
    def how(v):
        return (f"beat other liquid stocks after {v['beat'] * 100:.0f}% of {v['n']} {word}s" if v["avg"] > 0 else
                f"lagged other liquid stocks after {(1 - v['beat']) * 100:.0f}% of {v['n']} {word}s")
    rows = [(_name(s), how(v), p(v["avg"]), v["avg"] * 100) for s, v in held[:6]]
    banks = (e["sectors"].get("COMMERCIAL BANKS") or {}).get("60")
    if banks and not banks["held"]:
        rows.append(("Banks", f"no reliable pattern, {banks['n']} {word}s", p(banks["avg"]), None))
    n_cases = part["n"]
    kind = "easing" if move == "cut" else "tightening"
    if first:
        note = (f"Only {n_cases} first {word}s since 2008, one per {kind} cycle: a small sample"
                + ("; first cuts often came in a crisis (2009, 2011, 2020)." if move == "cut" else "."))
    else:
        note = (f"{n_cases} such {word}s in {e['cycles']} {kind} cycles since 2008. Moves within one cycle overlap, "
                "so the cases are not independent.")
    title = f"What history says: PSX after {which}"
    why = (note + " Sector figures cover all " + str(e["n"]) + f" {word}s and are shown only where the pattern held in "
           "both halves of the history. Past behaviour, not a forecast.")
    spec = {"theme": "economy", "kicker": "What history says · SBP decisions 2008-2026", "title": title,
            "stats": stats_, "rows_title": f"Sectors vs other liquid stocks, 60 sessions after SBP {word}s", "rows": rows,
            "why": why, "source": "PAKISTAN INVESTORS research: KSE-100 and PSX prices 2008-2026, SBP policy rate history"}
    from .style import footer, header
    lines = [header("📘", title, f"SBP decisions since 2008, {now:%d %b %Y}"),
             f"• KSE-100 over the next 20 sessions: {p(m20['avg'])} on average, up {m20['up'] * 100:.0f}% of the time",
             f"• Next 60 sessions: {p(m60['avg'])}, up {m60['up'] * 100:.0f}% of the time "
             f"(any 60 sessions: {p(b60['avg'])}, up {b60['up'] * 100:.0f}%)"]
    if rows:
        lines += ["", "<b>Sectors</b> (vs other liquid stocks, 60 sessions)"]
        lines += [f"• {esc(a)}: {esc(c)} ({esc(b)})" for a, b, c, _ in rows]
    lines += ["", esc(note) + " Past behaviour, not a forecast."]
    _ = b20
    return spec, "\n".join(lines) + footer(cfg)


def rate_alert(cfg: dict, move: str, pr_old: float, pr_new: float, snap_sbp: dict | None, now):
    """The Alert for the main channel (None when the stats file is missing)."""
    from .watchers import Alert
    try:
        first = first_of_run(move, pr_old, snap_sbp)
        out = rate_card(cfg, move, first, now)
    except Exception as e:  # noqa: BLE001
        log.warning("what history says: card failed (%s)", e)
        return None
    if not out:
        return None
    spec, text = out
    return Alert(text, 8, f"history:sbp:{pr_new}", tags=["SBP", "History"], extra={"card": spec})
