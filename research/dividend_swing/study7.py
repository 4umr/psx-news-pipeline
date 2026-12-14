"""Dividend model v2 on the KSE-100 (point-in-time proxy, 2011-2026): every time frame, every way of trading it.

1. Month-end panel of ALL proxy members (payers and non-payers): forward excess total return vs the equal-weight
   KSE-100 proxy after 1 week, 2 weeks, 1, 3, 6 and 12 months, by dividend group.
2. Swing trades from the day a member first qualifies (v2: consistent payer, yield >= 10%, power plants / chemicals only
   when the dividend was raised; not qualified in the 20 sessions before): entry at the next open, then
   - hold 5 / 10 / 21 / 63 / 126 / 252 sessions
   - sell at the anchor (12.5x the dividend, yield 8%) or after 252
   - fixed profit targets +10 / +15 / +20% (total return) or after 126
   - a 15% closing stop (else anchor / 252)
   - wait for a 5% dip (21 sessions, else no trade), wait for a close above the 20-day average (42 sessions),
     two halves (half at the open, half after a 10% fall within 63 sessions, else at session 63)
   Each trade vs the equal-weight KSE-100 proxy over the same sessions (the yardstick also enters at the open on the
   entry day: kse.open_bench), 0.25% cost a side.
3. The monthly v2 portfolio restricted to the KSE-100 proxy vs the proxy (equal and market-value weight) and T-bills.
4. The same on TODAY's 100 members (look-ahead: today's members are the survivors; shown only to compare).
Run: python research/dividend_swing/kse.py (once, ~3 min) then python research/dividend_swing/study7.py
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

SIDE = 0.0025
H = (5, 10, 21, 63, 126, 252)


def summ(s: pd.Series, yrs: pd.Series | None = None) -> str:
    s = s.dropna()
    if len(s) < 8:
        return f"n {len(s):4d}"
    t = s.mean() / (s.std(ddof=1) / np.sqrt(len(s)))
    out = f"n {len(s):4d}  avg {s.mean()*100:+6.2f}%  median {s.median()*100:+6.2f}%  beat {(s > 0).mean()*100:3.0f}%  t {t:+5.2f}"
    if yrs is not None:
        yy = pd.Series(s.values, index=yrs.loc[s.index].values).groupby(level=0).mean()
        out += f"  years+ {(yy > 0).sum()}/{len(yy)}"
    return out


def month_panel(h: pd.DataFrame) -> pd.DataFrame:
    sym = h["sym"].values
    ex = (h["tr"].fillna(0) - h["uni_ew"]).values
    lx = np.log1p(np.clip(ex, -0.95, None))
    cs = pd.Series(lx).groupby(sym).cumsum().values
    me = h.groupby(["sym", "m"]).tail(1).index.values
    rows = []
    nxt_member = set(zip(h.loc[h["member"], "sym"], h.loc[h["member"], "m"]))
    months = sorted(h["m"].unique())
    nm = {m: months[i + 1] for i, m in enumerate(months[:-1])}
    for r in me:
        s, m = sym[r], h["m"].values[r]
        if (s, nm.get(m)) not in nxt_member:          # a member for the coming month
            continue
        rec = {"sym": s, "date": h["date"].values[r], "y": h["y"].values[r], "cons": h["cons"].values[r],
               "v2": h["v2"].values[r], "raised": h["raised"].values[r], "sector": h["sector"].values[r]}
        for n in H:
            k = r + n
            rec[f"f{n}"] = np.expm1(cs[k] - cs[r]) if k < len(sym) and sym[k] == s else np.nan
        rows.append(rec)
    p = pd.DataFrame(rows)
    p["yr"] = p["date"].str[:4]
    return p[p["date"] >= "2011-06-30"]


def trades(h: pd.DataFrame, today_only: bool = False) -> pd.DataFrame:
    """Fresh v2 entries of members; all exit styles from one entry."""
    sym, v2, mem = h["sym"].values, h["v2"].values.astype(bool), h["member"].values.astype(bool)
    if today_only:
        mem = h["kse_now"].values.astype(bool)
    o, c, adj_c = h["o"].values, h["c"].values, h["adj_c"].values
    tr, u, gap = h["tr"].fillna(0).values, h["uni_ew"].values, h["gap"].values
    uo = kse.open_bench(h)          # the yardstick also buys at the open on the entry day
    dps12 = h["dps12"].values
    ma20 = pd.Series(adj_c).groupby(sym).transform(lambda x: x.rolling(20, min_periods=15).mean()).values
    n = len(sym)
    rows = []
    last_q = {}
    for i in np.where(v2 & mem)[0]:
        s = sym[i]
        if h["date"].values[i] < "2011-06-30":
            continue
        prev = last_q.get(s, -10**9)
        last_q[s] = i
        if i - prev <= 20:          # still the same spell (qualified within the last 20 sessions)
            continue
        e = i + 1
        if e + 1 >= n or sym[e] != s or not (o[e] > 0) or gap[e] < 0.997:
            continue
        end = min(e + 252, n - 1)
        while sym[end] != s:
            end -= 1
        if end - e < 5:
            continue
        # daily stock and universe returns from the entry open
        r_s = np.r_[c[e] / o[e] - 1, tr[e + 1:end + 1]]
        r_u = np.r_[uo[e], u[e + 1:end + 1]]
        vs = np.cumprod(1 + r_s)
        vu = np.cumprod(1 + r_u)
        rec = {"sym": s, "date": h["date"].values[i], "y": h["y"].values[i], "sector": h["sector"].values[i],
               "bank": h["sector"].values[i] == "COMMERCIAL BANKS", "days": len(r_s)}
        for k in H:
            if k <= len(r_s):
                rec[f"h{k}"] = vs[k - 1] * (1 - SIDE) ** 2 / vu[k - 1] - 1
                rec[f"a{k}"] = vs[k - 1] * (1 - SIDE) ** 2 - 1
        rec["mae126"] = vs[:126].min() - 1
        rec["mfe126"] = vs[:126].max() - 1
        rec["mae252"] = vs.min() - 1

        def exit_at(j: int, lab: str) -> None:
            rec[f"x_{lab}"] = vs[j] * (1 - SIDE) ** 2 / vu[j] - 1
            rec[f"xa_{lab}"] = vs[j] * (1 - SIDE) ** 2 - 1
            rec[f"xd_{lab}"] = j + 1

        # anchor: price (bonus adjusted) reaches 12.5x the dividend at entry
        tgt = dps12[i] / 0.08
        path_px = adj_c[e:end + 1]
        hit = np.where(path_px >= tgt)[0]
        exit_at(hit[0] if len(hit) else len(r_s) - 1, "anchor")
        rec["anchor_hit"] = len(hit) > 0
        for p_ in (0.10, 0.15, 0.20):
            lim = min(126, len(r_s)) - 1
            hp = np.where(vs[:lim + 1] - 1 >= p_)[0]
            exit_at(hp[0] if len(hp) else lim, f"p{int(p_*100)}")
            rec[f"hit_p{int(p_*100)}"] = len(hp) > 0
        st = np.where(vs - 1 <= -0.15)[0]
        j_stop = st[0] if len(st) else 10**9
        j_anchor = hit[0] if len(hit) else len(r_s) - 1
        exit_at(min(j_stop, j_anchor), "stop15")
        rec["stopped"] = j_stop < j_anchor
        # dip entry: a close 5% under the signal-day close within 21 sessions, then hold 126
        sig_c = adj_c[i]
        dip = np.where(adj_c[e:min(e + 21, end + 1)] <= 0.95 * sig_c)[0]
        if len(dip):
            d0 = e + dip[0]
            d1 = min(d0 + 126, end)
            g_s = np.prod(1 + tr[d0 + 1:d1 + 1])
            g_u = np.prod(1 + u[d0 + 1:d1 + 1])
            rec["x_dip"] = g_s * (1 - SIDE) ** 2 / g_u - 1
        rec["dip_fill"] = len(dip) > 0
        # confirmation: first close above the 20-day average within 42 sessions, then hold 126
        cf = np.where(adj_c[e:min(e + 42, end + 1)] > ma20[e:min(e + 42, end + 1)])[0]
        if len(cf):
            d0 = e + cf[0]
            d1 = min(d0 + 126, end)
            rec["x_confirm"] = np.prod(1 + tr[d0 + 1:d1 + 1]) * (1 - SIDE) ** 2 / np.prod(1 + u[d0 + 1:d1 + 1]) - 1
            rec["confirm_wait"] = cf[0]
        # two halves: half at the open; half at the first close 10% under the entry open within 63, else at 63
        if len(r_s) > 63:
            fall = np.where(vs[:63] - 1 <= -0.10)[0]
            j2 = fall[0] if len(fall) else 62
            v_first = vs[-1] / 1.0
            v_second = vs[-1] / vs[j2]
            vu_first, vu_second = vu[-1], vu[-1] / vu[j2]
            rec["x_halves"] = (0.5 * v_first + 0.5 * v_second) * (1 - SIDE) ** 2 / (0.5 * vu_first + 0.5 * vu_second) - 1
            rec["x_full252"] = vs[-1] * (1 - SIDE) ** 2 / vu[-1] - 1
            rec["halves_dip"] = len(fall) > 0
        rows.append(rec)
    t = pd.DataFrame(rows)
    t["yr"] = t["date"].str[:4]
    return t


def report_trades(t: pd.DataFrame, lab: str) -> None:
    print(f"\n  {lab}: {len(t)} fresh entries, {t['sym'].nunique()} stocks, {len(t)/15.5:.1f} a year")
    yrs = t["yr"]
    print("   hold a fixed time (excess vs the KSE-100 proxy, after costs | absolute total return):")
    for k in H:
        a = t[f"a{k}"].dropna()
        print(f"     {k:3d} sessions  {summ(t[f'h{k}'], yrs)}  | absolute avg {a.mean()*100:+6.1f}%, made money {(a > 0).mean()*100:3.0f}%")
    print("   exit styles:")
    for k, l_ in (("anchor", "sell at 12.5x the dividend or after 252"), ("p10", "+10% target or after 126"),
                  ("p15", "+15% target or after 126"), ("p20", "+20% target or after 126"),
                  ("stop15", "15% closing stop, else anchor / 252")):
        d = t[f"xd_{k}"]
        print(f"     {l_:38s} {summ(t[f'x_{k}'], yrs)}  avg {d.mean():5.0f} sessions")
    print(f"     anchor reached within 252 sessions: {t['anchor_hit'].mean()*100:.0f}%;  +10% {t['hit_p10'].mean()*100:.0f}%, "
          f"+15% {t['hit_p15'].mean()*100:.0f}%, +20% {t['hit_p20'].mean()*100:.0f}% within 126;  15% stop hit {t['stopped'].mean()*100:.0f}%")
    print(f"     worst point in the first 126 sessions: median {t['mae126'].median()*100:+.0f}%, 1 in 4 {t['mae126'].quantile(0.25)*100:+.0f}%; "
          f"best point: median {t['mfe126'].median()*100:+.0f}%")
    print("   entry styles (all held 126 sessions after entry):")
    print(f"     enter at the next open (h126)            {summ(t['h126'], yrs)}")
    x = t[t["dip_fill"]]
    print(f"     wait for a 5% dip (filled {t['dip_fill'].mean()*100:.0f}%)      {summ(x['x_dip'], yrs)}")
    print(f"       the ones that never dipped, held 126   {summ(t[~t['dip_fill']]['h126'], yrs)}")
    print(f"     wait for a close above the 20-day avg   {summ(t['x_confirm'], yrs)}  (median wait {t['confirm_wait'].median():.0f} sessions)")
    print(f"     two halves (2nd half 10% lower or day 63), 252 vs all-in 252: {summ(t['x_halves'], yrs)} | {summ(t['x_full252'], yrs)}")
    for a_, b_ in (("2011", "2018"), ("2019", "2026")):
        z = t[(t["yr"] >= a_) & (t["yr"] <= b_)]
        print(f"   entries {a_}-{b_}: 21d {summ(z['h21'])} | 126d {summ(z['h126'])} | 252d {summ(z['h252'])}")
    print("   banks vs the rest (126 sessions): banks", summ(t[t["bank"]]["h126"]), "| others", summ(t[~t["bank"]]["h126"]))


def main() -> None:
    d = kse.load()
    h = d["h"]
    print("=== 1. KSE-100 proxy, month-end panel: forward excess total return vs the equal-weight proxy ===")
    p = month_panel(h)
    print(f"member-months {len(p)}, stocks {p['sym'].nunique()}, months {p['date'].str[:7].nunique()}")
    groups = [("v2 buy (the model)", p["v2"].astype(bool)),
              ("payer, yield 15%+", p["cons"].astype(bool) & (p["y"] >= 0.15)),
              ("payer, yield 10-15%", p["cons"].astype(bool) & p["y"].between(0.10, 0.15, inclusive="left")),
              ("payer, yield 6-10%", p["cons"].astype(bool) & p["y"].between(0.06, 0.10, inclusive="left")),
              ("payer, yield < 6%", p["cons"].astype(bool) & (p["y"] < 0.06)),
              ("not a steady payer", ~p["cons"].astype(bool))]
    print(f"   {'group':24s} {'rows':>5s}" + "".join(f" {('%dd' % n):>8s}" for n in H) + "   beat252  2011-18  2019-26")
    for lab, m in groups:
        x = p[m]
        line = f"   {lab:24s} {len(x):5d}"
        for n in H:
            line += f" {x[f'f{n}'].mean()*100:+7.2f}%"
        s = x["f252"].dropna()
        e, l_ = x[x["yr"] <= "2018"]["f252"].mean(), x[x["yr"] >= "2019"]["f252"].mean()
        print(line + f"   {(s > 0).mean()*100:5.0f}%  {e*100:+6.1f}%  {l_*100:+6.1f}%")
    # month-by-month spread v2 minus the rest, overlap-adjusted t for every horizon
    print("   v2 minus every other member, month by month (t overlap-adjusted):")
    for n in H:
        dd = []
        for _, g in p.groupby(p["date"].str[:7]):
            a, b = g[g["v2"].astype(bool)][f"f{n}"].dropna(), g[~g["v2"].astype(bool)][f"f{n}"].dropna()
            if len(a) and len(b):
                dd.append(a.mean() - b.mean())
        dd = np.array(dd)
        ov = max(1, n / 21)
        print(f"     {n:3d} sessions: {dd.mean()*100:+6.2f} points, t {dd.mean()/(dd.std(ddof=1)/np.sqrt(len(dd)/ov)):+5.2f}, "
              f"positive months {(dd > 0).mean()*100:3.0f}% ({len(dd)} months)")

    print("\n=== 2. Swing trades from the first day a KSE-100 member qualifies ===")
    t = trades(h)
    report_trades(t, "KSE-100 proxy")
    t.to_csv(HERE / "kse_trades.csv.gz", index=False)
    print("\n   entries by year:", t.groupby("yr").size().to_dict())
    print("   most frequent:", t["sym"].value_counts().head(12).to_dict())

    print("\n=== 3. The monthly v2 portfolio inside the KSE-100 proxy ===")
    me = h.groupby(["sym", "m"]).tail(1)
    months = sorted(h["m"].unique())
    nm = {m: months[i + 1] for i, m in enumerate(months[:-1])}
    mem_next = set(zip(h.loc[h["member"], "sym"], h.loc[h["member"], "m"]))
    me = me[[(s, nm.get(m)) in mem_next for s, m in zip(me["sym"], me["m"])]].copy()
    hi250 = h.groupby("sym")["adj_c"].transform(lambda x: x.rolling(250, min_periods=200).max())
    me["at_high"] = me["adj_c"] >= 0.98 * hi250.loc[me.index]
    me["bank"] = me["sector"] == "COMMERCIAL BANKS"
    me["sell"] = (me["at_high"] & ~me["raised"]) | (me["y"] <= 0.08) | ~me["cons"]
    me["buy"] = me["v2"].astype(bool)
    mr = h.assign(g=1 + h["tr"].fillna(0)).groupby(["sym", "m"])["g"].prod().sub(1).unstack()
    mr = mr.loc[:, [c for c in mr.columns if "2011-12" <= c <= "2026-11"]]
    r = study5.run(me, mr, "buy", "sell")
    u = h.drop_duplicates("date")[["m", "uni_ew", "uni_cw"]]
    bew = u.groupby("m")["uni_ew"].apply(lambda s: np.prod(1 + s) - 1)
    bcw = u.groupby("m")["uni_cw"].apply(lambda s: np.prod(1 + s) - 1)
    cut = lambda s: s[(s.index >= study5.START) & (s.index <= study5.END)]  # noqa: E731
    bew, bcw = cut(bew), cut(bcw)
    print(study5.header().replace("yrs>big", "yrs>ew "))
    print(study5.stats(bew, "KSE-100 proxy, equal weight, total return", bew))
    print(study5.stats(bcw, "KSE-100 proxy, market-value weight, total return", bew))
    print(study5.stats(r, "v2 inside the KSE-100 proxy", bew))
    rb = study5.run(me, mr, "buy", "sell", bank_cap=0.5)
    print(study5.stats(rb, "v2 inside the KSE-100 proxy, banks <= 50%", bew))
    for lab, bb in (("equal weight", bew), ("market-value weight", bcw)):
        e = r - bb.reindex(r.index)
        m_, lo, hi, pp = study5.bootstrap(e)
        print(f"   excess over the proxy ({lab}): {m_*100:+.1f}%/yr, 90% range {lo*100:+.1f} .. {hi*100:+.1f}, P(>0) {pp*100:.0f}%")
    print("   calendar years (v2 | proxy equal | proxy market-value):")
    for y in range(2012, 2027):
        f_ = lambda s: (1 + s[s.index.str.startswith(str(y))]).prod() - 1  # noqa: E731
        print(f"     {y}: {f_(r)*100:6.1f}% | {f_(bew)*100:6.1f}% | {f_(bcw)*100:6.1f}%")

    print("\n=== 4. Today's 100 members (survivors: look-ahead, comparison only) ===")
    t2 = trades(h, today_only=True)
    print(f"   {len(t2)} entries: 21d {summ(t2['h21'])} | 126d {summ(t2['h126'])} | 252d {summ(t2['h252'])} | anchor {summ(t2['x_anchor'])}")


if __name__ == "__main__":
    main()
