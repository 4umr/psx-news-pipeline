"""Do stocks repeat the same pattern every year, and do calendar effects exist on PSX? (11 Dec 2026)

A. Same-month pattern (each stock): rank stocks each month by their average excess return in THIS calendar month over
   the previous 5-10 years (past only); does the top fifth beat the bottom fifth this month? Liquid Rs 2m+.
   Also: stocks that rose in this month in at least 4 of the last 5 years ('repeat risers').
B. Market calendar (KSE-100 since 2007): month of year, day of week, turn of the month, after a 3% fall day,
   the day before a long weekend, results-season months. Averages vs all days, t, both halves.
"""
import os, sys, warnings
warnings.filterwarnings("ignore")
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); sys.path.insert(0, ROOT)
import numpy as np, pandas as pd
from pipeline import prices
raw = pd.read_csv(os.path.join(ROOT, "data", "history_2010.csv.gz"), parse_dates=["date"])
px = prices.adjust(raw)
AC = px.pivot(index="date", columns="sym", values="ac").sort_index()
V = px.pivot(index="date", columns="sym", values="val").sort_index().rolling(60, min_periods=40).median()
me = AC.groupby(AC.index.to_period("M")).tail(1).index
M = AC.loc[me].pct_change().clip(-0.6, 2)
M.index = M.index.to_period("M")
L = V.loc[me]; L.index = M.index
EX = M.sub(M.mean(axis=1), axis=0)
rows = []
for i, per in enumerate(M.index):
    if per.year < 2016: continue
    past = [p for p in M.index[:i] if p.month == per.month and p.year >= per.year - 10]
    if len(past) < 5: continue
    hist = EX.loc[past]
    n = hist.notna().sum(); avg = hist.mean().where(n >= 5)
    rise = (M.loc[past[-5:]] > 0).sum().where(M.loc[past[-5:]].notna().sum() == 5)
    prev = M.index[i - 1]
    ok = L.loc[prev] >= 2e6
    cur = EX.loc[per][ok & avg.notna()].dropna()
    a = avg[cur.index]
    if len(cur) < 50: continue
    q = pd.qcut(a.rank(method="first"), 5, labels=False) + 1
    rows.append(dict(per=per, top=cur[q == 5].mean(), bot=cur[q == 1].mean(),
                     rep=cur[rise[cur.index] >= 4].mean(), rep_n=int((rise[cur.index] >= 4).sum()),
                     never=cur[rise[cur.index] <= 1].mean()))
s = pd.DataFrame(rows).set_index("per")
sp = s.top - s.bot; t = sp.mean() / sp.std() * np.sqrt(len(sp))
print("A. SAME-MONTH PATTERN OF EACH STOCK (2016-2026, monthly)")
print(f"   historically best fifth for this month vs worst fifth: {sp.mean()*100:+.2f}% a month, t {t:.2f}, "
      f"won {(sp>0).mean()*100:.0f}% of months, 2016-20 {sp[sp.index.year<=2020].mean()*100:+.2f} / 2021-26 {sp[sp.index.year>=2021].mean()*100:+.2f}")
print(f"   'repeat risers' (rose in this month 4-5 of the last 5 years): {s.rep.mean()*100:+.2f}% a month vs all liquid stocks, "
      f"t {s.rep.mean()/s.rep.std()*np.sqrt(s.rep.notna().sum()):.2f}, ~{s.rep_n.mean():.0f} stocks a month")
print(f"   'repeat fallers' (rose in this month 0-1 of 5 years): {s.never.mean()*100:+.2f}% a month, t {s.never.mean()/s.never.std()*np.sqrt(s.never.notna().sum()):.2f}")

from pipeline.sources import scs
k = pd.DataFrame(scs.index_history(7000)); k["d"] = pd.to_datetime(k["date"].map(lambda x: f"{x:%Y-%m-%d}"))
k = k[k.d.dt.weekday < 5].set_index("d").sort_index()
c = k["kse_index_close"].astype(float); o = k["kse_index_open"].astype(float)
r = c.pct_change().dropna(); r = r[r.abs() < 0.2]
def line(name, x, base=r):
    t = (x.mean() - base.mean()) / (x.std() / np.sqrt(len(x)))
    h1, h2 = x[x.index.year <= 2016].mean(), x[x.index.year >= 2017].mean()
    print(f"   {name:34s} n {len(x):5d} avg {x.mean()*100:+.3f}%  up {(x>0).mean()*100:3.0f}%  vs all days t {t:+5.2f}  2007-16 {h1*100:+.3f} / 2017-26 {h2*100:+.3f}")
print(f"\nB. KSE-100 CALENDAR ({r.index[0]:%Y}-{r.index[-1]:%Y}), all days avg {r.mean()*100:+.3f}%, up {(r>0).mean()*100:.0f}%")
for i, dn in enumerate(["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]): line(dn, r[r.index.weekday == i])
pos = r.groupby(r.index.to_period("M")).cumcount(); neg = r.groupby(r.index.to_period("M")).cumcount(ascending=False)
line("turn of month (last day + first 3)", r[(pos <= 2) | (neg == 0)])
line("rest of the month", r[(pos > 2) & (neg > 0)])
prev = r.shift(1)
line("day after a 3%+ fall", r[prev <= -0.03]); line("day after a 3%+ rise", r[prev >= 0.03])
line("day after a 1.5-3% fall", r[(prev <= -0.015) & (prev > -0.03)])
gap = (o / c.shift(1) - 1).reindex(r.index); intr = (c / o - 1).reindex(r.index)
line("open-to-close after a 1%+ gap up", intr[gap >= 0.01], intr.dropna()); line("open-to-close after a 1%+ gap down", intr[gap <= -0.01], intr.dropna())
gaps = (r.index.to_series().diff().shift(-1).dt.days >= 4)
line("day before a 2+ day break", r[gaps.reindex(r.index).fillna(False)])
mo = r.groupby(r.index.to_period("M")).apply(lambda x: (1 + x).prod() - 1); mo.index = mo.index.to_timestamp()
print("\n   Month of year (KSE-100 monthly return, years up):")
for m in range(1, 13):
    x = mo[mo.index.month == m]
    print(f"     {pd.Timestamp(2000, m, 1):%b}: avg {x.mean()*100:+5.1f}%  up {(x>0).sum()}/{len(x)}  2007-16 {x[x.index.year<=2016].mean()*100:+5.1f} / 2017-26 {x[x.index.year>=2017].mean()*100:+5.1f}")
