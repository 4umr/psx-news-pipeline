"""Rotating capital through the teacher's dividend cycles (study18 trades) as a portfolio: N slots, a free slot takes
the next qualifying ex-date (by date), compounding; idle cash at the policy rate. Closed-trade values only (no
mark-to-market inside a trade: falls are understated). Run after study18.py."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1])); sys.path.insert(0, str(HERE))
import kse, study5  # noqa: E402

r = pd.read_csv(HERE / "study18_trades.csv.gz")
h = kse.load()["h"]
days = sorted(h.loc[h["date"] >= "2012-01-01", "date"].unique())
pos = {d: i for i, d in enumerate(days)}

def entry_day(row):
    i = pos.get(row["ex"])
    return None if i is None else i + (5 if row["kind"] == "C" else 0)

def sim(sub, n):
    sub = sub.copy(); sub["ei"] = sub.apply(entry_day, axis=1); sub = sub.dropna(subset=["ei"]).sort_values("ei")
    slots = [(0, 1.0 / n)] * n                     # (free from day index, value)
    taken, held_days = 0, 0
    for _, x in sub.iterrows():
        j = min(range(n), key=lambda k: slots[k][0])
        free, val = slots[j]
        if x["ei"] < free:
            continue
        gap = int(x["ei"] - free)                   # idle days at the T-bill rate
        rf = (1 + study5.rf_month(days[min(int(free), len(days) - 1)][:7])) ** (gap / 21)
        slots[j] = (int(x["ei"] + x["days"]), val * rf * (1 + x["ret"]))
        taken += 1; held_days += x["days"]
    end = len(days) - 1
    tot = sum(v * (1 + study5.rf_month(days[min(f, end)][:7])) ** (max(0, end - f) / 21) for f, v in slots)
    yrs = len(days) / 248
    return tot ** (1 / yrs) - 1, taken, held_days / (n * len(days))

for lab, sub in (("all payers, buy at ex-date close", r[r.kind == "A"]),
                 ("all payers, buy 5 sessions after", r[r.kind == "C"]),
                 ("banks, buy at ex-date close", r[(r.kind == "A") & r.bank]),
                 ("banks, buy 5 sessions after", r[(r.kind == "C") & r.bank]),
                 ("yield 10%+, buy 5 sessions after", r[(r.kind == "C") & (r.y >= .10)])):
    for n in (2, 4, 8):
        c, k, busy = sim(sub, n)
        print(f"{lab:36s} slots {n}: {c * 100:5.1f}%/yr  trades {k:4d}  money in trades {busy * 100:3.0f}% of the time")
k = h[h["member"].astype(bool) & (h["date"] >= "2012-01-01")].groupby("date")["tr"].mean()
print(f"KSE-100 members equal weight with dividends 2012-26: {((1 + k).prod() ** (248 / len(k)) - 1) * 100:.1f}%/yr")
