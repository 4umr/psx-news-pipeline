"""Model study, 24 Dec 2026: month-end panel of KSE-100 members (point-in-time proxy, research/dividend_swing/kse.py) with
the live model's 8 inputs, the study's other fundamentals and ~25 inputs from published research, all known at the
month-end close. Targets: total return from the NEXT session's open, 1 and 3 months, minus the members' average.
Run: python research/model2/panel.py  (needs data/kse_cache.pkl)  -> data/model2_panel.pkl (git-ignored)"""
import pickle, sys, warnings
from pathlib import Path
import numpy as np, pandas as pd
warnings.filterwarnings("ignore")
ROOT = Path(__file__).resolve().parents[2]
h = pickle.load(open(ROOT / "data/kse_cache.pkl", "rb"))["h"]
P = pd.read_csv(ROOT / "research/dividend_swing/kse_panel11.csv.gz")
pv = lambda c: h.pivot(index="date", columns="sym", values=c).sort_index()
TRI, AC, AO, C, O, H, L, V, F = (pv(c) for c in ("tri", "adj_c", "adj_o", "c", "o", "h", "l", "v", "F"))
TR = pv("tr").clip(-.25, .25); VAL = C * V
MK = h.drop_duplicates("date").set_index("date")["uni_ew"].reindex(TR.index)
S = {}
lr = np.log1p(TR.fillna(0)).where(TR.notna())
cs = lambda a, b: lr.shift(b).rolling(a - b, min_periods=int((a - b) * .7)).sum()
S["mom6"] = cs(126, 21); S["mom12_7"] = cs(252, 126); S["rev5"] = cs(5, 0); S["mom3"] = cs(63, 0)
S["max5"] = TR.rolling(21, min_periods=15).apply(lambda x: np.sort(x)[-5:].mean(), raw=True)
cov = TR.mul(MK, axis=0).rolling(250, min_periods=150).mean().sub(TR.rolling(250, min_periods=150).mean().mul(MK.rolling(250, min_periods=150).mean(), axis=0))
B = cov.div(MK.rolling(250, min_periods=150).var(), axis=0); S["beta"] = B
RES = TR - B.shift(1).mul(MK, axis=0)
S["ivol"] = RES.rolling(60, min_periods=40).std()
S["resmom"] = RES.shift(21).rolling(231, min_periods=150).sum() / RES.shift(21).rolling(231, min_periods=150).std()
S["amihud"] = np.log((TR.abs() / VAL.replace(0, np.nan)).rolling(60, min_periods=30).mean())
S["volup"] = np.log(VAL.rolling(20, min_periods=12).mean() / VAL.rolling(120, min_periods=80).mean())
S["volch"] = TR.rolling(20, min_periods=15).std() / TR.rolling(120, min_periods=80).std()
S["posdays"] = (TR > 0).where(TR.notna()).rolling(120, min_periods=80).mean()
intr = np.log((C / O).where((O > 0) & (C > 0))).clip(-.2, .2); S["intraday"] = intr.rolling(60, min_periods=40).sum()
S["overnight"] = (lr - intr).rolling(60, min_periods=40).sum()
S["clv"] = ((C - L) / (H - L).replace(0, np.nan)).rolling(20, min_periods=10).mean()
S["skew"] = TR.rolling(120, min_periods=80).skew()
S["m50"] = AC / AC.rolling(50, min_periods=40).mean() - 1; S["m200"] = AC / AC.rolling(200, min_periods=150).mean() - 1
S["updown"] = np.log((VAL.where(TR > 0, 0).rolling(60, min_periods=40).sum() + 1) / (VAL.where(TR < 0, 0).rolling(60, min_periods=40).sum() + 1))
big = VAL / VAL.shift(1).rolling(60, min_periods=40).mean()
S["bigvol"] = TR.where(big > 3).rolling(40, min_periods=1).sum().fillna(0)
S["lt_rev"] = cs(1000, 252)
S["size"] = np.log(pv("mcap"))
MR = MK.rolling(20).sum()
S["divnear"] = pv("div").rolling(60, min_periods=1).sum() / C
idx = {d: i for i, d in enumerate(TR.index)}; col = {s: j for j, s in enumerate(TR.columns)}
ii = P["date"].map(idx).values; jj = P["sym"].map(col).values
for k, M in S.items():
    P[k] = M.reindex(index=TR.index, columns=TR.columns).values[ii, jj]
