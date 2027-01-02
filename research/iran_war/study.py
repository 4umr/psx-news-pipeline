"""What PSX did in each shock and relief of the 2026 Iran war. First session = first PSX close after the news."""
import warnings
warnings.filterwarnings("ignore")
import numpy as np
import pandas as pd
D = pd.read_pickle("data/iran_war.pkl")
df, sec, idx, br = D["df"], D["sec"], D["idx"], D["brent"]
idx = idx["2025-04-01":]; r = idx.pct_change()
P = df.pivot_table(index="date", columns="sym", values="ac").reindex(idx.index).ffill()
V = df.pivot_table(index="date", columns="sym", values="val").reindex(idx.index).fillna(0)
S = pd.Series({s: str(sec.get(s, "")).upper() for s in P.columns})
R = P.pct_change()
print("== worst and best KSE-100 days since Jan 2026"); x = r["2026-01-01":].sort_values()
print((x.head(12) * 100).round(1).to_string()); print((x.tail(8) * 100).round(1).to_string())
shock = {"12-day war": "2025-06-13", "WAR starts 28 Feb": "2026-03-02", "ceasefire collapses 8 Jul": "2026-07-08", "Hormuz clashes 13 Jul": "2026-07-13",
         "Brent over 100, 23 Jul": "2026-07-23", "tanker + Saudi attacks 10 Sep": "2026-09-10", "Brent 117, 30 Oct": "2026-10-30", "8 tankers hit 16-17 Dec": "2026-12-17"}
relief = {"ceasefire 8 Apr": "2026-04-08", "Hormuz open 17 Apr": "2026-04-17", "interim deal 17 Jun": "2026-06-17", "talks early Nov": "2026-11-02", "hopes 11 Dec": "2026-12-11"}
REF = ["ATRL", "NRL", "PRL", "CNERGY"]; EP = ["OGDC", "PPL", "MARI", "POL"]; OMC = ["PSO", "APL", "SNGP", "SSGC"]
def path(s, k, n, d0):
    i = idx.index.searchsorted(pd.Timestamp(d0)); j = min(i - 1 + n, len(s) - 1)
    return s.iloc[j] / s.iloc[i - 1] - 1
def eq(names): return (1 + R[[n for n in names if n in R]].mean(axis=1)).cumprod()
G = {"KSE-100": idx, "Refineries": eq(REF), "Oil & gas producers": eq(EP), "Fuel sellers, gas cos": eq(OMC)}
for nm, key in (("Banks", "COMMERCIAL BANKS"), ("Cement", "CEMENT"), ("Fertilizer", "FERTILIZER"), ("Power", "POWER GENERATION"), ("Autos", "AUTOMOBILE ASSEMBLER"), ("Technology", "TECHNOLOGY"), ("Textile", "TEXTILE COMPOSITE"), ("Pharma", "PHARMACEUTICALS"), ("Food", "FOOD")):
    m = [s for s in P if S[s].startswith(key)]; G[nm] = eq(m)
for title, ev in (("SHOCKS", shock), ("RELIEF", relief)):
    for n in (1, 5, 20):
        print(f"\n== {title}: change from the last close before, after {n} session(s), %")
        print(pd.DataFrame({e: {g: path(s, e, n, d) * 100 for g, s in G.items()} for e, d in ev.items()}).round(1).to_string())
print("\n== March 2026 day by day"); w = idx["2026-02-25":"2026-04-20"]; b = br.reindex(w.index, method="ffill")
print(pd.DataFrame({"kse": w.round(0), "chg": (r.reindex(w.index) * 100).round(1), "brent": b.round(1), "ref": (G["Refineries"].pct_change().reindex(w.index) * 100).round(1), "ep": (G["Oil & gas producers"].pct_change().reindex(w.index) * 100).round(1), "val_bn": (V.sum(axis=1).reindex(w.index) / 1e9).round(0)}).to_string())
