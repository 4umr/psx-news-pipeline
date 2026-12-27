"""Dividend record of one company from its results announcements (scstrade, the same data the tests used):
cash dividend % of face value summed per fiscal year (interims + final), the latest full year against the
year before (skipped / cut / held / raised / resumed), raises in a row, years paid, per-share growth over five
years with bonus issues taken into account, and an interim dividend skipped at the latest quarter.

Definitions match the event study (docs/dividends-and-magnets.md, 8 Dec 2026): a year counts once its annual
result (FY / CY label) is out; 'skipped' = paid the year before, no cash dividend for the latest full year;
'cut' = below 2/3 of the year before; 'raised' = 10%+ above. Percentages are of face value, so a split between
two years keeps them comparable (face value and dividend per share fall together); a bonus issue does not, so
growth per ORIGINAL share multiplies later dividends by (1 + bonus %)."""
from __future__ import annotations

import pandas as pd

from .common import log

KINDS_ANNUAL = ("FY", "CY")
# Tested 2010-2026 (research/dividends_magnets/divma.py), shown next to each status.
# 60 sessions after the annual result, next open, vs same-size liquid stocks, before costs (about 0.75% a round
# trip); 1,695 annual results of liquid stocks 2010-2026, yardstick 0.0%.
TESTED: dict[str, str] = {
    "raised": "a 10%+ raise was followed by +2.5% vs similar stocks over 3 months (412 cases 2010-26, both halves "
              "+2.5 / +2.6%, 11 of 16 years, median -0.8%): a small edge, about +1.7% after costs",
    "streak3": "three raises in a row: +2.2% over 3 months (114 cases, median +1.9%, 56% beat similar stocks; weak)",
    "skipped": "a skip has NOT reliably hurt the price afterwards (113 cases: -11.2% in 2010-17, +3.2% since 2018); "
               "markets usually price the bad year in before the announcement",
    "none": "two years without a dividend: -2.3% vs similar stocks over 3 months (454 cases, both halves negative, "
            "4 of 12 years up): a weak warning",
    "cut": "a cut: -1.5% over 3 months (120 cases, not reliable: halves +2.0 / -2.5%)",
    "resumed": "resuming after a skip: +1.5% (114 cases, not reliable)",
    "held": "",
    "interim_skipped": "an interim skipped was not followed by a fall (235 cases, +1.6% over 3 months, not reliable)",
}


def years(rows: pd.DataFrame | list[dict]) -> list[dict]:
    """[{yy, label, date, cash, bonus, eps, final}] oldest first: one row per fiscal year whose annual result is out,
    plus the current year so far (final False)."""
    df = pd.DataFrame(rows) if not isinstance(rows, pd.DataFrame) else rows.copy()
    if df.empty or "yy" not in df:
        return []
    df = df.dropna(subset=["yy"]).copy()
    df["kind"] = df["kind"].replace({"1HY": "HY", "1H": "HY"})
    df["div"] = pd.to_numeric(df.get("div"), errors="coerce").fillna(0.0)
    df["bonus"] = pd.to_numeric(df.get("bonus"), errors="coerce").fillna(0.0)
    out = []
    for yy, g in df.sort_values("date").groupby("yy"):
        g = g.drop_duplicates(["kind"], keep="last")
        ann = g[g["kind"].isin(KINDS_ANNUAL)]
        last = (ann if len(ann) else g).iloc[-1]
        out.append({"yy": int(yy) + (2000 if yy < 100 else 0), "label": str(last.get("label", "")), "date": str(last["date"])[:10],
                    "cash": float(g["div"].sum()), "bonus": float(g["bonus"].sum()),
                    "eps": last.get("eps_cum") if pd.notna(last.get("eps_cum")) else None,
                    "final": bool(len(ann))})
    return sorted(out, key=lambda r: r["yy"])


def fill(ys: list[dict], sym: str) -> tuple[list[dict], bool]:
    """scstrade misses some interim dividends (HUBC paid Rs 6.50 in January 2022, listed as nothing for FY22): a finished
    year is only called unpaid when Karachi Stocks shows no cash for it either. (years, False when that could not be read)."""
    if not any(y["final"] and y["cash"] == 0 for y in ys[-7:]):
        return ys, True
    try:
        from .sources import khi
        k = {r["year"]: r["cash_pct"] for r in khi.dividends(sym)}
    except Exception as e:  # noqa: BLE001
        log.warning("dividend years of a company not confirmed: %s", type(e).__name__)
        k = {}
    return [dict(y, cash=k[y["yy"]]) if y["final"] and y["cash"] == 0 and k.get(y["yy"], 0) > 0 else y for y in ys], bool(k)


