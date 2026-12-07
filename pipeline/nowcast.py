"""Results odds: the chance that a company's NEXT result is strong, from its own results record (6 Dec 2026).

Earnings nowcast study (scratch nowcast/nc_panel.py, nc_model.py, nc_lr.py, nc_surprise.py; docs/earnings-nowcast.md):
results 2011-2026 (data/results.csv.gz), 17,691 results with both quarters known, target = strong (quarterly EPS
+50% on a year earlier or back to profit; a loss after a loss counts as NOT strong), walk-forward by year 2015-2026.
  - Own results record: AUC 0.69, calibrated (predicted 57% -> 57% were strong). Adding sector peers already out this
    season, the price before results, and commodity / rupee / policy-rate drivers: AUC 0.72 at best.
  - Trading on it: buying the most likely strong fifth 5 sessions before results, after costs, vs similar stocks:
    -0.4% to the reaction close, -0.3% at 60 sessions; no fifth made money. The market already prices what public
    data says. A surprise model (same inputs) ranked the reaction a little: bottom fifth -1.5% to the reaction close
    after costs, 0 of 10 years positive (about -0.8% before costs): a weak caution for holders, not built yet.
=> shown as INFORMATION (odds) in the morning results-due list, never as a call. Every shown prediction is logged
(state 'nowcast_log', 120 days) and scored when the result arrives, so the live record shows whether it holds.
"""
from __future__ import annotations

import math
import re
import time

import pandas as pd

# logistic regression on the own-record features, fitted on 2011-2026 (scratch nowcast/nc_lr.py, 6 Dec 2026)
MODEL = {"median": {"prev_good": 0.0, "prev_bad": 0.0, "prev_yoy": -0.061, "prev2_good": 0.0, "good_rate8": 0.2857,
                    "ly_loss": 0.0, "ly_yoy": -0.0524, "annual": 0.0},
         "coef": {"prev_good": 0.9217, "prev_bad": -0.0938, "prev_yoy": 0.0615, "prev2_good": 0.5786,
                  "good_rate8": 0.3755, "ly_loss": 0.5392, "ly_yoy": -0.369, "annual": 0.0031,
                  "prev_good_na": 0.5255, "prev_yoy_na": -0.4009, "prev2_good_na": 0.0252, "good_rate8_na": 0.1593,
                  "ly_yoy_na": -0.1022},
         "intercept": -1.4595}
# walk-forward 2015-2026: share of results that WERE strong in each band of the predicted chance
BANDS = [(0.15, 14), (0.30, 21), (0.50, 38), (0.70, 57), (1.01, 69)]
BASE = 30   # % of all results that were strong, 2015-2026
GOOD, BAD = ("big_up", "turnaround"), ("big_down", "to_loss")


def _good(r) -> float:
    q, ly = r.get("eps_q"), r.get("eps_q_ly")
    if q is None or ly is None or q != q or ly != ly:
        return float("nan")
    return 1.0 if r.get("cls") in GOOD else 0.0


def next_label(h: pd.DataFrame, last_label: str) -> str | None:
    m = re.match(r"(1Q|HY|3Q|FY|CY)(\d{2})$", last_label or "")
    if not m:
        return None
    kind, yy = m.group(1), int(m.group(2))
    if kind == "3Q":
        kinds = sorted(set(h["kind"]) & {"FY", "CY"})
        return f"{kinds[0]}{yy:02d}" if kinds else None
    k, y = {"1Q": ("HY", yy), "HY": ("3Q", yy), "FY": ("1Q", yy + 1), "CY": ("1Q", yy + 1)}[kind]
    return f"{k}{y:02d}"


