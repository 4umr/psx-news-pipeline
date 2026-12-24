"""Agreement score (24 Dec 2026): how many of six proven, independent checks a stock passes today, 0 to 6.

  model     in the prediction model's top fifth                       dividend  the 10x dividend rule (yield 10%+, paid 2 years)
  results   last result strong (EPS +50% or back to profit) AND the price rose on it, within 120 days
  sector    its sector's 3-month return is in the top third           trend     above its own 200-day average
  calm      own volatility (market part removed) in the lower half

Tested 2015-2026 (research/model2/agree.py, agree2.py): every month-end, every KSE-100 stock, bought at the next open, after
1% costs, model scores from years it had not seen. The more checks agree the better, step by step, in the KSE-100 and
in the other liquid stocks; no single check carries it. Limits, said on the cards: the six checks were themselves found
on this market's history, the stocks are today's listings, and for the high scores 2015-2020 was much weaker than
2021-2026 beyond one month. The low end (0 of 6) held in both halves: it lost money while the average stock gained.

Written by the evening swing job to state/agree.json (swing cache: the Lab and /predict read it); the news loop gets
the numbers inside the encrypted calls file (positions.levels_export). Growth engine order: agreement, then model score.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from .common import ROOT, log

FILE: Path = ROOT / "state" / "agree.json"
CHECKS = {"model": "prediction model's top fifth", "dividend": "pays 10%+ in dividends, two years running",
          "results": "strong last result, price rose on it", "sector": "sector among the strongest over 3 months",
          "trend": "above its 200-day average", "calm": "calmer than most stocks"}
# 3 months after the call: made money %, beat the middle stock %, average extra vs the others (points)
TESTED_IN = {0: (42, 42, -2.0), 1: (46, 46, -1.0), 2: (50, 50, 0.0), 3: (55, 56, 1.7), 4: (60, 61, 3.3), 5: (69, 70, 4.7)}
TESTED_OUT = {0: (40, 45, -1.9), 1: (43, 48, -0.9), 2: (44, 49, 0.3), 3: (55, 62, 5.9), 4: (57, 64, 3.0)}


def score(raw: pd.DataFrame, model_score: pd.Series, div: pd.DataFrame, fac: pd.DataFrame) -> pd.DataFrame:
    """One yes/no column per check + k, for one group of stocks (ranks are taken inside the group, as tested)."""
    i = raw.index
    pc = lambda s: s.reindex(i).rank(pct=True)  # noqa: E731
    col = lambda t, c: t[c].reindex(i) if c in t else pd.Series(np.nan, index=i)  # noqa: E731
    out = pd.DataFrame(index=i)
    out["model"] = pc(model_score) > 0.8
    out["dividend"] = col(div, "v2").eq(True)
    out["results"] = (col(raw, "good") == 1) & (col(raw, "ear") > 0)
    out["sector"] = pc(col(fac, "sec3")) > 0.67
    out["trend"] = col(div, "above200").eq(True)
    out["calm"] = pc(col(fac, "ivol")) < 0.5
    out = out.astype(bool)
    out["k"] = out[list(CHECKS)].sum(axis=1).astype(int)
    return out


def build(df: pd.DataFrame, sess, inc_tab: pd.DataFrame, gro_tab: pd.DataFrame, uni: pd.DataFrame | None,
          sectors: dict) -> dict:
    """{sym: {"k", "c" checks passed, "in" KSE-100?}} for KSE-100 stocks and the other most-traded stocks."""
    from .factors import extra
    ac = df[df["date"] <= pd.Timestamp(sess)].pivot_table(index="date", columns="sym", values="ac").sort_index()
    out: dict[str, dict] = {}
    groups = [(gro_tab, True)]
    if uni is not None and len(uni):
        rest = uni[~uni.index.isin(gro_tab.index)]
        groups.append((rest, False))
    for g, inside in groups:
        if len(g) < 20:
            continue
        # outside the KSE-100 the test ranked stocks among all 150 most traded, not among themselves
        base = g if inside else uni
        t = score(base, base["score"], inc_tab, extra(ac, pd.Timestamp(sess), list(base.index), sectors, None))
        for s in g.index:
            out[s] = {"k": int(t.at[s, "k"]), "c": [c for c in CHECKS if t.at[s, c]], "in": inside}
    return out


def rerank(gro_tab: pd.DataFrame, ag: dict) -> pd.DataFrame:
    """Growth engine order: more checks first, the model score inside each group (tested: two engines 23.0 -> 25.0% a year,
    worst fall -31 -> -29%, better in 9 of 12 years, also with 5 and 15 stocks). Too few scores -> model order kept."""
    have = [s for s in gro_tab.index if s in ag]
    if len(have) < 0.8 * len(gro_tab):
        log.warning("agreement: only %d of %d stocks scored, the model's own order is kept", len(have), len(gro_tab))
        return gro_tab
    t = gro_tab.copy()
    t["mrank"] = t["rank"]
    t["k"] = [ag.get(s, {}).get("k", 0) for s in t.index]
    t = t.sort_values(["k", "score"], ascending=[False, False])
    t["rank"] = np.arange(1, len(t) + 1)
    t.attrs.update(gro_tab.attrs)
    return t


# ---------------------------------------------------------------- file, live record
def _load() -> dict:
    try:
        return json.loads(FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def save(ag: dict, sess, df: pd.DataFrame, month_end: bool) -> dict:
    """Stores today's scores; logs the 4+ and the 0 groups at month ends (and once at the start); scores old logs."""
    st = _load()
    d = f"{pd.Timestamp(sess):%Y-%m-%d}"
    lg = st.setdefault("log", [])
    if (month_end or not lg) and not any(r["d"] == d for r in lg):
        mem = {s: v["k"] for s, v in ag.items() if v["in"]}
        if mem:
            lg.append({"d": d, "k": mem})
    try:
        _score(lg, df)
    except Exception:  # noqa: BLE001
        log.exception("agreement: scoring failed")
    st.update(date=d, syms=ag, log=lg[-60:])
    FILE.parent.mkdir(parents=True, exist_ok=True)
    FILE.write_text(json.dumps(st), encoding="utf-8")
    return st


