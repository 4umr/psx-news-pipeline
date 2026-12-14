"""Dividend model v2, part 3: the trap types found in study4 (finite-life power plants, cyclical chemicals) and a sell
rule on dividend cuts, run as money with the same engine and yardsticks as study5.py.
Run: python research/dividend_swing/study6.py"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))
import study  # noqa: E402
import study2  # noqa: E402
import study5  # noqa: E402


def main() -> None:
    h = study.load()
    p = pd.read_csv(HERE / "panel4.csv.gz")
    p["m"] = p["date"].str[:7]
    for c in ("raised", "cut3", "bank", "above200", "kse_up", "at_high"):
        p[c] = p[c].astype(str).str.lower().isin(["true", "1", "1.0"])
    p["sector"] = p["sym"].map(json.load(open(ROOT / "data/history_2010.sectors.json")))
    mr = study2.monthly_returns(h)
    mr = mr.loc[:, [c for c in mr.columns if "2011-12" <= c <= "2026-11"]]
    B = study5.benchmarks(h, mr)
    trap_sector = p["sector"].isin(["POWER GENERATION & DISTRIBUTION", "CHEMICAL"])
    p["b10"] = p["y"] >= 0.10
    p["sell_base"] = (p["at_high"] & ~p["raised"]) | (p["y"] <= 0.08)
    p["b_ex"] = p["b10"] & ~trap_sector
    p["b_exr"] = p["b10"] & (~trap_sector | p["raised"])
    p["cut_now"] = p["dps12b"] < 0.8 * p["dps_prevb"]
    p["sell_cut"] = p["sell_base"] | p["cut_now"]
    p["b_nocut"] = p["b10"] & ~p["cut_now"]
    print(study5.header())
    print(study5.stats(B["big30"], "30 most traded stocks, total return", B["big30"]))
    print(study5.stats(B["kse"], "KSE-100, price only", B["big30"]))
    res = {}
    for lab, kw in (("V0 base", dict(buy="b10", sell="sell_base")),
                    ("V12 base without power plants and chemicals", dict(buy="b_ex", sell="sell_base")),
                    ("V13 power / chemicals only if the dividend was raised", dict(buy="b_exr", sell="sell_base")),
                    ("V14 base, also sell when the dividend is cut 20%+", dict(buy="b10", sell="sell_cut")),
                    ("V15 base, never buy right after a 20%+ dividend cut", dict(buy="b_nocut", sell="sell_base")),
                    ("V16 = V12 + V14", dict(buy="b_ex", sell="sell_cut"))):
        r = study5.run(p, mr, **kw)
        res[lab] = r
        print(study5.stats(r, lab, B["big30"]))
    print("\n  bootstrap of the yearly excess over the 30 most traded stocks (total return):")
    for lab, r in res.items():
        e = r - B["big30"].reindex(r.index)
        m, lo, hi, pp = study5.bootstrap(e)
        a = e[e.index <= "2018-12"]
        b = e[e.index >= "2019-01"]
        print(f"   {lab[:54]:54s} {m*100:+5.1f}%/yr  90% {lo*100:+5.1f}..{hi*100:+5.1f}  P(>0) {pp*100:3.0f}%   "
              f"2012-18 {a.mean()*1200:+5.1f}  2019-26 {b.mean()*1200:+5.1f}")


if __name__ == "__main__":
    main()
