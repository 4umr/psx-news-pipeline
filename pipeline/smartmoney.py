"""Smart money / trap alerts (Umer, 8 Dec 2026: "smart money traps individuals' money; track it so we never get
trapped; research how it actually works in the market and start alerts").

What the PSX data shows (docs/smart-money.md, research/smart_money/):
- Who is "smart"? NCCPL weekly flows by investor type and sector, 2019-2026: NO group's buying reliably led
  returns. Foreign investors were if anything contrarian: after heavy foreign selling the market did better over
  12 weeks than after heavy foreign buying (both halves). "Individuals buying while institutions sell" was not a
  trap at sector level. So following foreigners / institutions is NOT an edge on PSX.
- Where a trap shows: stocks up 15%+ in 20 sessions while deliverable futures open interest jumped (speculative
  leverage) lagged similar stocks afterwards (weak, both halves). Margin buying (MTS) into a rally was NOT a
  reliable warning, nor was falling or rising delivery. The alert is a warning (do not chase), never a short call.

Runs after the close inside swing.scan (needs the price database). Footprints from Karachi Stocks (Business
Recorder): MTS by stock and futures open interest by contract (history since April 2021)."""
from __future__ import annotations

import time
from datetime import timedelta

import pandas as pd

from .common import esc, log

RALLY = 0.15          # up 15%+ over 20 sessions
FUT_DAYS = 0.5        # futures open interest rose by 0.5+ days of average value traded over 20 sessions
H = 20                # follow-up horizon (sessions)
TESTED = {
    "rule": ("Tested 2021-2026 (99 stocks, 951 cases; next open; against similar liquid stocks): a 15%+ rally while "
             "futures open interest jumped lagged by 1.6% over 3 months, the typical case by 6.1%, only 36% beat "
             "similar stocks, both halves negative (2021-23 -1.6%, 2024-26 -1.6%), but 2025-26 about flat: a WEAK "
             "warning against chasing. Margin (MTS) buying into a rally was NOT a reliable warning (+1.6%): shown "
             "as context only."),
    "flows": ("Tested 2019-2026 (NCCPL weekly flows by investor type): following foreigners or institutions has "
              "NOT worked on PSX. After heavy foreign selling the market did better over the next 12 weeks than "
              "after heavy foreign buying (+9.3% vs +3.4%, both halves), and individuals buying while institutions "
              "sold was not a trap at sector level. Flows are shown as information, not a signal."),
    "delivery": ("Stocks where the least of the traded volume is delivered (day-trader stocks) lagged similar stocks "
                 "by 1.3% over 3 months (1 of 6 years positive): a weak warning."),
}

def _series(rows: list[dict], field: str) -> pd.Series:
    if not rows:
        return pd.Series(dtype=float)
    s = pd.DataFrame(rows).dropna(subset=[field])
    if s.empty:
        return pd.Series(dtype=float)
    s = s.groupby("date")[field].sum()
    s.index = pd.to_datetime(s.index)
    return s.sort_index()


def footprints(sym: str, sessions: list[pd.Timestamp]) -> dict:
    """MTS shares financed and futures OI (Rs) now and 20 sessions ago (latest value on or before each date)."""
    from .sources import khi
    frm, to = f"{sessions[0] - timedelta(days=10):%Y-%m-%d}", f"{sessions[-1]:%Y-%m-%d}"
    out = {}
    for key, rows, field in (("mts", khi.mts(sym, frm, to), "net_vol"), ("fut", khi.futures_oi(sym, frm, to), "oi_rs")):
        s = _series(rows, field)
        if s.empty:
            continue
        now = s[s.index <= sessions[-1]]
        then = s[s.index <= sessions[0]]
        if len(now) and len(then) and (sessions[-1] - now.index[-1]).days <= 5:
            out[key] = (float(then.iloc[-1]), float(now.iloc[-1]), f"{now.index[-1]:%Y-%m-%d}")
    return out


