"""Combining the models that passed study11, on the same KSE-100 proxy yardstick (study12, 15 Dec 2026).

study11 showed two families that work in the KSE-100: income / value (dividend model v2: steady, -33% worst fall) and
growth / trend (results, earnings growth, momentum, sector momentum, above the 200-day, the walk-forward models: more
return in a month, bigger falls). Combining them can mean (a) a filter (one family vetoes the other's picks) or
(b) a blend (half the money in each). Both are tested here, nothing fitted: the sleeves and filters are the ones
already tested, in their study11 form. Window: 2015-02 to 2026-11 (the walk-forward models start in 2015) and,
where the sleeve allows, 2012-02 on.
Run after study11.py: python research/dividend_swing/study12.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))
import kse  # noqa: E402
import study5  # noqa: E402


def main() -> None:
    h = kse.load()["h"]
    p = pd.read_csv(HERE / "kse_panel11.csv.gz")
    for c in ("v2", "cons"):
        p[c] = p[c].astype(bool)
    p["all_"] = True
    p["sell"] = (p["y"] <= 0.08) | ~p["cons"]
    rk = lambda c: (p[c]).groupby(p["m"]).rank(pct=True)  # noqa: E731
    p["allin_r"] = rk("allin")
    p["a200"] = p["above200"] == 1
    p["v2_a200"] = p["v2"] & p["a200"]
    p["v2_notbad"] = p["v2"] & ~(p["allin_r"] <= 0.2)          # dividend pick, not in the all-in-one bottom fifth
    p["v2_top"] = p["v2"] & (p["allin_r"] >= 0.5)              # dividend pick in the all-in-one top half
    p["allin_a200"] = p["allin"].where(p["a200"])
    p["sec3t"] = p["sec3"] + 1e-4 * p["mom"].groupby(p["m"]).rank(pct=True).fillna(0.5)
    mr = h.assign(g=1 + h["tr"].fillna(0)).groupby(["sym", "m"])["g"].prod().sub(1).unstack()
    mr = mr.loc[:, [c for c in mr.columns if "2011-12" <= c <= "2026-11"]]
    u = h.drop_duplicates("date")[["m", "uni_ew", "uni_cw"]]
    full = u.groupby("m")["uni_cw"].apply(lambda s: np.prod(1 + s) - 1)
    bcw = full[(full.index >= "2012-02") & (full.index <= "2026-11")]
    idx = (1 + full).cumprod()
    ma10 = idx.rolling(10, min_periods=10).mean()
    trend = {m: bool(idx[m] >= ma10[m]) if pd.notna(ma10.get(m)) else True for m in mr.columns}

    q15 = p[p["allin"].notna()]
    runs = {
        "A dividend model v2": (p, dict(buy="v2", sell="sell")),
        "B v2, only above own 200-day": (p, dict(buy="v2_a200", sell="sell")),
        "C v2, not in all-in-one bottom fifth": (p, dict(buy="v2_notbad", sell="sell")),
        "D v2, all-in-one top half": (q15, dict(buy="v2_top", sell="sell")),
        "E all-in-one top 10": (q15[q15["allin"].notna()], dict(buy="all_", sell="all_", score="allin")),
        "F all-in-one top 10 above 200-day": (q15[q15["allin_a200"].notna()], dict(buy="all_", sell="all_", score="allin_a200")),
        "G earnings growth top 10": (p[p["eg"].notna()], dict(buy="all_", sell="all_", score="eg")),
        "H sector momentum top 10": (p[p["sec3t"].notna()], dict(buy="all_", sell="all_", score="sec3t")),
    }
    out, logs = {}, {}
    for lab, (q, kw) in runs.items():
        lg: list = []
        r = study5.run(q, mr, log=lg, **kw)
        if q["m"].min() >= "2014-12":               # walk-forward sleeves exist from 2015 only: no T-bill filler before
            r = r[r.index >= "2015-02"]
        out[lab] = r
        logs[lab] = lg
    blends = {
        "AE 1/2 v2 + 1/2 all-in-one": ("A dividend model v2", "E all-in-one top 10"),
        "AG 1/2 v2 + 1/2 earnings growth": ("A dividend model v2", "G earnings growth top 10"),
        "AH 1/2 v2 + 1/2 sector momentum": ("A dividend model v2", "H sector momentum top 10"),
        "CE 1/2 C + 1/2 all-in-one": ("C v2, not in all-in-one bottom fifth", "E all-in-one top 10"),
        "BE 1/2 B + 1/2 all-in-one": ("B v2, only above own 200-day", "E all-in-one top 10"),
        "BH 1/2 B + 1/2 sector momentum": ("B v2, only above own 200-day", "H sector momentum top 10"),
        "BG 1/2 B + 1/2 earnings growth": ("B v2, only above own 200-day", "G earnings growth top 10"),
    }
    for lab, (a, b) in blends.items():
        out[lab] = (0.5 * out[a] + 0.5 * out[b]).dropna()
    out["AEH 1/3 v2 + all-in-one + sector"] = ((out["A dividend model v2"] + out["E all-in-one top 10"]
                                                + out["H sector momentum top 10"]) / 3).dropna()
    out["BEH 1/3 B + all-in-one + sector"] = ((out["B v2, only above own 200-day"] + out["E all-in-one top 10"]
                                               + out["H sector momentum top 10"]) / 3).dropna()
    for lab in ("A dividend model v2", "B v2, only above own 200-day", "BE 1/2 B + 1/2 all-in-one"):
        r = out[lab]
        tb = pd.Series({m: study5.rf_month(m) for m in r.index})
        sh = pd.Series({nxt: trend.get(prev, True) for prev, nxt in zip(sorted(mr.columns)[:-1], sorted(mr.columns)[1:])})
        out[lab + " + trend rule"] = r.where(sh.reindex(r.index).fillna(True), tb)

    for win, lo in (("2015-02 to 2026-11 (all models live)", "2015-02"), ("2012-02 to 2026-11", "2012-02")):
        print(f"\n=== Portfolios inside the KSE-100 proxy, {win} ===")
        b = bcw[bcw.index >= lo]
        print(study5.header().replace("yrs>big", "yrs>cw "))
        print(study5.stats(b, "proxy market-value weight", b))
        for lab, r in out.items():
            r = r[r.index >= lo].dropna()
            if r.index.min() > lo:
                continue
            print(study5.stats(r, lab, b.reindex(r.index)))
        print("   bootstrap of the excess over the market-value proxy (12-month blocks):")
        for lab, r in out.items():
            r = r[r.index >= lo].dropna()
            if r.index.min() > lo:
                continue
            e = r - b.reindex(r.index)
            m_, l_, h_, pp = study5.bootstrap(e)
            print(f"   {lab:40s} {m_*100:+5.1f}%/yr  90% {l_*100:+5.1f}..{h_*100:+5.1f}  P(>0) {pp*100:3.0f}%")
    print("\n   correlation of monthly excess (2015-02 on):")
    keys = ["A dividend model v2", "E all-in-one top 10", "G earnings growth top 10", "H sector momentum top 10"]
    ex = pd.DataFrame({k[:22]: out[k] - bcw.reindex(out[k].index) for k in keys}).loc["2015-02":]
    print(ex.corr().round(2).to_string())
    print("\n   names held on average:", {k[:30]: round(float(np.mean([len(w) for _, w in logs[k]])), 1) for k in logs})
    print("\n   calendar years:")
    show = ["A dividend model v2", "B v2, only above own 200-day", "E all-in-one top 10", "H sector momentum top 10",
            "BE 1/2 B + 1/2 all-in-one", "BH 1/2 B + 1/2 sector momentum"]
    print("     year " + " | ".join(f"{k[:16]:>16s}" for k in show) + " | market-value")
    for y in range(2012, 2027):
        f_ = lambda s: (1 + s[s.index.str.startswith(str(y))].dropna()).prod() - 1 if s[s.index.str.startswith(str(y))].dropna().size else np.nan  # noqa: E731
        print(f"     {y} " + " | ".join(f"{f_(out[k])*100:15.1f}%" for k in show) + f" | {f_(bcw)*100:11.1f}%")
    # today's picks for the record (last month-end in the panel)
    last = p["m"].max()
    g = p[p["m"] == last]
    print(f"\n   picks at the last month-end in the data ({last}):")
    print("     dividend v2:", sorted(g[g["v2"]]["sym"]))
    print("     v2 not in the all-in-one bottom fifth:", sorted(g[g["v2_notbad"]]["sym"]))
    print("     v2 above own 200-day:", sorted(g[g["v2_a200"]]["sym"]))
    print("     sector momentum top 10:", list(g.sort_values("sec3t", ascending=False)["sym"].head(10)),
          "| top sectors:", list(g.drop_duplicates("grp").sort_values("sec3", ascending=False)["grp"].head(3)))
    print("     all-in-one top 10:", list(g.sort_values("allin", ascending=False)["sym"].head(10)))
    print("     all-in-one bottom fifth (avoid):", sorted(g[g["allin_r"] <= 0.2]["sym"]))


if __name__ == "__main__":
    main()
