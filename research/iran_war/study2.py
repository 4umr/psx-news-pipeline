import sys, io, contextlib
sys.path.insert(0, "research/iran_war")
with contextlib.redirect_stdout(io.StringIO()):
    from study import *   # noqa: F403
ev = list(shock.items())
names = REF + EP + ["PSO", "APL", "SNGP", "SSGC", "HUBC", "FFC", "EFERT", "ENGROH", "FATIMA", "LUCK", "DGKC", "MLCF", "FCCL", "MEBL", "UBL", "HBL", "MCB", "BAFL", "NBP", "BOP", "SYS", "TRG", "AIRLINK", "INDU", "SAZEW", "NML", "ILP", "SEARL", "PNSC", "PIBTL", "PSX", "ATRL"]
names = [n for n in dict.fromkeys(names) if n in P]
T = pd.DataFrame({n: {**{f"d1 {e[:14]}": path(P[n], e, 1, d) * 100 for e, d in ev}, "war 5d": path(P[n], "", 5, "2026-03-02") * 100, "war 20d": path(P[n], "", 20, "2026-03-02") * 100,
    "war to 7Apr": (P[n]["2026-04-07"] / P[n]["2026-02-27"] - 1) * 100, "8Apr": R[n]["2026-04-08"] * 100, "Jul8 20d": path(P[n], "", 20, "2026-07-08") * 100,
    "Nov2 20d": path(P[n], "", 20, "2026-11-02") * 100, "since 27Feb": (P[n].iloc[-1] / P[n]["2026-02-27"] - 1) * 100} for n in names}).T
print(T.round(1).to_string())
print("\n== share of money traded, 20 sessions before / first 5 / sessions 6-20 after 2 Mar; and July")
g2 = {"Refineries": REF, "Oil & gas producers": EP, "Fuel sellers, gas cos": OMC}
for nm, key in (("Banks", "COMMERCIAL BANKS"), ("Cement", "CEMENT"), ("Fertilizer", "FERTILIZER"), ("Technology", "TECHNOLOGY"), ("Power", "POWER GENERATION"), ("Textile", "TEXTILE COMPOSITE")):
    g2[nm] = [s for s in P if S[s].startswith(key)]
tot = V.sum(axis=1); o = {}
for lab, d0 in (("Mar", "2026-03-02"), ("Jul", "2026-07-08"), ("Dec", "2026-12-17")):
    i = V.index.searchsorted(pd.Timestamp(d0))
    for w, a, b in (("before", i - 20, i), ("1-5", i, i + 5), ("6-20", i + 5, i + 20)):
        b = min(b, len(V)); o[f"{lab} {w}"] = {g: V[m].iloc[a:b].sum().sum() / tot.iloc[a:b].sum() * 100 for g, m in g2.items()} | {"total Rs bn a day": tot.iloc[a:b].mean() / 1e9}
print(pd.DataFrame(o).round(1).to_string())
top = lambda a, b: (V.loc[a:b].mean() / 1e9).sort_values(ascending=False).head(10).round(2).to_dict()
print("most traded 2-6 Mar", top("2026-03-02", "2026-03-06")); print("most traded 8-14 Jul", top("2026-07-08", "2026-07-14")); print("last 5 sessions", top("2026-12-28", "2027-01-01"))
print("\n== daily link with the change in Brent the day before (Mar-Dec 2026), and same day")
b = br.reindex(pd.bdate_range("2026-02-20", "2026-12-31")).ffill().pct_change()
for g, s in G.items():
    x = s.pct_change()["2026-03-03":"2026-12-31"]; lag = b.shift(1).reindex(x.index); ok = x.notna() & lag.notna()
    c = np.polyfit(lag[ok], x[ok], 1)[0]; rel = (x - r.reindex(x.index))
    print(f"{g:24} KSE move per +10% Brent: {c*1000/100:+.1f}%  corr {np.corrcoef(lag[ok], x[ok])[0,1]:+.2f}   against the index {np.polyfit(lag[ok], rel[ok],1)[0]*10:+.1f}% corr {np.corrcoef(lag[ok], rel[ok])[0,1]:+.2f}")
print("\n== sell at the first close after the news, or hold? KSE-100 from that close")
for e, d in ev + list(relief.items()):
    i = idx.index.searchsorted(pd.Timestamp(d)); z = idx.iloc[i:]
    low = z.iloc[:41].min() / z.iloc[0] - 1
    print(f"{e:32}" + " ".join(f"{n}s {z.iloc[min(n, len(z)-1)]/z.iloc[0]-1:+.1%}" for n in (1, 5, 20, 40, 60)) + f"  lowest in 40s {low:+.1%} on session {int(np.argmin(z.iloc[:41].values))}")
k = pd.read_pickle("data/kse_ohlc.pkl")["c"]; k = pd.concat([k, idx[idx.index > k.index[-1]]]); q = k.pct_change()
print("\n== every KSE-100 day of -3% or worse", k.index[0].date())
for a, z in (("2008", "2017"), ("2018", "2027"), ("2008", "2027")):
    d = [i for i in np.where(q <= -.03)[0] if a <= str(k.index[i].year) <= z]
    print(a, z, "cases", len(d), " ".join(f"{n}s avg {np.mean([k.iloc[i+n]/k.iloc[i]-1 for i in d if i+n<len(k)]):+.1%} up {np.mean([k.iloc[i+n]>k.iloc[i] for i in d if i+n<len(k)]):.0%}" for n in (1, 5, 20, 60, 120)))
print("\n== buying in 3 parts (first close, after 5 and 10 sessions) against all at the first close; value after 60 sessions")
for e, d in ev:
    i = idx.index.searchsorted(pd.Timestamp(d))
    if i + 60 < len(idx): e60 = idx.iloc[i + 60]; print(f"{e:32} all {e60/idx.iloc[i]-1:+.1%}  parts {np.mean([e60/idx.iloc[i+n]-1 for n in (0,5,10)]):+.1%}")