def candidates(df: pd.DataFrame, sess: pd.Timestamp, min_adtv: float = 2e6) -> pd.DataFrame:
    """Liquid stocks up RALLY+ over the last 20 sessions (adjusted closes), with 20-day average volume and value."""
    sessions = sorted(df["date"].unique())
    if len(sessions) < 22 or sessions[-1] != sess:
        return pd.DataFrame()
    d0 = sessions[-21]
    now = df[df["date"] == sess].set_index("sym")
    then = df[df["date"] == d0].set_index("sym")["ac"]
    recent = df[df["date"] > sessions[-21]]
    vol20 = recent.groupby("sym")["v"].mean()
    val20 = (recent["c"] * recent["v"]).groupby(recent["sym"]).mean()
    c = now.join(then.rename("ac0"), how="inner")
    c["ret20"] = c["ac"] / c["ac0"] - 1
    c["vol20"], c["val20"] = vol20, val20
    c = c[(c["ret20"] >= RALLY) & (c["adtv20"] >= min_adtv)]
    return c.assign(d0=d0)


def check(sym: str, row, sessions: list[pd.Timestamp]) -> dict | None:
    fp = footprints(sym, [pd.Timestamp(row["d0"]), sessions[-1]])
    why = {}
    if "mts" in fp and row["vol20"]:
        a, b, dt = fp["mts"]
        days = (b - a) / row["vol20"]
        why["mts"] = {"from": a, "to": b, "days": round(days, 2), "date": dt}   # context
    if "fut" in fp and row["val20"]:
        a, b, dt = fp["fut"]
        days = (b - a) / row["val20"]
        if days >= FUT_DAYS:
            why["fut"] = {"from": a, "to": b, "days": round(days, 2), "date": dt}
    return why if "fut" in why else None   # MTS alone was not a reliable warning: context only


def lines(sym: str, row, why: dict) -> str:
    s = f"<b>{esc(sym)}</b> up {row['ret20'] * 100:.0f}% in 20 sessions (close Rs {row['c']:,.2f})"
    parts = []
    if "fut" in why:
        f = why["fut"]
        parts.append(f"futures open interest Rs {f['from'] / 1e6:,.0f}m -> Rs {f['to'] / 1e6:,.0f}m "
                     f"(+{f['days']:.1f} days of value traded)")
    if "mts" in why:
        m = why["mts"]
        parts.append(f"margin (MTS) shares {m['from'] / 1e6:,.2f}m -> {m['to'] / 1e6:,.2f}m "
                     f"({m['days']:+.1f} days of volume; context)")
    return s + ": " + "; ".join(parts)


def record(book: list[dict]) -> str:
    done = [e for e in book if e.get("status") == "closed" and e.get("edge") is not None]
    if not done:
        return f"Live record: {len(book)} alerts so far, none 20 sessions old yet."
    worse = sum(e["edge"] < 0 for e in done)
    avg = sum(e["edge"] for e in done) / len(done) * 100
    return (f"Live record: {len(done)} alerts scored after 20 sessions: {worse} did worse than similar stocks "
            f"({worse / len(done) * 100:.0f}%), average {avg:+.1f}%.")


WHO = {"FIPI": "Foreign investors", "INDIVIDUALS": "Individuals", "MUTUAL FUNDS": "Mutual funds",
       "INSURANCE COMPANIES": "Insurance", "BANKS / DFI": "Banks / DFIs", "COMPANIES": "Companies",
       "BROKER PROPRIETARY TRADING": "Brokers' own trading", "NBFC": "NBFCs", "OTHER ORGANIZATION": "Other organisations"}


