"""Do a 10%-per-stock cap and a 2-per-sector cap cost return? (Umer, 18 Dec 2026). Two engines 50/50 + 80/20 version,
income = teacher's rules + trap rule, yield-weighted; growth = model top 10 keep 20 (sector cap: walk down the ranking)."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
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
p["sir_sell"] = ((p["adj_c"] >= 0.98 * p["hi250"]) & ~p["raised"]) | (p["y"] <= 0.08) | ~p["cons"]
mr = h.assign(g=1 + h["tr"].fillna(0)).groupby(["sym", "m"])["g"].prod().sub(1).unstack()
mr = mr.loc[:, [c for c in mr.columns if "2011-12" <= c <= "2026-12"]]
months = sorted(mr.columns)
by_m = {m: g.set_index("sym") for m, g in p.groupby("m")}

li = []
study14.run_w(p, mr, "v2", "sir_sell", "y", log=li)
inc_w = dict(li)


def growth(sec_cap=None):
    held, out = set(), {}
    for m in months[:-1]:
        g = by_m.get(m)
        if g is not None:
            cand = g[g["pred"].notna()].sort_values("pred", ascending=False)
            keep = set(cand.index[:20])
            held = {s for s in held if s in keep}
            if sec_cap:   # live rule (top 10 in, keep while top 20) with at most sec_cap a sector, best ranked first
                rank = {s: i for i, s in enumerate(cand.index)}
                want = sorted(held | set(cand.index[:10]), key=lambda s: rank.get(s, 999))
                held, cnt = set(), {}
                for s in want:
                    sc = cand.at[s, "sector"]
                    if cnt.get(sc, 0) < sec_cap:
                        held.add(s); cnt[sc] = cnt.get(sc, 0) + 1
                new_in = sum(1 for s in cand.index[:10] if s in held)
                for s in cand.index[10:]:      # replace top-10 names blocked by the cap with the next allowed ones
                    if new_in >= 10 or len(held) >= 20:
                        break
                    sc = cand.at[s, "sector"]
                    if s not in held and cnt.get(sc, 0) < sec_cap:
                        held.add(s); cnt[sc] = cnt.get(sc, 0) + 1; new_in += 1
                if len(held) > 20:
                    held = set(sorted(held, key=lambda s: rank.get(s, 999))[:20])
            else:
                held |= set(cand.index[:10])
                if len(held) > 20:
                    held = set(sorted(held, key=lambda s: -cand.at[s, "pred"])[:20])
        out[m] = {s: 1 / len(held) for s in held} if held else {}
    return out


def combine(gro_w, eq=1.0, stock_cap=None, start="2015-01"):
    out, w_prev = {}, {}
    for i, m in enumerate(months[:-1]):
        if m < start:
            continue
        nxt = months[i + 1]
        w = {}
        for s, v in inc_w.get(m, {}).items():
            w[s] = w.get(s, 0) + 0.5 * eq * v
        for s, v in gro_w.get(m, {}).items():
            w[s] = w.get(s, 0) + 0.5 * eq * v
        if stock_cap:
            w = {s: min(v, stock_cap) for s, v in w.items()}
        cash = 1 - sum(w.values())
        ret = sum(v * np.nan_to_num(mr.at[s, nxt]) if s in mr.index else 0 for s, v in w.items()) + cash * study5.rf_month(nxt)
        turn = sum(abs(w.get(s, 0) - w_prev.get(s, 0)) for s in set(w) | set(w_prev))
        out[nxt] = ret - turn * study5.SIDE
        w_prev = w
    return pd.Series(out)


def show(lab, r, base=None):
    v = (1 + r).cumprod(); dd = (v / v.cummax() - 1).min()
    cagr = v.iloc[-1] ** (12 / len(r)) - 1
    w5 = np.array([(1 + r.iloc[i:i + 60]).prod() for i in range(len(r) - 59)])
    halves = [((1 + r[(r.index >= a) & (r.index <= b)]).prod() ** (12 / len(r[(r.index >= a) & (r.index <= b)])) - 1) * 100
              for a, b in (("2015-02", "2020-12"), ("2021-01", "2026-12"))]
    extra = ""
    if base is not None:
        e = r - base.reindex(r.index)
        m_, lo, hi_, pp = study5.bootstrap(e)
        extra = f" | vs base {m_*100:+.1f}%/yr (90% {lo*100:+.1f}..{hi_*100:+.1f}, P>0 {pp*100:.0f}%)"
    print(f"{lab:46s} {cagr*100:5.1f}%/yr worst {dd*100:6.1f}% | halves {halves[0]:5.1f} / {halves[1]:5.1f} | "
          f"5y median {np.median(w5):.2f}x worst {w5.min():.2f}x{extra}")


g0, g2 = growth(), growth(2)
for eq, tag in ((1.0, "50/50"), (0.8, "80% + T-bills 20%")):
    base = combine(g0, eq)
    print(f"--- two engines {tag} (2015-02 .. 2026-11)")
    show("base (as live now)", base)
    show("+ 10% per stock (combined)", combine(g0, eq, 0.10 * (1 if eq == 1 else 1)), base)
    show("+ 2 per sector (growth)", combine(g2, eq), base)
    show("+ both", combine(g2, eq, 0.10), base)
