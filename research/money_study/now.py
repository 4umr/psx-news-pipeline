import sys, warnings, json
warnings.filterwarnings("ignore")
sys.path.insert(0, r"C:\Users\umera\Documents\new pipeline")
import pandas as pd
from datetime import datetime
from pipeline.pf import data as pfd, select
k = pfd.clean_index(pfd.index_series(datetime(2026,12,6))); k = k[~k.index.duplicated()].sort_index()
me = k.resample("ME").last()
print("last", k.index[-1].date(), round(k.iloc[-1]), "| 200-day avg", round(k.rolling(200).mean().iloc[-1]), "| 10-month avg (Nov end)", round(me.iloc[-2-9:-1].mean() if False else me.rolling(10).mean().iloc[-2]), "Nov close", round(me.iloc[-2]))
u = select.universe().copy()
u = u.drop(u[(u["name"].str.contains("defaulter", case=False)) | (u["ttm"] < 0)].index)
z = lambda s: (s.rank(pct=True) - s.rank(pct=True).mean()) / s.rank(pct=True).std()
u["sc"] = pd.concat([z(u["gro"]), z(u["mom"]), -z(u["vol"])], axis=1).mean(axis=1, skipna=True)
picks, cnt = [], {}
for s in u["sc"].sort_values(ascending=False).index:
    sec = u.loc[s, "sector"]
    if cnt.get(sec, 0) >= 2: continue
    picks.append(s); cnt[sec] = cnt.get(sec, 0) + 1
    if len(picks) == 20: break
print("as of", u.attrs.get("date"))
for s in picks:
    r = u.loc[s]
    print(f"{s:8s} {r['name'][:32]:32s} {r['sector'][:28]:28s} px {r['price']:9.2f} growth {'n/a' if r['gro']!=r['gro'] else f'{r.gro*100:+.0f}%':>6s} 12-1m {r['mom']*100:+6.1f}% vol {r['vol']*100:4.1f}% div {r['dy']*100:4.1f}%")
json.dump(picks, open("picks_now.json","w"))