def _score(lg: list[dict], df: pd.DataFrame) -> None:
    ao = ac = None
    for r in lg:
        for h in (21, 63):
            if f"x{h}" in r:
                continue
            if ac is None:
                ac = df.pivot_table(index="date", columns="sym", values="ac").sort_index()
                ao = df.pivot_table(index="date", columns="sym", values="ao").sort_index().reindex(index=ac.index)
            i = ac.index.searchsorted(pd.Timestamp(r["d"]))
            if i >= len(ac) or ac.index[i] != pd.Timestamp(r["d"]) or i + h >= len(ac):
                continue
            s = [x for x in r["k"] if x in ac.columns]
            ret = (ac.iloc[i + h][s] / ao.iloc[i + 1][s] - 1).replace([np.inf, -np.inf], np.nan).dropna()
            if len(ret) < 30:
                continue
            k = pd.Series(r["k"]).reindex(ret.index)
            grp = {"hi": ret[k >= 4], "lo": ret[k == 0]}
            r[f"x{h}"] = {g: {"n": int(len(x)), "beat": int((x > ret.median()).sum()), "ex": round(float(x.mean() - ret.mean()) * 100, 2)}
                          for g, x in grp.items() if len(x)}


def record_line() -> str:
    lg = _load().get("log") or []
    if not lg:
        return ""
    out = []
    for h, w in ((21, "1 month"), (63, "3 months")):
        for g, name in (("hi", "4+ of 6"), ("lo", "0 of 6")):
            x = [r[f"x{h}"][g] for r in lg if g in (r.get(f"x{h}") or {})]
            n = sum(v["n"] for v in x)
            if n:
                out.append(f"{name} after {w}: beat the middle stock {sum(v['beat'] for v in x) / n:.0%} of {n}, "
                           f"{sum(v['ex'] * v['n'] for v in x) / n:+.1f}% vs the average")
    return "; ".join(out) if out else f"Logged since {lg[0]['d']}; first scores after 21 sessions."


def lookup(sym: str, max_age: int = 8) -> dict | None:
    st = _load()
    try:
        if (pd.Timestamp.now() - pd.Timestamp(st["date"])).days > max_age:
            return None
    except (KeyError, ValueError):
        return None
    return (st.get("syms") or {}).get(sym)


# ---------------------------------------------------------------- words
def tested(k: int, inside: bool = True) -> tuple:
    return TESTED_IN[min(k, 5)] if inside else TESTED_OUT[min(k, 4)]


def words(a: dict | None) -> str:
    """'4 of 6 checks agree (...). Such stocks beat the middle stock 61% of the time over 3 months ...'"""
    if not a or a.get("k") is None:
        return ""
    k = a["k"]
    made, beat, ex = tested(k, a.get("in", True))
    got = ", ".join(CHECKS[c] for c in a.get("c") or [] if c in CHECKS)
    return (f"{k} of 6 checks agree" + (f" ({got})" if got else "") + f". In the 2015-2026 test such stocks beat the middle "
            f"stock {beat}% of the time over 3 months and made money {made}% of the time ({ex:+.1f}% vs the average stock)")


def sign(k: int | None) -> int | None:
    return None if k is None else 1 if k >= 4 else -1 if k == 0 else None
