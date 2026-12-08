"""Who is 'smart money' on PSX? Weekly NCCPL flows by investor type and sector (scstrade, 2019-2026).
For each week and sector: 4-week net / gross of each investor type (-1 all selling .. +1 all buying). Outcome: the
sector's equal-weight liquid stocks (Rs 2m+, adjusted) from the NEXT session's close after the week (flows are
published after the close) over 4 and 12 weeks, minus all liquid stocks. Market level: all sectors summed vs the
equal-weight liquid market's own forward return (absolute). Halves 2019-22 / 2023-26."""
import json
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, "/home/user/psx-news-pipeline")
from pipeline import prices  # noqa: E402

D = "data/"  # run from the repo root: data/flows_by_type.csv.gz, data/history_2010.csv.gz (+ .sectors.json)
fl = pd.read_csv(D + "flows_by_type.csv.gz")
fl = fl[~fl["sector"].isin(["DEBT MARKET"])]
fl["gross"] = fl["buy"].abs() + fl["sell"].abs()
fl["week"] = pd.to_datetime(fl["week"])
sect = json.load(open(D + "history_2010.sectors.json"))

px = prices.adjust(prices.load(__import__("pathlib").Path(D + "history_2010.csv.gz")))
px = px[px["date"] >= "2018-10-01"]
px["val"] = px["c"] * px["v"]
px["adtv"] = px.groupby("sym")["val"].transform(lambda s: s.rolling(20, min_periods=10).median())
px["sector"] = px["sym"].map(sect).fillna("").str.upper()
dates = np.array(sorted(px["date"].unique()))
wide = px.pivot(index="date", columns="sym", values="ac")
liq = px.pivot(index="date", columns="sym", values="adtv") >= 2e6


def fwd(d, h_weeks):
    """Equal-weight forward returns per stock from the first session after d, h weeks later."""
    i = np.searchsorted(dates, np.datetime64(d), side="right")
    j = i + 5 * h_weeks
    if j >= len(dates):
        return None
    a, b = wide.iloc[i], wide.iloc[j]
    ok = liq.iloc[i] & a.notna() & b.notna()
    return (b[ok] / a[ok] - 1)


weeks = sorted(fl["week"].unique())
types = sorted(fl["who"].unique())
INST = ["FIPI", "MUTUAL FUNDS", "INSURANCE COMPANIES", "BANKS / DFI", "COMPANIES"]
rows = []
for k, w in enumerate(weeks):
    if k < 3:
        continue
    win = fl[(fl["week"] > weeks[k - 4]) & (fl["week"] <= w)] if k >= 4 else fl[fl["week"] <= w]
    g = win.groupby(["sector", "who"])[["net", "gross"]].sum()
    out = {}
    for h in (4, 12):
        out[h] = fwd(w, h)
    if out[4] is None:
        continue
    for sec in win["sector"].unique():
        rec = {"week": w, "sector": sec}
        for t in types:
            if (sec, t) in g.index and g.loc[(sec, t), "gross"] > 0:
                rec[t] = g.loc[(sec, t), "net"] / g.loc[(sec, t), "gross"]
        inst = g.loc[[(sec, t) for t in INST if (sec, t) in g.index]]
        rec["INST"] = inst["net"].sum() / inst["gross"].sum() if len(inst) and inst["gross"].sum() > 0 else np.nan
        for h in (4, 12):
            r = out[h]
            if r is None:
                continue
            mk = r.mean()
            members = [s for s in r.index if sect.get(s, "").upper() == sec]
            rec[f"mkt{h}"] = mk
            if sec != "ALL OTHER SECTORS" and len(members) >= 3:
                rec[f"x{h}"] = r[members].mean() - mk
        rows.append(rec)
S = pd.DataFrame(rows)
S.to_pickle(D + "flow_samples.pkl")
sec = S[S["sector"] != "ALL OTHER SECTORS"].dropna(subset=["x4"])
print("sector-weeks", len(sec), "weeks", sec["week"].nunique())


