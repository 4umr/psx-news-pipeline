"""Teacher's rules as the Income engine, 2012-2026 vs the current engine (study17). Run: python research/dividend_swing/study17.py"""
import sys
from pathlib import Path
import pandas as pd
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
p["at_high"] = p["adj_c"] >= 0.98 * p["hi250"]
a200 = p["above200"] == 1
p["cur_buy"] = p["v2"] & a200
p["cur_sell"] = (p["y"] <= 0.08) | ~p["cons"]
p["sir_buy"] = p["cons"] & (p["y"] >= 0.10)
p["sirT_buy"] = p["v2"]                                   # + trap rule (power / chemical only after a raise)
p["sirT200_buy"] = p["v2"] & a200
p["sir_sell"] = (p["at_high"] & ~p["raised"]) | (p["y"] <= 0.08) | ~p["cons"]
mr = h.assign(g=1 + h["tr"].fillna(0)).groupby(["sym", "m"])["g"].prod().sub(1).unstack()
mr = mr.loc[:, [c for c in mr.columns if "2011-12" <= c <= "2026-12"]]
base = study14.run_w(p, mr, "cur_buy", "cur_sell", "y")
print(study5.stats(base, "CURRENT (v2 + 200d, sell at 8%), yield w"))
for lab, b in [("SIR pure (yield 10%+, sell at peak w/o raise)", "sir_buy"), ("SIR + trap rule", "sirT_buy"),
               ("SIR + trap + 200-day", "sirT200_buy")]:
    for w in ("eq", "y"):
        r = study14.run_w(p, mr, b, "sir_sell", w)
        print(study5.stats(r, f"{lab} [{w}]"))
        print("     " + study14.diff_line("vs current", r, base))
        for a, z in (("2012-18", "2018-12"), ("2019-26", "2026-12")):
            rr, bb = r[(r.index >= (a[:4] + "-01")) & (r.index <= z)], base[(base.index >= (a[:4] + "-01")) & (base.index <= z)]
            print(f"       {a}: {((1 + rr).prod() ** (12 / len(rr)) - 1) * 100:5.1f}% vs {((1 + bb).prod() ** (12 / len(bb)) - 1) * 100:5.1f}%")
