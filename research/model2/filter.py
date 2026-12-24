"""Agreement score as a filter inside the two engines (growth: model top 10 / keep 20 among stocks with k >= x)."""
import sys, warnings, io, contextlib; warnings.filterwarnings("ignore")
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]; sys.path[:0] = [str(ROOT / "research/model2"), str(ROOT), str(ROOT / "research/dividend_swing")]
with contextlib.redirect_stdout(io.StringIO()):
    exec(open(ROOT / "research/model2/agree.py").read().replace("Path(__file__).resolve().parents[2]", f'Path("{ROOT}")'))
    exec(open(ROOT / "research/model2/robust.py").read().split("def sc(")[0].replace("Path(__file__).resolve().parent", f'Path("{ROOT}/research/model2")'))
    s_ = open(ROOT / "research/model2/robust.py").read(); exec(s_[s_.index("src = open("):s_.index("I = inc()")])
K = {(s, m): k for s, m, k in zip(Z.sym, Z.m, Z.k)}; S0 = pd.Series(D["Aold"].values, index=M.P.index); kk = pd.Series([K.get((s, m), 0) for s, m in zip(M.P.sym, M.P.m)], index=M.P.index)
c = lambda x: ((1 + x).prod() ** (12 / len(x)) - 1) * 100; dd = lambda r: ((1 + r).cumprod() / (1 + r).cumprod().cummax() - 1).min() * 100
I0 = inc(); full = dict(inc_w)
def ln(n, r, b): e = (r - b).dropna(); y = e.groupby(e.index.str[:4]).sum(); print(f"{n:52s} {c(r):5.1f} worst {dd(r):6.1f} | 15-20 {c(r[r.index<'2021']):5.1f} 21-26 {c(r[r.index>='2021']):5.1f} | extra {e.mean()*1200:+5.1f} (t {e.mean()/(e.std() or 1)*len(e)**.5:+.1f}, yrs {int((y>0).sum())}/{len(y)})")
G0 = M.port(S0); ln("growth now", G0, G0)
for x in (2, 3, 4): ln(f"growth, only stocks with {x}+ of 6", M.port(S0.where(kk >= x)), G0)
rank_k = kk + S0.groupby(M.P["m"]).rank(pct=True); Gk = M.port(rank_k.where(S0.notna())); ln("growth ranked by agreement, then model", Gk, G0)
for x in (2, 3):
    inc_w = {m: (lambda q: {s: min(.2, v * sum(w.values()) / sum(q.values())) for s, v in q.items()} if q else {})({s: v for s, v in w.items() if K.get((s, m), 0) >= x}) for m, w in full.items()}
    Ix = inc(); ln(f"income, only stocks with {x}+ of 6", Ix, I0)
inc_w = full; B0 = (G0 + I0) / 2; ln("two engines now", B0, B0); G3 = M.port(S0.where(kk >= 3)); ln("two engines, growth 3+ of 6", (G3 + I0) / 2, B0); ln("two engines, growth ranked by agreement", (Gk + I0) / 2, B0)
for t in ((5, 10), (15, 30)): ln(f"  hold {t}: ranked by agreement vs now", M.port(rank_k.where(S0.notna()), *t), M.port(S0, *t))
