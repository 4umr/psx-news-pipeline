"""Profit growth on one basis (2 Jan 2027). scstrade's results rows are the parent company's profit for some groups and the
whole group's for others, and a company can switch in the middle of a year: SYS 3Q26 was shown as 1.98 (group) against 1.36
(parent only), +46%, when the group earned 1.88 a year earlier. Each recent result is compared with the whole group's figures
(sources/groupeps.py):
  both years match the group            -> nothing changes
  this year matches, last year does not -> last year's group figure is used for the comparison
  anything else                         -> nothing changes when both sources tell the same story (within 15 points, same
                                           direction), otherwise no growth figure is given ("unclear") and no call may use it
  no second figure                      -> nothing changes (not checked)
Only the comparison columns change (eps_q_ly, eps_cum_ly, yoy_*, cls, turnaround, to_loss); announced EPS and the trailing
12-month profit keep their own checks (checks.trailing). Back-tests keep the raw history. Study: research/fair_value/group_growth*.py"""
from __future__ import annotations

import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import pandas as pd

from .common import ROOT, log
from .sources import groupeps

PATH = ROOT / "state" / "group_eps.json"      # kept between runs with the rest of state/: a page is read again only when needed
QN = {"1Q": 1, "HY": 2, "3Q": 3, "FY": 4, "CY": 4}
RECENT = 150          # days: a company whose newest result is older is not asked for
SPAN = 400            # days: results corrected (the newest and those shown beside it); older ones are history, left as they are
RETRY = 20 * 3600     # the second source is a few days late after a result: asked once a day until it has the quarter
_MEM: dict | None = None
_LOCK = threading.Lock()


def near(a: float, b: float) -> bool:
    return abs(a - b) <= max(0.06 * abs(b), 0.02)


def judge(now, ly, a, b, prev_group: bool | None = None) -> tuple[str, float | None]:
    """(state, last year's figure to use). a, b = the group's figure this year and last; None = not known.
    prev_group: did the company's previous result match the group? Used while the second source lacks the new quarter."""
    if now is None or ly is None or b is None:
        return "", ly
    if a is None:
        if near(ly, b):
            return "", ly
        return ("group", b) if prev_group else ("unclear", None)
    if near(now, a):
        return ("", ly) if near(ly, b) else ("group", b)
    same_way = (now > ly) == (a > b) and (now > 0) == (a > 0) and (ly > 0) == (b > 0)
    if same_way and (ly <= 0 or abs(now / ly - a / b) <= 0.15):
        return "", ly
    return "unclear", None


def _n(x) -> float | None:
    return None if x is None or pd.isna(x) else float(x)


def _growth(a, b):
    return a / b - 1 if a is not None and b is not None and b > 0 else float("nan")


def _cum(g: dict, y: int, q: int) -> float | None:
    v = [g.get(f"{y} Q{i}") for i in range(1, q + 1)]
    return None if any(x is None for x in v) else sum(v)


def apply(h: pd.DataFrame, group: dict[str, dict], today=None) -> pd.DataFrame:
    """h = classified results (earnings.classify) of one or many companies; group = {sym: {'2026 Q3': eps}}."""
    from .earnings import label_class
    if h is None or h.empty:
        return h
    h = h.copy()
    h["basis"] = ""
    nan = float("nan")
    since = pd.Timestamp(today or pd.Timestamp.now()).normalize() - pd.Timedelta(days=SPAN)
    hit = h[h["sym"].isin([s for s, g in group.items() if g])].sort_values("date")
    for sym, x in hit.groupby("sym"):
        g, prev = group[sym], None
        for i, r in x.tail(10).iterrows():
            q = QN.get(r["kind"])
            if not q or pd.isna(r["yy"]):
                continue
            y = 2000 + int(r["yy"])
            now, a = _n(r["eps_q"]), g.get(f"{y} Q{q}")
            if pd.Timestamp(r["date"]) >= since:
                st, ly = judge(now, _n(r["eps_q_ly"]), a, g.get(f"{y - 1} Q{q}"), prev)
                stc, lyc = judge(_n(r["eps_cum"]), _n(r["eps_cum_ly"]), _cum(g, y, q), _cum(g, y - 1, q), prev)
                if st:
                    h.at[i, "eps_q_ly"] = nan if ly is None else ly
                    h.at[i, "yoy_q"] = _growth(now, ly)
                    h.at[i, "turnaround"] = bool(ly is not None and now > 0 > ly)
                    h.at[i, "to_loss"] = bool(ly is not None and now < 0 < ly)
                    h.at[i, "cls"] = label_class(h.loc[i])
                if stc:
                    h.at[i, "eps_cum_ly"] = nan if lyc is None else lyc
                    h.at[i, "yoy_cum"] = _growth(_n(r["eps_cum"]), lyc)
                main = stc if q == 4 and pd.isna(r["eps_q"]) else st
                h.at[i, "basis"] = main
                if main and len(group) > 1:
                    log.info("profit growth %s %s: %s", sym, r["label"], "group figure of last year used" if main == "group"
                             else "sources disagree, no growth shown")
            if now is not None and a is not None:
                prev = near(now, a)
    for c, p in (("cls", "prev_cls"), ("yoy_q", "prev_yoy_q")):
        if p in h:
            h[p] = h.groupby("sym")[c].shift(1)
    return h


def _load() -> dict:
    global _MEM
    if _MEM is None:
        try:
            _MEM = json.loads(PATH.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            _MEM = {}
    return _MEM


def _save() -> None:
    try:
        with _LOCK:
            PATH.parent.mkdir(parents=True, exist_ok=True)
            tmp = PATH.with_suffix(".tmp")
            tmp.write_text(json.dumps(_MEM, separators=(",", ":")), encoding="utf-8")
            tmp.replace(PATH)
    except OSError as e:
        log.warning("group profit figures not saved: %s", type(e).__name__)


def figures(h: pd.DataFrame, seconds: float = 240.0) -> dict[str, dict]:
    """Group figures for every company with a recent result. A page is read only when the newest result is not in our copy."""
    mem, t0 = _load(), time.time()
    since = pd.Timestamp.now().normalize() - pd.Timedelta(days=RECENT)
    r = h[(pd.to_datetime(h["date"]) >= since) & h["kind"].isin(list(QN)) & h["yy"].notna()].sort_values("date").groupby("sym").tail(1)
    want = [s for s, k, y in zip(r["sym"], r["kind"], r["yy"])
            if f"{2000 + int(y)} Q{QN[k]}" not in (mem.get(s) or {}).get("q", {}) and t0 - (mem.get(s) or {}).get("t", 0) > RETRY]

    def one(s):
        if time.time() - t0 > seconds:
            return s, None
        q = groupeps.quarters(s)
        return s, (q if q or groupeps.answered(s) else None)

    got = 0
    if want:
        with ThreadPoolExecutor(4) as ex:
            for s, q in ex.map(one, want):
                if q is not None:
                    got += 1
                    with _LOCK:
                        mem[s] = {"t": int(time.time()), "q": q or (mem.get(s) or {}).get("q", {})}
        _save()
        (log.info if len(want) > 1 else log.debug)("group profit check: %d pages wanted, %d read", len(want), got)
    return {s: (mem.get(s) or {}).get("q", {}) for s in r["sym"]}


def fix(h: pd.DataFrame, seconds: float = 240.0) -> pd.DataFrame:
    """Never stops the caller: on an error the results come back as they were."""
    try:
        return apply(h, figures(h, seconds))
    except Exception:  # noqa: BLE001
        log.exception("group profit check failed, growth not checked")
        return h
