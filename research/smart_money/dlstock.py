import sys, os, json
sys.path.insert(0, "/home/user/psx-news-pipeline")
import pandas as pd
from pipeline.sources import khi
h = pd.read_csv("data/history_2010.csv.gz", usecols=["date", "sym", "c", "v"])
h = h[h.date >= "2021-01-01"]
h["val"] = h.c * h.v
liq = h.groupby("sym")["val"].median()
syms = sorted(liq[liq >= 2e6].index)
print("symbols", len(syms), flush=True)
os.makedirs("stk", exist_ok=True)
for i, s in enumerate(syms):
    p = f"stk/{s}.json"
    if os.path.exists(p):
        continue
    out = {}
    for k, fn in (("mts", lambda: khi.mts(s, "2021-01-01", "2026-12-07")),
                  ("fut", lambda: khi.futures_oi(s, "2021-01-01", "2026-12-07")),
                  ("deliv", lambda: khi.settlement_hist(s, "2016-01-01", "2026-12-07"))):
        try:
            out[k] = fn()
        except Exception as e:
            out[k] = None
    json.dump(out, open(p, "w"))
    if i % 25 == 0:
        print(i, s, {k: len(v or []) for k, v in out.items()}, flush=True)
print("done", flush=True)
