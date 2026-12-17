"""Rs 40 lac for 4 years (Umer, 17 Dec 2026): every 48-month window since 2012 for each option.
Income = teacher's rules + trap rule, yield-weighted (live); growth = prediction model top 10 keep 20 (live);
two engines = 50/50 monthly; KSE-100 proxy total return; T-bills. Monthly returns after trading costs, before tax."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1])); sys.path.insert(0, str(HERE))
import kse, study5, study14  # noqa: E402

h = kse.load()["h"]
p = pd.read_csv(HERE / "kse_panel11.csv.gz")
for c in ("v2", "cons", "raised"):
    p[c] = p[c].astype(bool)
hi = h.assign(hi250=h.groupby("sym")["adj_c"].transform(lambda x: x.rolling(250, min_periods=200).max()))
me = hi.groupby(["sym", "m"]).tail(1)[["sym", "m", "adj_c", "hi250"]]
p = p.merge(me, on=["sym", "m"], how="left")
p["sir_sell"] = ((p["adj_c"] >= 0.98 * p["hi250"]) & ~p["raised"]) | (p["y"] <= 0.08) | ~p["cons"]
p["all_"] = True
mr = h.assign(g=1 + h["tr"].fillna(0)).groupby(["sym", "m"])["g"].prod().sub(1).unstack()
mr = mr.loc[:, [c for c in mr.columns if "2011-12" <= c <= "2026-12"]]
inc = study14.run_w(p, mr, "v2", "sir_sell", "y")
q = p[p["pred"].notna()]
gro = study5.run(q, mr, buy="all_", sell="all_", score="pred")
u = h.drop_duplicates("date")[["m", "uni_cw"]]
kse_ = u.groupby("m")["uni_cw"].apply(lambda s: np.prod(1 + s) - 1)
idx = inc.index.intersection(gro.index).intersection(kse_.index)
inc, gro, k = inc.reindex(idx), gro.reindex(idx), kse_.reindex(idx)
tb = pd.Series({m: study5.rf_month(m) for m in idx})
opts = {"Income engine (sir's rules)": inc, "Growth engine": gro, "Two engines 50/50": 0.5 * inc + 0.5 * gro,
        "Two engines 80% + T-bills 20%": 0.8 * (0.5 * inc + 0.5 * gro) + 0.2 * tb,
        "KSE-100 (with dividends)": k, "T-bills": tb}
print(f"months {idx[0]} .. {idx[-1]} ({len(idx)})")
print(f"{'option':32s} {'CAGR':>6s} {'worst fall':>10s} | 4-year windows: {'worst':>6s} {'1in10':>6s} {'median':>6s} {'best':>6s}  lost  <T-bills  n")
tbw = None
rows = {}
for lab, r in opts.items():
    v = (1 + r).cumprod()
    dd = (v / v.cummax() - 1).min()
    cagr = v.iloc[-1] ** (12 / len(r)) - 1
    w = np.array([(1 + r.iloc[i:i + 48]).prod() for i in range(len(r) - 47)])
    rows[lab] = w
    if lab == "T-bills":
        tbw = w
    print(f"{lab:32s} {cagr*100:5.1f}% {dd*100:9.1f}% | {'':16s}{w.min():5.2f}x {np.percentile(w,10):5.2f}x {np.median(w):5.2f}x {w.max():5.2f}x  "
          f"{(w<1).mean()*100:3.0f}%", end="")
    print("" if tbw is None else "")
for lab, w in rows.items():
    print(f"   {lab:32s} below T-bills in {(w < rows['T-bills']).mean()*100:3.0f}% of 4-year windows; "
          f"Rs 40 lac -> worst {40*w.min():.1f} / 1-in-10 {40*np.percentile(w,10):.1f} / median {40*np.median(w):.1f} lac")
print("start year of the worst window:", {lab: idx[int(np.argmin(w))] for lab, w in rows.items()})