# sector-relative versions
for a, b in (("mom", "mom_sr"), ("rev", "rev_sr"), ("mom3", "mom3_sr"), ("y", "y_sr"), ("ep", "ep_sr"), ("bp", "bp_sr")):
    P[b] = P[a] - P.groupby(["m", "sector"])[a].transform("mean")
ev = pd.read_csv(ROOT / "research/edge/pead_events.csv.gz", parse_dates=["date"]).sort_values("date")
q = P[["sym", "date"]].copy(); q["dt"] = pd.to_datetime(q["date"]) - pd.Timedelta(days=1); q = q.reset_index().sort_values("dt")
mm = pd.merge_asof(q, ev[["sym", "date"]].rename(columns={"date": "rd"}).assign(dt=ev["date"].values), on="dt", by="sym").set_index("index").sort_index()
P["since_res"] = (mm["dt"] - mm["rd"]).dt.days.where(lambda x: x <= 200)
P["ear_fresh"] = P["ear"] * np.exp(-P["since_res"].fillna(200) / 45)
P["sue_fresh"] = P["sue"] * np.exp(-P["since_res"].fillna(200) / 45)
# targets: from the next session's open to the close 21 / 63 sessions later, total return
T, A, Aop = TRI.ffill().values, AC.values, AO.values
n = len(TR)
def fwd(k):
    out = np.full(len(P), np.nan)
    for r, (i, j) in enumerate(zip(ii, jj)):
        if i + k >= n: continue
        g = (Aop[i + 1, j] / A[i + 1, j]) if Aop[i + 1, j] and A[i + 1, j] == A[i + 1, j] else 1.0
        base = T[i + 1, j] * g if np.isfinite(T[i + 1, j]) else T[i, j]
        out[r] = T[i + k, j] / base - 1
    return out
P["r21"], P["r63"] = fwd(21), fwd(63)
hh, ll, cc = H.values, L.values, C.values
P["lock"] = [bool(i + 1 < n and hh[i + 1, j] == ll[i + 1, j] and cc[i + 1, j] > cc[i, j] * 1.045) for i, j in zip(ii, jj)]
for k in (21, 63):
    P[f"x{k}"] = P[f"r{k}"].clip(-.6, 1.5) - P[f"r{k}"].clip(-.6, 1.5).groupby(P["m"]).transform("mean")
NEW = list(S) + ["mom_sr", "rev_sr", "mom3_sr", "y_sr", "ep_sr", "bp_sr", "since_res", "ear_fresh", "sue_fresh"]
P.attrs["new"] = NEW
P.to_pickle(ROOT / "data/model2_panel.pkl"); print(P.shape, P.m.min(), P.m.max(), len(NEW))
R = P.copy()
print(f"{'input':10s} cover  IC 1m (t)      2011-18  2019-26 | IC 3m (t, every 3rd month)")
rows = []
for c in ["sue", "ear", "good", "mom", "rev", "vol", "hi", "seas", "y", "ep", "bp", "fscore", "roe5", "sec3", "eg"] + NEW:
    def ic(t):
        return P.dropna(subset=[c, t]).groupby("m").apply(lambda g: g[c].corr(g[t], method="spearman") if len(g) > 25 else np.nan).dropna()
    a, b = ic("x21"), ic("x63").iloc[::3]
    tt = lambda x: x.mean() / x.std() * len(x) ** .5
    rows.append((abs(tt(a)), f"{c:10s} {P[c].notna().mean():.0%}  {a.mean():+.3f} ({tt(a):+.1f})  {a[a.index<'2019'].mean():+.3f}  {a[a.index>='2019'].mean():+.3f} | {b.mean():+.3f} ({tt(b):+.1f})"))
for _, l in sorted(rows, reverse=True): print(l)
