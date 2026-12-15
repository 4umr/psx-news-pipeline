import sys, json
sys.path.insert(0, 'research/dividend_swing'); sys.path.insert(0, '.')
import numpy as np, pandas as pd
import kse, study15, study5
from datetime import datetime
h = kse.load()["h"]
p = pd.read_csv('research/dividend_swing/kse_panel11.csv.gz')
for c in ("v2", "cons"): p[c] = p[c].astype(bool)
p["all_"] = True; p["sell"] = (p["y"] <= 0.08) | ~p["cons"]; p["inc_buy"] = p["v2"] & (p["above200"] == 1)
mr = h.assign(g=1 + h["tr"].fillna(0)).groupby(["sym", "m"])["g"].prod().sub(1).unstack()
mr = mr.loc[:, [c for c in mr.columns if "2011-12" <= c <= "2026-12"]]
dec = study15.decisions(p, mr)
idx = study5.index_series(datetime(2026, 12, 16)); idx.index = [str(i)[:10] for i in idx.index]
END = "2026-12-11"
out = {}
for lab, sm in (("1y", "2025-11"), ("2y", "2024-11"), ("3y", "2023-11")):
    pre = study15.simulate(h, dec, sm, wht=0, cgt=0, band=0.05, end=END)
    post = study15.simulate(h, dec, sm, band=0.05, end=END)
    d0 = pre["nav"].index[0]
    ii = idx[(idx.index >= d0) & (idx.index <= END)]
    out[lab] = (pre["end"] / 5e5 - 1, post["after_exit_tax"] / 5e5 - 1, ii.iloc[-1] / ii.iloc[0] - 1, d0)
    print(lab, d0, f"system before tax {out[lab][0]*100:+.1f}%  after all tax {out[lab][1]*100:+.1f}%  KSE-100 {out[lab][2]*100:+.1f}%")
json.dump({k: v[:3] for k, v in out.items()}, open('/tmp/claude-0/s/835112288022/scratchpad/sys_windows.json', 'w'))