def features(h: pd.DataFrame, label: str) -> dict:
    """Features for the result `label` from the results BEFORE it (same definitions as the study)."""
    h = h.sort_values("date")
    h = h[h["label"] != label]
    rows = h.to_dict("records")
    g = [_good(r) for r in rows]
    nan = float("nan")
    f = {"prev_good": g[-1] if g else nan,
         "prev_bad": float(bool(rows) and rows[-1].get("cls") in BAD),
         "prev_yoy": nan, "prev2_good": g[-2] if len(g) >= 2 else nan, "good_rate8": nan,
         "ly_loss": 0.0, "ly_yoy": nan, "annual": float(label[:2] in ("FY", "CY"))}
    if rows and rows[-1].get("yoy_q") is not None and rows[-1]["yoy_q"] == rows[-1]["yoy_q"]:
        f["prev_yoy"] = max(-3.0, min(3.0, float(rows[-1]["yoy_q"])))
    last8 = [x for x in g[-8:] if x == x]
    if len(last8) >= 3:
        f["good_rate8"] = sum(last8) / len(last8)
    ly_lab = f"{label[:2]}{int(label[2:]) - 1:02d}"
    ly = [r for r in rows if r.get("label") == ly_lab]
    if ly:
        e = ly[-1].get("eps_q")
        f["ly_loss"] = float(e is not None and e == e and e < 0)
        y = ly[-1].get("yoy_q")
        if y is not None and y == y:
            f["ly_yoy"] = max(-3.0, min(3.0, float(y)))
    return f


def prob(f: dict) -> float:
    z = MODEL["intercept"]
    for c, med in MODEL["median"].items():
        x = f.get(c)
        na = x is None or x != x
        z += MODEL["coef"][c] * (med if na else x) + MODEL["coef"].get(c + "_na", 0.0) * na
    return 1 / (1 + math.exp(-z))


def band(p: float) -> int:
    return next(r for lim, r in BANDS if p < lim)


def odds(sym: str, last_label: str, company=None) -> tuple[str, float] | None:
    """(label, chance) of the next result being strong, or None."""
    from . import earnings
    h = (company or earnings.company)(sym)
    if h is None or h.empty:
        return None
    lab = next_label(h, last_label)
    if not lab or len(h) < 3:
        return None
    return lab, prob(features(h, lab))


def line(p: float) -> str:
    return (f"odds of a strong result {band(p)}% (its results record; tested: {band(p)} in 100 such results were "
            f"strong, against {BASE} for all)")


def log_pred(state, sym: str, label: str, p: float, day: str) -> None:
    lg = state.data.setdefault("nowcast_log", {})
    lg.setdefault(f"{sym}:{label}", {"p": round(p, 4), "day": day, "ts": int(time.time())})
    cut = time.time() - 120 * 86400
    state.data["nowcast_log"] = {k: v for k, v in lg.items() if v.get("ts", 0) > cut}


def score(state, company=None, max_checks: int = 15) -> None:
    """Fill in the actual outcome of logged predictions whose result is out (a few companies a day)."""
    from . import earnings
    lg = state.data.get("nowcast_log") or {}
    todo = [k for k, v in lg.items() if "good" not in v and time.time() - v.get("ts", 0) > 86400][:max_checks]
    for k in todo:
        sym, lab = k.split(":", 1)
        try:
            h = (company or earnings.company)(sym)
        except Exception:  # noqa: BLE001
            continue
        if h is None or h.empty:
            continue
        r = h[h["label"] == lab]
        if r.empty:
            continue
        gv = _good(r.iloc[-1].to_dict())
        lg[k]["good"] = None if gv != gv else gv


def record(state) -> str:
    lg = [v for v in (state.data.get("nowcast_log") or {}).values() if v.get("good") is not None]
    if len(lg) < 10:
        return ""
    hi = [v["good"] for v in lg if v["p"] >= 0.5]
    lo = [v["good"] for v in lg if v["p"] < 0.3]
    bits = [f"{len(lg)} scored"]
    if hi:
        bits.append(f"odds 57%+ group: {sum(hi) / len(hi) * 100:.0f}% strong ({len(hi)})")
    if lo:
        bits.append(f"odds under 30%: {sum(lo) / len(lo) * 100:.0f}% strong ({len(lo)})")
    return "Results odds, live record: " + ", ".join(bits) + "."
