"""Should a warning hold back a value swing call? The calls of 2012-2026 exactly as they are made (research/full_method/final.py),
split by what our own warnings said on the call day: model bottom fifth (among members, last month's scores), a lower-limit
close in the last 10 sessions, a buying burst (3x value, up 3%) in the last 10 sessions."""
import sys; sys.path.insert(0, "research/full_method"); from final import *
import pickle
t = public(BASE, NEAR, .20)[0].reset_index(drop=True)          # d = call day, s = stock, r = result, cw = KSE-100 basket the same days
A_ = pickle.load(open("data/model2_v2.pkl", "rb"))["A"]
def tab(c):                                                   # last completed month's rank among KSE-100 members (0 = worst)
    x = A_.pivot_table(index="m", columns="sym", values=c).rank(axis=1, pct=True); x.index = [str(pd.Period(m) + 1) for m in x.index]; return x
V = C * np.nan_to_num(Mvol) if "Mvol" in globals() else None
ch = pd.DataFrame(P).pct_change(fill_method=None).values
lock = pd.DataFrame(ch <= -.045).rolling(10, min_periods=1).max().values.astype(bool)      # a fall of about the old 5% limit or more
ds = {d: i for i, d in enumerate(DA)}; sj = {s: j for j, s in enumerate(S)}
t["i"] = [ds[str(d)[:10]] for d in t.d]; t["j"] = [sj[s] for s in t.s]
for c in ("pred", "comp"):
    x = tab(c); t[c] = [x.at[str(d)[:7], s] if str(d)[:7] in x.index and s in x.columns else np.nan for d, s in zip(t.d, t.s)]
t["fall"] = lock[t.i, t.j]
def L(q):
    return f"n {len(q):3d} won {(q.r>0).mean():4.0%} avg {q.r.mean():+6.1%} worst tenth {q.r.quantile(.1):+.0%} vs index {(q.r-q.cw).mean():+5.1%}" if len(q) else "n 0"
def two(nm, m): a = t[m]; print(f"{nm:52s} {L(a)} | 12-19 {L(a[a.d<'2020'])} | 20-26 {L(a[a.d>='2020'])}")
two("all calls", t.r.notna())
for c in ("pred", "comp"):
    two(f"{c}: bottom fifth", t[c] <= .2); two(f"{c}: not bottom fifth", t[c] > .2); two(f"{c}: top fifth", t[c] > .8)
two("fell 4.5%+ in one day in the last 10", t.fall); two("no such fall", ~t.fall)
