import sys, io, contextlib
sys.path.insert(0, "research/iran_war")
with contextlib.redirect_stdout(io.StringIO()):
    from study import *   # noqa: F403
for d in ("2026-03-02", "2026-03-09", "2026-04-08", "2026-07-08", "2026-07-14"):
    x = df[df.date == d]; c = x.c / x.ref - 1; lo = x.l / x.ref - 1; op = x.o / x.ref - 1
    print(d, "shares", len(x), "closed at the lower limit", (c <= -.095).sum(), "upper", (c >= .095).sum(), "touched lower", (lo <= -.095).sum(), "median open %.1f%% close %.1f%%" % (op.median()*100, c.median()*100), "value Rs bn %.0f" % (x.val.sum()/1e9))
b = idx
print("index 27 Feb", b["2026-02-27"], "1 Jan", b.iloc[-1], "Brent", br["2026-02-27"], br.iloc[-1])
e = P.loc["2027-01-01"] / P.loc["2026-02-27"] - 1
i = idx.index.searchsorted(pd.Timestamp("2026-03-02"))
print("bought at 2 Mar close -> 1 Jan", b.iloc[-1]/b.iloc[i]-1, "9 Mar close ->", b.iloc[-1]/b["2026-03-09"]-1)
Q = P.iloc[i+20]/P.iloc[i]-1; print("share of shares higher 20 sessions after the 2 Mar close", (Q > 0).mean(), "60:", (P.iloc[i+60]/P.iloc[i]-1 > 0).mean(), "median60", (P.iloc[i+60]/P.iloc[i]-1).median())
for g in ("Refineries", "Oil & gas producers"):
    s = G[g]; print(g, "from 2 Mar close: 5s %.1f 20s %.1f 60s %.1f" % tuple((s.iloc[i+n]/s.iloc[i]-1)*100 for n in (5, 20, 60)), "index", *[round((b.iloc[i+n]/b.iloc[i]-1)*100, 1) for n in (5, 20, 60)])
m = pd.DataFrame({k: v.resample("ME").last().pct_change()*100 for k, v in {"KSE": idx, "Brent": br, "Ref": G["Refineries"], "EP": G["Oil & gas producers"]}.items()})["2026-01":"2026-12"]; print(m.round(1).to_string()); print(m.corr().round(2).to_string())
print("big Brent days (+5%) and refineries next session"); bb = br.pct_change(); rr = G["Refineries"].pct_change()
k = [d for d in bb.index[bb >= .05] if d >= pd.Timestamp("2026-03-02")]; o = [(rr[rr.index > d].iloc[0], r[r.index > d].iloc[0]) for d in k if len(r[r.index > d])]
o = pd.DataFrame(o, columns=["ref", "kse"]); print(len(o), "ref avg %.1f%% up %.0f%%, kse avg %.1f%% up %.0f%%, ref beat %.0f%%" % (o.ref.mean()*100, (o.ref>0).mean()*100, o.kse.mean()*100, (o.kse>0).mean()*100, (o.ref>o.kse).mean()*100))
