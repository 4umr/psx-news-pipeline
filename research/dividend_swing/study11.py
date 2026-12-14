"""Every model we have on ONE yardstick: the KSE-100 point-in-time proxy, 2011-2026 (study11, 15 Dec 2026).

Umer: "run every model on the same KSE-100 test, every time frame, then combine". Until now each model was tested on
its own universe (150 most traded, mid/small caps, payers) against its own benchmark, so the numbers did not compare.

Universe: each month-end the KSE-100 proxy members for the coming month (kse.py). Outcome: total return minus the
equal-weight proxy over the next 5 / 10 / 21 / 63 / 126 / 252 sessions (study7.month_panel). All inputs point in time.

1. MONTHLY SORTS: for each signal, the top fifth of members (or the flag) minus the other members, month by month,
   overlap-adjusted t, both halves (2011-18 / 2019-26), years positive. Signals:
     dividend model v2, dividend yield, earnings growth (last result vs a year earlier, results within 120 days),
     results surprise (sue), results-day reaction (ear), strong-result flag, 12-1 momentum, 52-week-high nearness,
     low volatility, 1-month reversal, own same-month history, cheap P/E, cheap P/B, F-score, 5-year compounder
     score (5-year ROE + earnings yield + dividend yield), sector momentum (3 months), and two models:
     PREDICTION = walk-forward ridge on the live 8 inputs (sue, ear, strong, momentum, reversal, volatility, 52-week high,
       same-month), trained only on earlier years (tests 2015-2026);
     ALL-IN-ONE = walk-forward ridge on everything above (same discipline).
2. RESULTS EVENTS of KSE-100 members (entry at the open after the reaction day, 0.25% a side): strong result + up 3%,
   up 5%, Conviction-like (strong + up 5% + run-up <= 15% + above its 200-day), weak result (warning).
3. PORTFOLIOS inside the proxy (monthly, top 10 kept while in the top 20, 20% cap, idle cash at T-bills, costs):
   each model alone, the all-in-one, and with the market-trend rule; bootstrap of the excess; calendar years.
Run after kse.py: python research/dividend_swing/study11.py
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
import study7  # noqa: E402
import study9  # noqa: E402

H = study7.H
SIDE = study7.SIDE
PRED = ["sue", "ear", "good", "mom", "rev", "vol", "hi", "seas"]
SIGN = {"sue": 1, "ear": 1, "good": 1, "mom": 1, "rev": -1, "vol": -1, "hi": 1, "seas": 1, "y": 1, "ep": 1, "bp": 1,
        "fscore": 1, "comp": 1, "sec3": 1, "eg": 1, "roe5": 1}
ALL = PRED + ["y", "ep", "bp", "fscore", "roe5", "sec3", "eg"]


# ------------------------------------------------------------------ features
def features(h: pd.DataFrame, p: pd.DataFrame) -> pd.DataFrame:
    d = h[["date", "sym", "tri", "adj_c", "tr"]]
    TRI = d.pivot(index="date", columns="sym", values="tri").sort_index()
    AC = d.pivot(index="date", columns="sym", values="adj_c").sort_index()
    TR = d.pivot(index="date", columns="sym", values="tr").sort_index()
    VOL = TR.rolling(60, min_periods=40).std()
    HI = AC.rolling(250, min_periods=150).max()
    M200 = AC.rolling(200, min_periods=150).mean()
    dates = TRI.index
    di = {x: i for i, x in enumerate(dates)}
    # monthly total returns for the same-month history (excess vs the cross-section)
    me_dates = TRI.groupby(pd.Index(dates).str[:7]).tail(1).index
    MR = (TRI.loc[me_dates] / TRI.loc[me_dates].shift(1) - 1).clip(-0.6, 2)
    MR.index = pd.Index(me_dates).str[:7]
    EXM = MR.sub(MR.mean(axis=1), axis=0)
    out = {k: [] for k in ("mom", "rev", "vol", "hi", "above200", "seas")}
    for s, dt in zip(p["sym"].values, p["date"].values):
        i = di[dt]
        def g(T, j):  # noqa: E306
            return T.iat[j, T.columns.get_loc(s)] if 0 <= j < len(dates) else np.nan
        a, a21, a252 = g(TRI, i), g(TRI, i - 21), g(TRI, i - 252)
        out["mom"].append(a21 / a252 - 1 if a252 and a252 > 0 else np.nan)
        out["rev"].append(a / a21 - 1 if a21 and a21 > 0 else np.nan)
        out["vol"].append(g(VOL, i))
        c, hi_, m2 = g(AC, i), g(HI, i), g(M200, i)
        out["hi"].append(c / hi_ if hi_ and hi_ > 0 else np.nan)
        out["above200"].append(float(c > m2) if pd.notna(m2) else np.nan)
        nxt = (pd.Period(dt[:7]) + 1)
        past = [f"{yy}-{nxt.month:02d}" for yy in range(nxt.year - 10, nxt.year)]
        past = [x for x in past if x in EXM.index and x < dt[:7]]
        col = EXM[s].reindex(past).dropna() if s in EXM.columns else pd.Series(dtype=float)
        out["seas"].append(col.mean() if len(col) >= 5 else np.nan)
    for k, v in out.items():
        p[k] = v
    # results (latest within 120 days, announced before the month-end day)
    ev = pd.read_csv(ROOT / "research/edge/pead_events.csv.gz", parse_dates=["date"]).sort_values("date")
    ev = ev[["sym", "date", "sue", "ear", "cls", "yoy_q"]].rename(columns={"date": "rdate"})
    q = p[["sym", "date"]].copy()
    q["dt"] = pd.to_datetime(q["date"]) - pd.Timedelta(days=1)
    q = q.reset_index().sort_values("dt")
    ev["dt"] = ev["rdate"]
    mm = pd.merge_asof(q, ev.drop(columns=["rdate"]).assign(rd=ev["rdate"]).sort_values("dt"), on="dt", by="sym",
                       direction="backward").set_index("index").sort_index()
    fresh = (mm["dt"] - mm["rd"]).dt.days <= 120
    p["sue"] = mm["sue"].where(fresh)
    p["ear"] = mm["ear"].where(fresh)
    p["good"] = mm["cls"].isin(["big_up", "turnaround"]).astype(float).where(fresh)
    p["eg"] = mm["yoy_q"].clip(-3, 3).where(fresh)
    # yearly fundamentals, from 1 May after the year (research/patterns)
    fu = pd.read_csv(ROOT / "research/patterns/fundamentals_rows.csv.gz")
    fy = np.where(p["date"].str[5:7].astype(int) >= 5, p["date"].str[:4].astype(int), p["date"].str[:4].astype(int) - 1)
    f = fu.set_index(["sym", "y"])
    idx = pd.MultiIndex.from_arrays([p["sym"].values, fy])
    for col in ("pe", "pb", "dy", "fscore", "roe5", "roe_sd", "loss_any"):
        p[col] = f[col].reindex(idx).values if col in f.columns else np.nan
    p["ep"] = np.where(p["pe"] > 0, 1 / p["pe"], np.where(p["pe"].notna(), 0.0, np.nan))
    p["bp"] = np.where(p["pb"] > 0, 1 / p["pb"], np.nan)
    # sector momentum: the stock's sector excess over the 3 months to this month-end
    ex, _, _ = study9.build(h)
    lg = np.log1p(ex.fillna(0))
    s3 = np.expm1(lg.rolling(3, min_periods=3).sum()).where(ex.notna())
    grp = p["sector"].map(study9.GROUP)
    p["sec3"] = [s3.at[m, g_] if (m in s3.index and g_ in s3.columns) else np.nan for m, g_ in zip(p["date"].str[:7], grp)]
    p["grp"] = grp
    return p


def ranks(p: pd.DataFrame, cols: list[str]) -> pd.DataFrame:
    r = pd.DataFrame(index=p.index)
    for c in cols:
        x = p[c] * SIGN.get(c, 1)
        r[c] = x.groupby(p["m"]).rank(pct=True).fillna(0.5)
    return r


def walk_forward(p: pd.DataFrame, cols: list[str], target: str = "f21", first: int = 2015, lam: float = 5.0) -> pd.Series:
    """Ridge on centred ranks; each test year uses only months whose outcome was known before it starts."""
    R = ranks(p, cols) - 0.5
    y = p[target].clip(-0.5, 0.5)
    yr = p["date"].str[:4].astype(int)
    score = pd.Series(np.nan, index=p.index)
    for t in range(first, int(yr.max()) + 1):
        cut = f"{t - 1}-11-30"          # 21-session outcomes of months up to Nov are known by the start of the year
        tr_m = (p["date"] <= cut) & y.notna()
        X, Y = R[tr_m].values, (y[tr_m] - y[tr_m].groupby(p.loc[tr_m, "m"]).transform("mean")).values
        w = np.linalg.solve(X.T @ X + lam * len(X) / 100 * np.eye(X.shape[1]), X.T @ Y)
        te = yr == t
        score[te] = R[te].values @ w
        if t in (first, 2020, int(yr.max())):
            print(f"   weights for {t}: " + ", ".join(f"{c} {v*100:+.2f}" for c, v in zip(cols, w)))
    return score


# ------------------------------------------------------------------ reports
def sort_line(p: pd.DataFrame, mask: pd.Series, lab: str) -> dict:
    res = {"lab": lab}
    line = f"   {lab:30s}"
    for n in H:
        dd = []
        for _, g in p.groupby("m"):
            a, b = g[mask.loc[g.index]][f"f{n}"].dropna(), g[~mask.loc[g.index]][f"f{n}"].dropna()
            if len(a) >= 3 and len(b) >= 3:
                dd.append((g["date"].iat[0][:4], a.mean() - b.mean()))
        if not dd:
            line += "        -"
            continue
        v = np.array([x for _, x in dd])
        ov = max(1, n / 21)
        t = v.mean() / (v.std(ddof=1) / np.sqrt(len(v) / ov))
        res[n] = (v.mean(), t)
        line += f" {v.mean()*100:+6.2f}({t:+4.1f})"
        if n == 21 or n == 252:
            yy = pd.Series([x for _, x in dd], index=[y for y, _ in dd]).groupby(level=0).mean()
            h1 = yy[yy.index <= "2018"].mean()
            h2 = yy[yy.index >= "2019"].mean()
            res[f"h{n}"] = (h1, h2, (yy > 0).sum(), len(yy))
    h21, h252 = res.get("h21"), res.get("h252")
    if h21:
        line += f" | 21d halves {h21[0]*100:+.2f}/{h21[1]*100:+.2f} yrs {h21[2]}/{h21[3]}"
    if h252:
        line += f" | 252d halves {h252[0]*100:+.1f}/{h252[1]*100:+.1f} yrs {h252[2]}/{h252[3]}"
    print(line)
    return res


def top_fifth(p: pd.DataFrame, col: str) -> pd.Series:
    x = p[col] * SIGN.get(col, 1)
    r = x.groupby(p["m"]).rank(pct=True)
    return (r >= 0.8) & x.notna()


def events(h: pd.DataFrame) -> pd.DataFrame:
    """Results events of proxy members: entry at the open after the reaction day."""
    a = pd.read_csv(ROOT / "research/system/asym_events.csv.gz")
    a = a[a["date"] >= "2011-06-30"].copy()
    sym, dates = h["sym"].values, h["date"].values
    nx = np.r_[np.where(sym[1:] != sym[:-1])[0] + 1, len(sym)]
    st_ = np.r_[0, nx[:-1]]
    bounds = {sym[b]: (b, e) for b, e in zip(st_, nx)}
    mem = set(zip(h.loc[h["member"], "sym"], h.loc[h["member"], "m"]))
    o, c, tr, u, gap = h["o"].values, h["c"].values, h["tr"].fillna(0).values, h["uni_ew"].values, h["gap"].values
    uo = kse.open_bench(h)          # the yardstick also enters at the open
    rows = []
    for _, e in a.iterrows():
        s = e["sym"]
        if s not in bounds:
            continue
        b0, b1 = bounds[s]
        d0 = e["date"]
        k = b0 + np.searchsorted(dates[b0:b1], d0)
        if k >= b1:
            continue
        if bool(e["after_hours"]) and dates[k] == d0:
            k += 1
        ent = k + 1
        if ent + 5 >= b1 or (s, dates[k][:7]) not in mem or not (o[ent] > 0) or gap[ent] < 0.997:
            continue
        stop = min(ent + 252, b1 - 1)
        r_s = np.r_[c[ent] / o[ent] - 1, tr[ent + 1:stop + 1]]
        r_u = np.r_[uo[ent], u[ent + 1:stop + 1]]
        vs, vu = np.cumprod(1 + r_s), np.cumprod(1 + r_u)
        rec = {"sym": s, "date": dates[k], "good": bool(e["good"]) if pd.notna(e.get("good")) else e["cls"] in ("big_up", "turnaround"),
               "cls": e["cls"], "ear": e["ear"], "runup": e["runup"], "own": e["own"], "mkt": e["mkt"]}
        for n in H:
            if n <= len(r_s):
                rec[f"h{n}"] = vs[n - 1] * (1 - SIDE) ** 2 / vu[n - 1] - 1
        rows.append(rec)
    t = pd.DataFrame(rows)
    t["yr"] = t["date"].str[:4]
    return t


def ev_line(t: pd.DataFrame, lab: str) -> None:
    line = f"   {lab:44s} n {len(t):4d}"
    for n in H:
        s = t[f"h{n}"].dropna()
        if len(s) < 8:
            line += "        -"
            continue
        tt = s.mean() / (s.std(ddof=1) / np.sqrt(len(s)))
        line += f" {s.mean()*100:+6.2f}({tt:+4.1f})"
    s = t["h63"].dropna()
    yy = s.groupby(t.loc[s.index, "yr"]).mean()
    h1, h2 = s[t.loc[s.index, "yr"] <= "2018"].mean(), s[t.loc[s.index, "yr"] >= "2019"].mean()
    print(line + f" | 63d median {s.median()*100:+.1f} beat {(s > 0).mean()*100:.0f}% halves {h1*100:+.1f}/{h2*100:+.1f} yrs {(yy > 0).sum()}/{len(yy)}")


def main() -> None:
    d = kse.load()
    h = d["h"]
    p = study7.month_panel(h).reset_index(drop=True)
    p["m"] = p["date"].str[:7]
    p = features(h, p)
    print(f"member-months {len(p)}, stocks {p['sym'].nunique()}, months {p['m'].nunique()}; inputs present: "
          + ", ".join(f"{c} {p[c].notna().mean()*100:.0f}%" for c in ["sue", "eg", "mom", "seas", "pe", "fscore", "roe5", "sec3"]))
    rk = ranks(p, ["roe5", "ep", "y"])
    p["comp"] = (rk["roe5"] + rk["ep"] + rk["y"]).where(p["roe5"].notna())
    print("\n   walk-forward PREDICTION model (live 8 inputs):")
    p["pred"] = walk_forward(p, PRED)
    print("   walk-forward ALL-IN-ONE model (8 inputs + yield, P/E, P/B, F-score, 5-year ROE, sector momentum, earnings growth):")
    p["allin"] = walk_forward(p, ALL)
    SIGN.update({"pred": 1, "allin": 1})

    print("\n=== 1. Monthly sorts: top fifth (or flag) minus the other KSE-100 members, excess total return in points (t) ===")
    print(f"   {'signal':30s}" + "".join(f" {('%dd' % n):>12s}" for n in H))
    sigs = [("dividend model v2 (flag)", p["v2"].astype(bool)),
            ("dividend yield", top_fifth(p, "y")),
            ("earnings growth (last result)", top_fifth(p, "eg")),
            ("results surprise (sue)", top_fifth(p, "sue")),
            ("results-day reaction", top_fifth(p, "ear")),
            ("strong result in 120 days", p["good"] == 1),
            ("momentum 12-1", top_fifth(p, "mom")),
            ("near 52-week high", top_fifth(p, "hi")),
            ("low volatility", top_fifth(p, "vol")),
            ("1-month losers (reversal)", top_fifth(p, "rev")),
            ("own same-month history", top_fifth(p, "seas")),
            ("cheap P/E", top_fifth(p, "ep")),
            ("cheap P/B", top_fifth(p, "bp")),
            ("F-score", top_fifth(p, "fscore")),
            ("5-year compounder score", top_fifth(p, "comp")),
            ("sector momentum 3m", top_fifth(p, "sec3")),
            ("above own 200-day", p["above200"] == 1),
            ("PREDICTION model (2015+)", top_fifth(p, "pred") & p["pred"].notna()),
            ("ALL-IN-ONE model (2015+)", top_fifth(p, "allin") & p["allin"].notna())]
    res = {}
    for lab, m in sigs:
        q = p if "2015+" not in lab else p[p["pred"].notna()]
        res[lab] = sort_line(q, m.loc[q.index], lab)
    print("   bottom fifth (what to avoid), same layout:")
    for lab, col in (("PREDICTION bottom fifth", "pred"), ("ALL-IN-ONE bottom fifth", "allin"), ("momentum bottom fifth", "mom"),
                     ("earnings growth bottom fifth", "eg"), ("5-year compounder bottom", "comp")):
        q = p[p[col].notna()]
        x = q[col] * SIGN.get(col, 1)
        m = (x.groupby(q["m"]).rank(pct=True) <= 0.2)
        sort_line(q, m, lab)
    print("\n   best signal at each time frame (by t, same-sign halves only):")
    for n in H:
        best = []
        for lab, r in res.items():
            if n in r:
                best.append((r[n][1], r[n][0], lab))
        best.sort(reverse=True)
        print(f"     {n:3d} sessions: " + "; ".join(f"{lab} {m*100:+.2f} (t {t:.1f})" for t, m, lab in best[:4]))

    print("\n=== 2. Results events of KSE-100 members: entry at the next open after the reaction day, excess % (t) ===")
    t = events(h)
    print(f"   {'event':44s} {'':6s}" + "".join(f" {('%dd' % n):>12s}" for n in H))
    st = t["good"].astype(bool)
    ev_line(t, "every result")
    ev_line(t[st], "strong result (any reaction)")
    ev_line(t[st & (t["ear"] >= 0.03)], "strong + up 3% (results momentum)")
    ev_line(t[t["ear"] >= 0.05], "up 5% on the day (results reaction)")
    cv = st & (t["ear"] >= 0.05) & (t["runup"] <= 0.15) & (t["own"] == 1)
    ev_line(t[cv], "Conviction-like (strong+5%+runup<=15%+200d)")
    ev_line(t[cv & (t["mkt"] == 1)], "  + market above its 200-day")
    ev_line(t[t["cls"].isin(["big_down", "to_loss"])], "weak result (warning)")
    ev_line(t[t["cls"].isin(["big_down", "to_loss"]) & (t["ear"] <= -0.03)], "weak + down 3% on the day")

    print("\n=== 3. Portfolios inside the KSE-100 proxy (monthly; top 10 kept while in the top 20; 20% cap; costs) ===")
    mr = h.assign(g=1 + h["tr"].fillna(0)).groupby(["sym", "m"])["g"].prod().sub(1).unstack()
    mr = mr.loc[:, [c for c in mr.columns if "2011-12" <= c <= "2026-11"]]
    u = h.drop_duplicates("date")[["m", "uni_ew", "uni_cw"]]
    cut = lambda s: s[(s.index >= study5.START) & (s.index <= study5.END)]  # noqa: E731
    bew = cut(u.groupby("m")["uni_ew"].apply(lambda s: np.prod(1 + s) - 1))
    bcw = cut(u.groupby("m")["uni_cw"].apply(lambda s: np.prod(1 + s) - 1))
    full = u.groupby("m")["uni_cw"].apply(lambda s: np.prod(1 + s) - 1)          # from 2010: no warm-up gap in 2012
    idx = (1 + full).cumprod()
    ma10 = idx.rolling(10, min_periods=10).mean()
    trend = {m: bool(idx[m] >= ma10[m]) if pd.notna(ma10.get(m)) else True for m in idx.index}
    trend = {m: trend.get(m, True) for m in mr.columns}
    print(f"   trend rule (proxy month-end vs its 10-month average): out of the market {sum(not v for v in trend.values())} "
          f"of {len(trend)} months")
    p["all_"] = True
    p["sec3t"] = p["sec3"] + 1e-4 * p["mom"].groupby(p["m"]).rank(pct=True).fillna(0.5)   # ties inside a sector: own momentum
    p["sell"] = (p["y"] <= 0.08) | ~p["cons"].astype(bool)
    print(study5.header().replace("yrs>big", "yrs>cw "))
    print(study5.stats(bew, "proxy equal weight (total return)", bcw))
    print(study5.stats(bcw, "proxy market-value weight", bcw))
    out = {}
    q15 = p[p["pred"].notna()]
    for lab, kw, q in (("dividend model v2", dict(buy="v2", sell="sell"), p),
                       ("earnings growth", dict(buy="all_", sell="all_", score="eg"), p),
                       ("momentum 12-1", dict(buy="all_", sell="all_", score="mom"), p),
                       ("5-year compounder", dict(buy="all_", sell="all_", score="comp"), p),
                       ("sector momentum 3m", dict(buy="all_", sell="all_", score="sec3t"), p),
                       ("PREDICTION model", dict(buy="all_", sell="all_", score="pred"), q15),
                       ("ALL-IN-ONE model", dict(buy="all_", sell="all_", score="allin"), q15),
                       ("ALL-IN-ONE + trend rule", dict(buy="all_", sell="all_", score="allin", trend=trend), q15),
                       ("dividend v2 + trend rule", dict(buy="v2", sell="sell", trend=trend), p)):
        qq = q.copy()
        if "score" in kw:
            qq = qq[qq[kw["score"]].notna()]
        qq["v2"] = qq["v2"].astype(bool)
        r = study5.run(qq, mr, **kw)
        if q is q15:
            r = r[r.index >= "2015-02"]
        out[lab] = r
        print(study5.stats(r, lab, bcw.reindex(r.index)))
    print("   same months as the models (2015-02 on):")
    b15 = bcw[bcw.index >= "2015-02"]
    print(study5.stats(b15, "proxy market-value weight 2015+", b15))
    print(study5.stats(out["dividend model v2"][out["dividend model v2"].index >= "2015-02"], "dividend model v2 2015+", b15))
    print("   bootstrap of the excess over the market-value proxy (12-month blocks):")
    for lab, r in out.items():
        e = r - bcw.reindex(r.index)
        m_, lo, hi, pp = study5.bootstrap(e)
        print(f"   {lab:28s} {m_*100:+5.1f}%/yr  90% {lo*100:+5.1f}..{hi*100:+5.1f}  P(>0) {pp*100:3.0f}%")
    print("   calendar years:")
    print("     year   " + " | ".join(f"{k[:14]:>14s}" for k in out) + " |   market-value")
    for y in range(2012, 2027):
        f_ = lambda s: (1 + s[s.index.str.startswith(str(y))]).prod() - 1 if s[s.index.str.startswith(str(y))].size else np.nan  # noqa: E731
        print(f"     {y}   " + " | ".join(f"{f_(r)*100:13.1f}%" for r in out.values()) + f" | {f_(bcw)*100:12.1f}%")
    p.drop(columns=["all_"]).to_csv(HERE / "kse_panel11.csv.gz", index=False)
    t.to_csv(HERE / "kse_events11.csv.gz", index=False)


if __name__ == "__main__":
    main()