def record(rows, face: float | None = None, splits: list[str] | None = None, sym: str = "") -> dict:
    """Status of the latest full year and the history behind it. `splits` = ISO dates of share splits (price
    events that are not bonus issues): growth is only measured after the last one."""
    ys = fill(years(rows), sym)[0] if sym else years(rows)
    full = [y for y in ys if y["final"]]
    if len(full) < 2:
        return {}
    cur, prev = full[-1], full[-2]
    consecutive = cur["yy"] - prev["yy"] == 1
    status = None
    if consecutive:
        if cur["cash"] == 0 and prev["cash"] > 0:
            status = "skipped"
        elif cur["cash"] == 0:
            status = "none"
        elif prev["cash"] == 0:
            status = "resumed"
        elif cur["cash"] < prev["cash"] * 0.67:
            status = "cut"
        elif cur["cash"] > prev["cash"] * 1.1:
            status = "raised"
        else:
            status = "held"
    last_split = max(splits) if splits else ""
    comparable = [y for y in full if y["date"] > last_split] if last_split else full
    # raises in a row (strictly higher every year, consecutive years, no split in between)
    streak = 0
    for a, b in zip(comparable[::-1][1:], comparable[::-1]):
        if b["yy"] - a["yy"] == 1 and a["cash"] > 0 and b["cash"] > a["cash"]:
            streak += 1
        else:
            break
    paid = [y for y in full if y["cash"] > 0]
    # per-share growth over up to 5 years: a bonus issue gives more shares, so a later rupee dividend is worth
    # (1 + bonus) times as much per ORIGINAL share
    growth = None
    win = comparable[-6:]
    if len(win) >= 4 and win[0]["cash"] > 0 and win[-1]["cash"] > 0:
        f = 1.0
        for y in win[1:]:
            f *= 1 + y["bonus"] / 100
        n = win[-1]["yy"] - win[0]["yy"]
        if n > 0:
            growth = {"from": win[0]["yy"], "to": win[-1]["yy"],
                      "cagr": ((win[-1]["cash"] * f / win[0]["cash"]) ** (1 / n) - 1) * 100}
    so_far = ys[-1] if ys and not ys[-1]["final"] else None
    return {"status": status, "cur": cur, "prev": prev, "streak": streak, "paid": len(paid), "years": len(full),
            "since": full[0]["yy"], "growth": growth, "so_far": so_far, "face": face,
            "interim": interim_skip(rows)}


def interim_skip(rows) -> dict | None:
    """Latest result is an interim (1Q / HY / 3Q) with no cash dividend while the same quarter a year earlier paid."""
    df = pd.DataFrame(rows) if not isinstance(rows, pd.DataFrame) else rows.copy()
    if df.empty or "kind" not in df:
        return None
    df = df.dropna(subset=["yy"]).sort_values("date")
    df["kind"] = df["kind"].replace({"1HY": "HY", "1H": "HY"})
    last = df.iloc[-1]
    if last["kind"] not in ("1Q", "HY", "3Q"):
        return None
    ly = df[(df["kind"] == last["kind"]) & (df["yy"] == last["yy"] - 1)]
    d_now = float(pd.to_numeric(last.get("div"), errors="coerce") or 0) if pd.notna(last.get("div")) else 0.0
    d_ly = float(pd.to_numeric(ly.iloc[-1]["div"], errors="coerce")) if len(ly) and pd.notna(ly.iloc[-1]["div"]) else 0.0
    if d_ly > 0 and d_now == 0:
        return {"label": str(last.get("label", "")), "date": str(last["date"])[:10], "ly_pct": d_ly}
    return None


def _rs(pct: float, face: float | None) -> str:
    return f"{pct:g}% (Rs {pct * face / 100:,.2f})" if face else f"{pct:g}%"


def lines(rec: dict) -> list[str]:
    """Plain sentences for cards, the AI dossier and the note."""
    if not rec:
        return []
    face, cur, prev = rec.get("face"), rec["cur"], rec["prev"]
    L = []
    words = {"skipped": "SKIPPED the cash dividend", "cut": "CUT the cash dividend", "raised": "RAISED the cash dividend",
             "held": "kept the cash dividend about the same", "resumed": "RESUMED cash dividends",
             "none": "paid no cash dividend (none the year before either)"}
    if rec.get("status"):
        s = (f"Dividend {cur['label']}: {words[rec['status']]}" if rec["status"] == "none" else
             f"Dividend {cur['label']}: {words[rec['status']]}: {_rs(cur['cash'], face)} for the year vs "
             f"{_rs(prev['cash'], face)} in {prev['label']}"
             + (f" ({(cur['cash'] / prev['cash'] - 1) * 100:+.0f}%)" if rec["status"] in ("raised", "cut", "held") else ""))
        if rec["status"] == "skipped" and cur.get("eps") is not None:
            s += " despite a profit" if cur["eps"] > 0 else " (a loss year)"
        if TESTED.get(rec["status"]):
            s += f". History: {TESTED[rec['status']]}"
        L.append(s)
    if rec.get("interim"):
        i = rec["interim"]
        s = f"Interim dividend skipped at {i['label']} ({i['date']}): the same quarter last year paid {_rs(i['ly_pct'], face)}"
        if TESTED.get("interim_skipped"):
            s += f". History: {TESTED['interim_skipped']}"
        L.append(s)
    s = f"Cash dividend in {rec['paid']} of {rec['years']} years since {rec['since']}"
    if rec["streak"] >= 2:
        s += f"; raised {rec['streak']} years in a row"
        if rec["streak"] >= 3 and TESTED.get("streak3"):
            s += f" (history: {TESTED['streak3']})"
    g = rec.get("growth")
    if g:
        s += f"; per-share dividend growth {g['cagr']:+.1f}% a year {g['from']}-{g['to']} (bonus shares counted)"
    L.append(s)
    if rec.get("so_far") and rec["so_far"]["cash"] > 0:
        L.append(f"This year so far ({rec['so_far']['label']}): {_rs(rec['so_far']['cash'], face)} in interim dividends")
    return L
