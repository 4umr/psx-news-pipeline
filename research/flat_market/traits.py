"""Traits known at the start of a month vs the next 12 months, split by what the KSE-100 then did. python traits.py"""
import pickle, sys, warnings; warnings.filterwarnings("ignore")
import numpy as np, pandas as pd
from pathlib import Path
R = Path(__file__).resolve().parents[2]; sys.path.insert(0, "."); from datetime import datetime; from pipeline.pf.data import index_series; k = index_series(datetime(2026, 12, 26)); k.index = pd.to_datetime(k.index); km = k.resample("ME").last(); km.index = km.index.strftime("%Y-%m")
A = pickle.load(open(R / "data/model2_v2.pkl", "rb"))["A"].copy(); print("f252 median", A.f252.median().round(3), "members a month", A.groupby("m").size().median())
m_ = pickle.load(open(R / "data/swing_mats.pkl", "rb")); T_ = m_["tri"].copy(); T_.index = pd.to_datetime(T_.index); TM = T_.where(T_ > 0).resample("ME").last(); TM.index = TM.index.strftime("%Y-%m"); fw = (TM.shift(-12) / TM - 1).stack()
A["f252"] = fw.reindex(pd.MultiIndex.from_arrays([A.m, A.sym])).values       # the share's own return with dividends (the panel's column is an excess return)
kf = km.shift(-12) / km - 1; A["k"] = A.m.map(kf); A = A.dropna(subset=["f252", "k"]); A["f252"] = A.f252.clip(-.95, 5)
A["st"] = np.where(A.k > .15, "up", np.where(A.k < -.15, "down", "flat")); A["ex"] = A.f252 - A.groupby("m").f252.transform("median")
print("months:", A.drop_duplicates("m").st.value_counts().to_dict()); print("flat months by year:", A[A.st == "flat"].drop_duplicates("m").m.str[:4].value_counts().sort_index().to_dict())
T = {"dividend yield 10%+": A.dy >= .10, "yield 6-10%": (A.dy >= .06) & (A.dy < .10), "no dividend": A.dy.fillna(0) <= 0, "profit growing 10%+": A.eg >= .10, "profit falling": A.eg < 0, "ROE 15%+ (5 yr)": A.roe5 >= 15, "no loss years": A.loss_any == 0, "had loss years": A.loss_any == 1,
 "P/E under 6": A.ep >= 1/6, "P/E 6-12": (A.ep < 1/6) & (A.ep >= 1/12), "P/E over 12 or loss": A.ep < 1/12, "calmest third": A.groupby("m").vol.rank(pct=True) <= .333, "wildest third": A.groupby("m").vol.rank(pct=True) > .667, "last year's winners (top fifth)": A.groupby("m").mom.rank(pct=True) > .8, "last year's losers": A.groupby("m").mom.rank(pct=True) <= .2,
 "above own 200-day": A.above200 == 1, "largest third": A.groupby("m")["size"].rank(pct=True) > .667}
T["yield 10%+ AND profit not falling"] = T["dividend yield 10%+"] & (A.eg >= 0); T["yield 10%+, profit ok, ROE 15%+"] = T["yield 10%+ AND profit not falling"] & T["ROE 15%+ (5 yr)"]; T["growth 10%+ AND ROE 15%+"] = T["profit growing 10%+"] & T["ROE 15%+ (5 yr)"]; T["wild + no dividend"] = T["wildest third"] & T["no dividend"]
for st in ("flat", "down", "up"):
    q = A[A.st == st]; print(f"\n== KSE-100 {st} over the next 12 months: KSE median {q.drop_duplicates('m').k.median():+.0%}; members median {q.f252.median():+.0%}, made money {(q.f252>0).mean():.0%}")
    rows = []
    for n, m in T.items():
        z = q[m.reindex(q.index)]; mm = z.groupby("m").ex.mean(); y = z.groupby(z.m.str[:4]).ex.mean(); rows.append((n, len(z), z.f252.median(), (z.f252 > 0).mean(), z.ex.median(), (z.ex > 0).mean(), (y > 0).sum(), len(y), (z.f252 < -.2).mean()))
    for r in sorted(rows, key=lambda r: -r[4]): print(f"  {r[0]:34s} n {r[1]:5d} median {r[2]:+4.0%} made money {r[3]:.0%} | vs middle share {r[4]:+4.0%} beat {r[5]:.0%} | years ahead {r[6]}/{r[7]} | lost 20%+ {r[8]:.0%}")
