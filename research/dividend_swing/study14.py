"""Can the Income engine (the teacher's dividend method as it runs live) be improved? (study14, 15 Dec 2026)

Baseline = the live Income engine (study13): dividend model v2 (paid both years, yield >= 10%, power / chemical only
after a raise) AND above its 200-day average; decided at the month-end close, held while the yield stays above 8% and
the payer stays consistent; max 20% a stock, rest in T-bills; 0.25% a side.
Variants (one change at a time, then the best combination):
  S3 / S6  buy only if the stock's sector beat the KSE-100 proxy over the last 3 / 6 months (score known at the
           decision close: no look-ahead)
  S3x/S6x  also sell when that sector score turns negative
  YW       weight by yield (y / sum y, max 20%) instead of equal
  combos   S3 + YW, S3x + YW, S6x + YW
Judged against the baseline: CAGR, worst fall, both halves (2012-18 / 2019-26), bootstrap of the monthly difference.
Part 2 (trade level): the teacher's ex-date dip used as an ENTRY: when a buy call's stock has an ex-date within the
next 40 sessions, wait and buy on the ex-date with a limit k x dividend below the previous close (fallback: the
ex-date close) instead of the open after the call. Compared on total return (dividends counted) to the same end date
(126 / 252 sessions after the call).
Two engines rerun with the winning Income variant + the unchanged Growth engine (prediction model).
Run: python research/dividend_swing/study14.py   (needs data/history_2010.csv.gz etc.; builds data/kse_cache.pkl)
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))
import kse  # noqa: E402
import study5  # noqa: E402
import study9  # noqa: E402


def run_w(p: pd.DataFrame, mr: pd.DataFrame, buy: str, sell: str, weight: str = "eq", cap: float = 0.20,
          log: list | None = None) -> pd.Series:
    """study5.run (hold rule) with a choice of weights: 'eq' = min(cap, 1/n); 'y' = by yield, capped, rest cash."""
    months = sorted(mr.columns)
    by_m = {m: g.set_index("sym") for m, g in p.groupby("m")}
    held: set[str] = set()
    w_prev: dict[str, float] = {}
    out = {}
    for i, m in enumerate(months[:-1]):
        nxt = months[i + 1]
        g = by_m.get(m)
        if g is not None:
            for s in list(held):
                if s not in g.index or bool(g.at[s, sell]):
                    held.discard(s)
            for s in g.index[g[buy].values]:
                held.add(s)
        names = sorted(held)
        if not names:
            w = {}
        elif weight == "y" and g is not None:
            ys = {s: max(float(g.at[s, "y"]) if s in g.index and pd.notna(g.at[s, "y"]) else 0.10, 0.08) for s in names}
            base = min(1.0, len(names) * cap) if len(names) < 5 else 1.0   # invest what equal weight would invest
            tot = sum(ys.values())
            w = {s: min(cap, base * v / tot) for s, v in ys.items()}
        else:
            w = {s: min(cap, 1 / len(names)) for s in names}
        cash = 1 - sum(w.values())
        ret = sum(v * np.nan_to_num(mr.at[s, nxt]) if s in mr.index else 0 for s, v in w.items()) + cash * study5.rf_month(nxt)
        turn = sum(abs(w.get(s, 0) - w_prev.get(s, 0)) for s in set(w) | set(w_prev))
        out[nxt] = ret - turn * study5.SIDE
        if log is not None:
            log.append((m, dict(w)))
        w_prev = w
    r = pd.Series(out)
    return r[(r.index >= study5.START) & (r.index <= study5.END)]


def diff_line(lab: str, r: pd.Series, base: pd.Series) -> str:
    e = (r - base.reindex(r.index)).dropna()
    m_, lo, hi, pp = study5.bootstrap(e)
    h1 = e[e.index <= "2018-12"].mean() * 12
    h2 = e[e.index >= "2019-01"].mean() * 12
    yrs = pd.Series(e.values, index=[x[:4] for x in e.index]).groupby(level=0).sum()
    return (f"   {lab:34s} vs baseline {m_*100:+5.1f}%/yr  90% {lo*100:+5.1f}..{hi*100:+5.1f}  P(>0) {pp*100:3.0f}%  "
            f"2012-18 {h1*100:+5.1f}  2019-26 {h2*100:+5.1f}  years better {(yrs > 0).sum()}/{len(yrs)}")


def exdate_entry(h: pd.DataFrame, log: list) -> None:
    """Part 2: buy at the open after the call vs wait for the ex-date and buy the dip with a limit order."""
    h = h.reset_index(drop=True)
    idx = {s: g.index.values for s, g in h.groupby("sym", sort=False)}
    date_pos = {}
    for s, ii in idx.items():
        date_pos[s] = pd.Series(np.arange(len(ii)), index=h.loc[ii, "m"].values)
    # new buys = names in a month's weights that were not held the month before
    prev: set = set()
    calls = []
    for m, w in log:
        for s in set(w) - prev:
            calls.append((s, m))
        prev = set(w)
    o, c, l_, dv, F, pc_ = (h[x].values for x in ("o", "c", "l", "div", "F", "c"))
    rows = []
    for s, m in calls:
        ii = idx.get(s)
        if ii is None:
            continue
        ms = h.loc[ii, "m"].values
        after = np.where(ms > m)[0]
        if not len(after):
            continue
        j0 = ii[after[0]]                      # first session after the decision month = buy at its open
        k_end = {126: after[0] + 126, 252: after[0] + 252}
        nxt_div = [k for k in after[:40] if dv[ii[k]] > 0]
        if not nxt_div:
            continue
        kx = nxt_div[0]
        jx = ii[kx]
        if kx == after[0]:
            continue                            # ex-date is the very first day: nothing to wait for
        dps = dv[jx]                            # in today's share basis
        prev_c = c[jx - 1] * F[jx - 1]
        for hz, ke in k_end.items():
            if ke >= len(ii):
                continue
            je = ii[ke]
            end_val = c[je] * F[je]
            div_x = dv[ii[after[0]:ke + 1]].sum()          # dividends from the first day through the end
            div_y = dv[ii[kx + 1:ke + 1]].sum()            # dividends after the ex-date
            r_open = (end_val + div_x) / (o[j0] * F[j0]) - 1
            for kk in (0.8, 1.0, 1.2, 1.45):
                lim = prev_c - kk * dps
                low = l_[jx] * F[jx]
                fill = lim if low <= lim else c[jx] * F[jx]
                r_w = (end_val + div_y) / fill - 1
                rows.append({"sym": s, "m": m, "hz": hz, "k": kk, "filled": low <= lim, "open": r_open, "wait": r_w,
                             "d": r_w - r_open, "y": m[:4]})
    t = pd.DataFrame(rows)
    if t.empty:
        print("   no calls with an ex-date in the next 40 sessions")
        return
    print(f"   buy calls with an ex-date within 40 sessions after the call: {t[(t.hz == 126) & (t.k == 1.0)].shape[0]}")
    for hz in (126, 252):
        for kk in (0.8, 1.0, 1.2, 1.45):
            x = t[(t.hz == hz) & (t.k == kk)]
            if len(x) < 10:
                continue
            tt = x["d"].mean() / (x["d"].std(ddof=1) / np.sqrt(len(x)))
            h1 = x[x["y"] <= "2018"]["d"].mean() * 100
            h2 = x[x["y"] >= "2019"]["d"].mean() * 100
            print(f"   {hz} sessions, limit {kk:.2f}x the dividend below: filled {x['filled'].mean()*100:3.0f}%  wait minus open "
                  f"avg {x['d'].mean()*100:+5.2f}% median {x['d'].median()*100:+5.2f}%  better {(x['d'] > 0).mean()*100:3.0f}%  "
                  f"t {tt:+.2f}  halves {h1:+.2f} / {h2:+.2f}  (n {len(x)})")


def main() -> None:
    d = kse.load()
    h = d["h"]
    ex, mkt, mo = study9.build(h)
    lg = np.log1p(ex.fillna(0))
    sc = {k: np.expm1(lg.rolling(k, min_periods=k).sum()).where(ex.notna()) for k in (3, 6)}
    p = pd.read_csv(HERE / "kse_panel11.csv.gz")
    for c in ("v2", "cons"):
        p[c] = p[c].astype(bool)
    p["grp"] = p["sector"].map(study9.GROUP)
    for k in (3, 6):
        p[f"s{k}"] = [sc[k].at[m, g] if (m in sc[k].index and g in sc[k].columns) else np.nan for m, g in zip(p["m"], p["grp"])]
    p["all_"] = True
    p["sell"] = (p["y"] <= 0.08) | ~p["cons"]
    p["inc_buy"] = p["v2"] & (p["above200"] == 1)
    for k in (3, 6):
        p[f"buy_s{k}"] = p["inc_buy"] & (p[f"s{k}"] > 0)
        p[f"sell_s{k}"] = p["sell"] | (p[f"s{k}"] <= 0)
    print(f"sector score known for {p['s3'].notna().mean()*100:.0f}% of rows; v2 above 200-day rows {int(p['inc_buy'].sum())}, "
          f"with sector 3m ahead {int(p['buy_s3'].sum())}, 6m ahead {int(p['buy_s6'].sum())}")

    mr = h.assign(g=1 + h["tr"].fillna(0)).groupby(["sym", "m"])["g"].prod().sub(1).unstack()
    mr = mr.loc[:, [c for c in mr.columns if "2011-12" <= c <= "2026-11"]]
    u = h.drop_duplicates("date")[["m", "uni_cw"]]
    full = u.groupby("m")["uni_cw"].apply(lambda s: np.prod(1 + s) - 1)
    bcw = full[(full.index >= "2012-02") & (full.index <= "2026-11")]

    variants = {
        "BASE live income engine": dict(buy="inc_buy", sell="sell"),
        "S3 sector 3m ahead to buy": dict(buy="buy_s3", sell="sell"),
        "S6 sector 6m ahead to buy": dict(buy="buy_s6", sell="sell"),
        "S3x + sell when sector 3m behind": dict(buy="buy_s3", sell="sell_s3"),
        "S6x + sell when sector 6m behind": dict(buy="buy_s6", sell="sell_s6"),
        "YW yield weighted": dict(buy="inc_buy", sell="sell", weight="y"),
        "S3 + YW": dict(buy="buy_s3", sell="sell", weight="y"),
        "S3x + YW": dict(buy="buy_s3", sell="sell_s3", weight="y"),
        "S6x + YW": dict(buy="buy_s6", sell="sell_s6", weight="y"),
    }
    res, logs = {}, {}
    print("\n=== 1. Income engine variants, KSE-100 proxy, 2012-02 to 2026-11 ===")
    print(study5.header().replace("yrs>big", "yrs>cw "))
    print(study5.stats(bcw, "KSE-100 proxy (market value, total return)", bcw))
    for lab, kw in variants.items():
        lg_ = []
        res[lab] = run_w(p, mr, log=lg_, **kw)
        logs[lab] = lg_
        inv = np.mean([sum(w.values()) for _, w in lg_])
        nn = np.mean([len(w) for _, w in lg_])
        print(study5.stats(res[lab], lab, bcw) + f"   in stocks {inv*100:3.0f}%, names {nn:4.1f}")
    print("\n   difference vs the live engine (monthly, 12-month block bootstrap):")
    for lab in list(variants)[1:]:
        print(diff_line(lab, res[lab], res["BASE live income engine"]))
    for lab in variants:
        e = res[lab] - bcw.reindex(res[lab].index)
        m_, lo, hi, pp = study5.bootstrap(e)
        print(f"   {lab:34s} vs KSE-100 {m_*100:+5.1f}%/yr  90% {lo*100:+5.1f}..{hi*100:+5.1f}  P(>0) {pp*100:3.0f}%")

    print("\n=== 2. The ex-date dip as an ENTRY for the live engine's buy calls ===")
    exdate_entry(h, logs["BASE live income engine"])

    print("\n=== 3. Two engines (half income variant, half growth = prediction top 10 keep 20), 2015-02 on ===")
    q = p[p["pred"].notna()]
    gro = study5.run(q, mr, buy="all_", sell="all_", score="pred")
    gro = gro[gro.index >= "2015-02"]
    win = bcw[bcw.index >= "2015-02"]
    print(study5.header().replace("yrs>big", "yrs>cw "))
    print(study5.stats(win, "KSE-100 proxy", win))
    both = {}
    for lab in variants:
        both[lab] = (0.5 * res[lab] + 0.5 * gro).dropna()
        print(study5.stats(both[lab], "2E " + lab, win))
    for lab in list(variants)[1:]:
        print(diff_line("2E " + lab, both[lab], both["BASE live income engine"]))


if __name__ == "__main__":
    main()