def spread(df, col, h):
    d = df.dropna(subset=[col, f"x{h}"]).copy()
    d["q"] = d.groupby("week")[col].rank(pct=True)
    top, bot = d[d["q"] > 0.7], d[d["q"] <= 0.3]
    res = []
    for lo, hi in (("2019", "2023"), ("2023", "2027")):
        tt, bb = top[(top.week >= lo) & (top.week < hi)][f"x{h}"].mean(), bot[(bot.week >= lo) & (bot.week < hi)][f"x{h}"].mean()
        res.append((tt - bb) * 100)
    # non-overlapping weeks for a t-stat
    step = h
    wk = sorted(d["week"].unique())[::step]
    dd = d[d["week"].isin(wk)]
    per = dd.groupby("week").apply(lambda x: x[x.q > 0.7][f"x{h}"].mean() - x[x.q <= 0.3][f"x{h}"].mean()).dropna()
    t = per.mean() / (per.std() / np.sqrt(len(per))) if len(per) > 3 else np.nan
    yrs = d.groupby(d.week.dt.year).apply(lambda x: x[x.q > 0.7][f"x{h}"].mean() - x[x.q <= 0.3][f"x{h}"].mean())
    return ((top[f"x{h}"].mean() - bot[f"x{h}"].mean()) * 100, res, t, (yrs > 0).sum(), len(yrs))


print("\nSECTOR LEVEL: sectors most bought by the group (top 30% of 4-week net/gross) minus most sold (bottom 30%),"
      " next 4 / 12 weeks vs all liquid stocks")
for t in types + ["INST"]:
    for h in (4, 12):
        sp, halves, tt, yp, yn = spread(sec, t, h)
        print(f"  {t:28s} {h:2d}w  spread {sp:+5.2f}%  halves {halves[0]:+5.2f} / {halves[1]:+5.2f}  t {tt:+4.1f}  years+ {yp}/{yn}")

print("\nTRAP: individuals buying (top 30%) while institutions sell (bottom 30%) in the same sector-week")
for h in (4, 12):
    d = sec.dropna(subset=["INDIVIDUALS", "INST", f"x{h}"]).copy()
    d["qi"] = d.groupby("week")["INDIVIDUALS"].rank(pct=True)
    d["qn"] = d.groupby("week")["INST"].rank(pct=True)
    trap = d[(d.qi > 0.7) & (d.qn <= 0.3)]
    smart = d[(d.qi <= 0.3) & (d.qn > 0.7)]
    for nm, x in (("trap (retail in, institutions out)", trap), ("reverse (institutions in, retail out)", smart)):
        yrs = x.groupby(x.week.dt.year)[f"x{h}"].mean()
        print(f"  {nm:40s} {h:2d}w n {len(x):4d} avg {x[f'x{h}'].mean()*100:+5.2f}% median {x[f'x{h}'].median()*100:+5.2f}% "
              f"beat {(x[f'x{h}']>0).mean()*100:3.0f}%  halves {x[x.week<'2023'][f'x{h}'].mean()*100:+5.2f} / "
              f"{x[x.week>='2023'][f'x{h}'].mean()*100:+5.2f}  years+ {(yrs>0).sum()}/{len(yrs)}")

print("\nMARKET LEVEL: all sectors summed, 4-week net/gross; equal-weight liquid market's own return next 4 / 12 weeks")
mk = []
for k, w in enumerate(weeks[4:], 4):
    win = fl[(fl["week"] > weeks[k - 4]) & (fl["week"] <= w)]
    g = win.groupby("who")[["net", "gross"]].sum()
    rec = {"week": w}
    for t in types:
        if t in g.index and g.loc[t, "gross"] > 0:
            rec[t] = g.loc[t, "net"] / g.loc[t, "gross"]
    i = g.loc[[t for t in INST if t in g.index]]
    rec["INST"] = i["net"].sum() / i["gross"].sum()
    for h in (4, 12):
        r = fwd(w, h)
        rec[f"m{h}"] = r.mean() if r is not None else np.nan
    mk.append(rec)
M = pd.DataFrame(mk).dropna(subset=["m4"])
for t in types + ["INST"]:
    for h in (4, 12):
        d = M.dropna(subset=[t, f"m{h}"])
        hi, lo = d[d[t] >= d[t].quantile(0.7)][f"m{h}"].mean(), d[d[t] <= d[t].quantile(0.3)][f"m{h}"].mean()
        c1 = d[d.week < "2023"][[t, f"m{h}"]].corr().iloc[0, 1]
        c2 = d[d.week >= "2023"][[t, f"m{h}"]].corr().iloc[0, 1]
        print(f"  {t:28s} {h:2d}w  after heavy buying {hi*100:+5.2f}%  after heavy selling {lo*100:+5.2f}%  "
              f"corr halves {c1:+.2f} / {c2:+.2f}")