def flows_4w(end: pd.Timestamp) -> dict[str, float]:
    """Net buying (+) / selling (-) in US$ m by investor type over the last 4 weeks (NCCPL via scstrade; equities,
    the debt market left out). One request: a date range returns its total."""
    from .sources import scs
    rows = scs._post("FIPILIPI.aspx/loadfipisector", {"date1": f"{end - timedelta(days=27):%m/%d/%Y}",
                                                      "date2": f"{end:%m/%d/%Y}"})
    out: dict[str, float] = {}
    for r in rows or []:
        t = (r.get("FLTypeNew") or "").strip().upper()
        if t in WHO and "DEBT" not in (r.get("FLSectorName") or "").upper() and r.get("FLNetValueUSD") is not None:
            out[t] = out.get(t, 0.0) + float(r["FLNetValueUSD"])
    return out


def flows_text(f: dict[str, float]) -> str:
    if not f:
        return ""
    parts = [f"{WHO[k]} {'bought' if v >= 0 else 'sold'} ${abs(v):,.0f}m" for k, v in sorted(f.items(), key=lambda x: x[1])]
    return ("<b>Who bought and sold, last 4 weeks</b> (NCCPL, net, US$): " + "; ".join(parts) + ".\n" + esc(TESTED["flows"]))


def scan(cfg: dict, df: pd.DataFrame, sess: pd.Timestamp, sender, st: dict, force: bool = False) -> list[dict]:
    conf = cfg.get("smart_money") or {}
    if not conf.get("enabled", True):
        return []
    from . import swing
    from .sources import khi
    book = st.setdefault("smart", [])
    min_adtv = float((cfg.get("swing") or {}).get("min_adtv", 10e6))
    swing._track({"log": book}, df, min_adtv)
    day = f"{sess:%Y-%m-%d}"
    if st.get("smart_day") == day and not force:
        return []
    if not khi.enabled():
        return []
    sessions = sorted(df["date"].unique())
    c = candidates(df, sess, float(conf.get("min_adtv", 2e6)))
    hits, t0 = [], time.time()
    for sym, row in c.sort_values("ret20", ascending=False).iterrows():
        if time.time() - t0 > 180:
            log.warning("smart money: time limit, %d candidates left", len(c) - len(hits))
            break
        if any(e["sym"] == sym and e["status"] == "open" for e in book):
            continue   # one open alert per stock
        try:
            why = check(sym, row, sessions)
        except Exception as e:  # noqa: BLE001
            log.warning("smart money %s: %s", sym, e)
            continue
        if why:
            hits.append((sym, row, why))
            book.append({"id": f"smart:{sym}:{day}", "sym": sym, "date": day, "h": H, "kind": "risk",
                         "tier": row.get("tier", "Mid"), "status": "open", "close": round(float(row["c"]), 2),
                         "ret20": round(float(row["ret20"]), 4), "why": sorted(why), "ts": int(time.time())})
    st["smart_day"] = day
    flows = ""
    if sess.dayofweek == 4 or force:
        try:
            flows = flows_text(flows_4w(sess))
        except Exception as e:  # noqa: BLE001
            log.warning("smart money: flows %s", e)
    log.info("smart money: %d rallies checked, %d leveraged", len(c), len(hits))
    if hits or flows:
        text = ["<b>Trap watch: rallies with a futures build-up</b> · " + day, ""]
        text += [lines(s, r, w) for s, r, w in hits[: int(conf.get("max_per_day", 8))]] or ["No rally with a futures build-up today."]
        try:
            from . import houseview
            ours = houseview.split([h[0] for h in hits], houseview.load())[1]
            text += ["", esc(houseview.ours_line(ours))] if ours else []
        except Exception:  # noqa: BLE001
            log.exception("smart money: house view failed")
        text += ["", esc(TESTED["rule"]), esc(record(book))]
        if flows:
            text += ["", flows]
        text += ["A warning about chasing, not a sell or short call. Information only, not investment advice."]
        to_channel = conf.get("chat") == "channel"
        (sender.send if to_channel else sender.send_admin)("\n".join(text))
    return [h[0] for h in hits]
