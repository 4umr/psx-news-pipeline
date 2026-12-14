"""How KSE-100 stocks rise (2011-2026): the usual path of a big rise, what was true when it started, what usually
happens after a stock is already up, and what pushed dividend stocks back to their anchor.

A. Big rises (described with hindsight): total-return index (dividends in) up 30%+ from a 6-month low within 126
   sessions; the rise ends when the price falls 15% from its peak or after 252 sessions. Gain, length, the deepest dip
   on the way up. Conditions on the low day compared with ordinary member days (lift = how much more common).
B. Point-in-time patterns (tradeable): the first day a member is up 20% from its 6-month low; the first new 52-week
   high in 3 months; the first day 25% below the 52-week high. Forward excess vs the equal-weight KSE-100 proxy.
C. What happened before a dividend stock reached its anchor (12.5x the dividend) vs the trades that did not reach it.
D. Months in which big rises started.
Run after kse.py and study7.py: python research/dividend_swing/study8.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))
import kse  # noqa: E402
import study4  # noqa: E402


def summ(s: pd.Series) -> str:
    s = s.dropna()
    if len(s) < 8:
        return f"n {len(s):4d}"
    t = s.mean() / (s.std(ddof=1) / np.sqrt(len(s)))
    return f"n {len(s):5d}  avg {s.mean()*100:+6.2f}%  median {s.median()*100:+6.2f}%  beat {(s > 0).mean()*100:3.0f}%  t {t:+5.2f}"


def rises(h: pd.DataFrame) -> pd.DataFrame:
    out = []
    for s, g in h.groupby("sym", sort=False):
        idx = g.index.values
        tri = g["tri"].values
        mem = g["member"].values
        n = len(tri)
        i = 0
        lo_i = 0
        while i < n:
            # running low over the last 126 sessions
            a = max(0, i - 125)
            lo_i = a + int(np.argmin(tri[a:i + 1]))
            if tri[i] >= 1.30 * tri[lo_i] and i - lo_i <= 126 and mem[lo_i]:
                # walk forward to the peak: end when 15% below the running peak or 252 sessions after the low
                pk = i
                j = i
                while j < n - 1 and j - lo_i < 252:
                    j += 1
                    if tri[j] > tri[pk]:
                        pk = j
                    elif tri[j] < 0.85 * tri[pk]:
                        break
                seg = tri[lo_i:pk + 1]
                run_max = np.maximum.accumulate(seg)
                dip = (seg / run_max - 1).min()
                out.append(dict(sym=s, row=idx[lo_i], low=g["date"].values[lo_i], peak=g["date"].values[pk],
                                gain=tri[pk] / tri[lo_i] - 1, days=pk - lo_i, days_to30=i - lo_i, dip=dip,
                                ended="fell 15%" if j < n - 1 and j - lo_i < 252 else "time"))
                i = j + 1
                continue
            i += 1
    return pd.DataFrame(out)


def features(h: pd.DataFrame, rows: np.ndarray, sev: dict) -> pd.DataFrame:
    sym = h["sym"].values
    tri = h["tri"].values
    val = (h["c"] * h["v"]).values
    f = []
    for r in rows:
        s = sym[r]
        ok = lambda k: k >= 0 and sym[k] == s  # noqa: E731
        hi = tri[max(r - 250, 0):r + 1][sym[max(r - 250, 0):r + 1] == s].max()
        v20 = np.nanmean(val[r - 19:r + 1]) if ok(r - 19) else np.nan
        v120 = np.nanmean(val[r - 139:r - 19]) if ok(r - 139) else np.nan
        f.append(dict(sym=s, date=h["date"].values[r], c=h["c"].values[r], y=h["y"].values[r], v2=bool(h["v2"].values[r]),
                      cons=bool(h["cons"].values[r]), raised=bool(h["raised"].values[r]), sector=h["sector"].values[r],
                      dd_hi=tri[r] / hi - 1, mom6=tri[r] / tri[r - 126] - 1 if ok(r - 126) else np.nan,
                      ret1m=tri[r] / tri[r - 21] - 1 if ok(r - 21) else np.nan, vol_ratio=v20 / v120 if v120 else np.nan))
    p = pd.DataFrame(f)
    p = pd.concat([p, study4.earnings_features(p, sev), study4.macro_features(p)], axis=1)
    p["days_since_res"] = (pd.to_datetime(p["date"]) - pd.to_datetime(p["res_date"])).dt.days
    p["pe"] = np.where(p["ttm"] > 0, p["c"] / p["ttm"], np.nan)
    return p


def lift_table(ev: pd.DataFrame, base: pd.DataFrame) -> None:
    tests = [
        ("dividend model v2 qualifies", lambda x: x["v2"]),
        ("steady payer, yield 6%+", lambda x: x["cons"] & (x["y"] >= 0.06)),
        ("not a steady payer", lambda x: ~x["cons"]),
        ("25%+ below the 52-week high", lambda x: x["dd_hi"] <= -0.25),
        ("within 10% of the 52-week high", lambda x: x["dd_hi"] > -0.10),
        ("down 20%+ over 6 months", lambda x: x["mom6"] <= -0.20),
        ("last result: profit up 20%+", lambda x: x["res_yoy"] >= 0.2),
        ("last result: profit down 20%+", lambda x: x["res_yoy"] <= -0.2),
        ("result out in the last 20 days", lambda x: x["days_since_res"] <= 20),
        ("trailing P/E under 6", lambda x: x["pe"] < 6),
        ("loss-making (no P/E)", lambda x: x["ttm"] <= 0),
        ("value traded 20d > 1.5x the usual", lambda x: x["vol_ratio"] >= 1.5),
        ("SBP cutting (cut in last 12 months)", lambda x: x["cycle"] == "cutting"),
        ("SBP hiking", lambda x: x["cycle"] == "hiking"),
        ("KSE-100 below its 10-month average", lambda x: x["kse_up"] == False),  # noqa: E712
        ("bank", lambda x: x["sector"] == "COMMERCIAL BANKS"),
        ("cement", lambda x: x["sector"] == "CEMENT"),
        ("E&P", lambda x: x["sector"] == "OIL & GAS EXPLORATION COMPANIES"),
        ("power", lambda x: x["sector"] == "POWER GENERATION & DISTRIBUTION"),
        ("fertilizer", lambda x: x["sector"] == "FERTILIZER"),
        ("tech", lambda x: x["sector"] == "TECHNOLOGY & COMMUNICATION"),
        ("autos", lambda x: x["sector"] == "AUTOMOBILE ASSEMBLER"),
    ]
    print(f"   {'condition on the low day':40s} {'rise lows':>9s} {'all days':>9s} {'lift':>6s}   2011-18 lift  2019-26 lift")
    for lab, f in tests:
        a = f(ev).fillna(False).astype(bool).mean()
        b = f(base).fillna(False).astype(bool).mean()
        e1, b1 = ev[ev["date"] < "2019"], base[base["date"] < "2019"]
        e2, b2 = ev[ev["date"] >= "2019"], base[base["date"] >= "2019"]
        l1 = f(e1).fillna(False).astype(bool).mean() / max(f(b1).fillna(False).astype(bool).mean(), 1e-9)
        l2 = f(e2).fillna(False).astype(bool).mean() / max(f(b2).fillna(False).astype(bool).mean(), 1e-9)
        print(f"   {lab:40s} {a*100:8.0f}% {b*100:8.0f}% {a/max(b,1e-9):6.2f}   {l1:10.2f}   {l2:10.2f}")


def fwd(h: pd.DataFrame, rows: np.ndarray, ns=(21, 63, 126)) -> pd.DataFrame:
    sym = h["sym"].values
    ex = np.log1p(np.clip((h["tr"].fillna(0) - h["uni_ew"]).values, -0.95, None))
    cs = pd.Series(ex).groupby(sym).cumsum().values
    out = {}
    for n in ns:
        k = rows + n
        okk = (k < len(sym))
        v = np.full(len(rows), np.nan)
        kk = np.where(okk, k, 0)
        good = okk & (sym[kk] == sym[rows])
        v[good] = np.expm1(cs[kk[good]] - cs[rows[good]])
        out[f"f{n}"] = v
    return pd.DataFrame(out)


def main() -> None:
    d = kse.load()
    h, sev = d["h"], d["sev"]
    h = h[h["date"] >= "2011-01-01"].reset_index(drop=True)
    print("=== A. Big rises of KSE-100 proxy members: up 30%+ (with dividends) from a 6-month low within 126 sessions ===")
    r = rises(h)
    r = r[r["low"] >= "2011-06-30"]
    print(f"   rises: {len(r)} in {r['sym'].nunique()} stocks ({len(r)/15.5:.0f} a year)")
    print(f"   gain low to peak: median {r['gain'].median()*100:.0f}%, 1 in 4 above {r['gain'].quantile(0.75)*100:.0f}%, 1 in 10 above {r['gain'].quantile(0.9)*100:.0f}%")
    print(f"   sessions low to peak: median {r['days'].median():.0f}, 1 in 4 over {r['days'].quantile(0.75):.0f}; "
          f"sessions to the first +30%: median {r['days_to30'].median():.0f}")
    print(f"   deepest dip on the way up (from the high so far): median {r['dip'].median()*100:.0f}%, 1 in 4 deeper than {r['dip'].quantile(0.25)*100:.0f}%; "
          f"rises with a 10%+ dip inside: {(r['dip'] <= -0.10).mean()*100:.0f}%")
    print(f"   how they ended: {r['ended'].value_counts().to_dict()}")
    sec = json.load(open(ROOT / "data/history_2010.sectors.json"))
    r["sector"] = r["sym"].map(sec)
    print("   rises by sector (sectors with 15+): " + ", ".join(f"{k[:18]} {v}" for k, v in r["sector"].value_counts().items() if v >= 15))
    print("   rises by year:", r["low"].str[:4].value_counts().sort_index().to_dict())

    print("\n   conditions on the LOW day vs ordinary member days (hindsight: the low is only known later)")
    ev = features(h, r["row"].values, sev)
    mrows = np.where(h["member"].values & (h["date"].values >= "2011-06-30"))[0][::15]
    base = features(h, mrows, sev)
    lift_table(ev, base)

    print("\n=== B. Point in time: after a stock is already up (forward excess vs the equal-weight proxy) ===")
    sym = h["sym"].values
    tri = h["tri"].values
    mem = h["member"].values.astype(bool)
    lo126 = pd.Series(tri).groupby(sym).transform(lambda x: x.rolling(126, min_periods=100).min()).values
    hi250 = pd.Series(tri).groupby(sym).transform(lambda x: x.rolling(250, min_periods=200).max()).values
    up20 = (tri >= 1.20 * lo126)
    newhi = tri >= hi250
    down25 = tri <= 0.75 * hi250
    dates = h["date"].values

    def first(flag: np.ndarray, gap: int) -> np.ndarray:
        rows, last = [], {}
        for i in np.where(flag & mem & (dates >= "2011-06-30"))[0]:
            s = sym[i]
            if i - last.get(s, -10**9) > gap:
                rows.append(i)
            last[s] = i
        return np.array(rows)

    for lab, flag, gap in (("first day up 20% from the 6-month low", up20, 63), ("first new 52-week high in 3 months", newhi, 63),
                           ("first day 25%+ below the 52-week high", down25, 63)):
        rows = first(flag, gap)
        f_ = fwd(h, rows)
        yr = pd.Series(dates[rows]).str[:4]
        print(f"   {lab} ({len(rows)} cases)")
        for n in (21, 63, 126):
            s = pd.Series(f_[f"f{n}"].values)
            yy = s.groupby(yr.values).mean()
            e, l_ = s[yr.values <= "2018"].mean(), s[yr.values >= "2019"].mean()
            print(f"     {n:3d} sessions {summ(s)}  years+ {(yy > 0).sum()}/{len(yy)}  2011-18 {e*100:+.1f}%  2019-26 {l_*100:+.1f}%")
    # continuation after +20%: how far does it go, how often does it give it all back
    rows = first(up20, 63)
    gone_on, gave_back = [], []
    for i in rows:
        s = sym[i]
        j = min(i + 126, len(sym) - 1)
        while sym[j] != s:
            j -= 1
        seg = tri[i:j + 1]
        gone_on.append(seg.max() / tri[i] - 1)
        gave_back.append((seg <= lo126[i] * 1.05).any())
    gone_on = np.array(gone_on)
    print(f"   after the first +20% from the low: went on another 10%+ within 126 sessions {(gone_on >= 0.10).mean()*100:.0f}%, "
          f"20%+ {(gone_on >= 0.20).mean()*100:.0f}%; fell back to within 5% of the low {np.mean(gave_back)*100:.0f}%")
    # does it matter WHY: dividend payer at the low / good result / market up
    f2 = features(h, rows, sev)
    ff = fwd(h, rows)
    f2 = pd.concat([f2, ff], axis=1)
    print("   the same +20% days split by what is true then (126-session excess):")
    for lab, m in (("steady payer yield 8%+", f2["cons"] & (f2["y"] >= 0.08)), ("not a payer", ~f2["cons"]),
                   ("last result profit up 20%+", f2["res_yoy"] >= 0.2), ("last result profit down 20%+", f2["res_yoy"] <= -0.2),
                   ("KSE-100 above its 10-month avg", f2["kse_up"] == True), ("KSE-100 below", f2["kse_up"] == False),  # noqa: E712
                   ("volume 1.5x usual", f2["vol_ratio"] >= 1.5), ("volume normal", f2["vol_ratio"] < 1.5)):
        print(f"     {lab:32s} {summ(f2[m.fillna(False).astype(bool)]['f126'])}")

    print("\n=== C. What came before a dividend stock reached its anchor (12.5x the dividend) ===")
    t = pd.read_csv(HERE / "kse_trades.csv.gz")
    res = pd.read_csv(ROOT / "data/results.csv.gz").dropna(subset=["yy"])
    res = res[res["kind"].isin(["1Q", "HY", "3Q", "FY", "CY"])]
    res["yy"] = res["yy"].astype(int)
    key = {(s, k, y): (dv, e) for s, k, y, dv, e in zip(res["sym"], res["kind"], res["yy"], res["div"].fillna(0), res["eps_cum"])}
    res["div_up"] = [(dv > 1.1 * key.get((s, k, y - 1), (np.inf, 0))[0]) for s, k, y, dv in zip(res["sym"], res["kind"], res["yy"], res["div"].fillna(0))]
    res["eps_up"] = [((e - key.get((s, k, y - 1), (0, np.nan))[1]) / abs(key.get((s, k, y - 1), (0, np.nan))[1]) >= 0.2)
                     if pd.notna(key.get((s, k, y - 1), (0, np.nan))[1]) and key.get((s, k, y - 1), (0, np.nan))[1] not in (0,) and pd.notna(e) else False
                     for s, k, y, e in zip(res["sym"], res["kind"], res["yy"], res["eps_cum"])]
    pol = pd.DataFrame(study4.POLICY, columns=["d", "r"])
    pol["chg"] = pol["r"].diff()
    cuts = pol[pol["chg"] < 0]["d"].values
    hikes = pol[pol["chg"] > 0]["d"].values
    kd = h.drop_duplicates("date").set_index("date")["uni_cw"]
    kidx = (1 + kd).cumprod()
    rows = []
    for _, x in t.iterrows():
        d0 = pd.Timestamp(x["date"])
        if x["anchor_hit"]:
            end = d0 + pd.Timedelta(days=int(x["xd_anchor"] * 1.45))
        else:
            end = d0 + pd.Timedelta(days=int(min(x["days"], 252) * 1.45))
        w0 = end - pd.Timedelta(days=90)
        rr = res[(res["sym"] == x["sym"]) & (pd.to_datetime(res["date"]) > w0) & (pd.to_datetime(res["date"]) <= end)]
        a, b = w0.strftime("%Y-%m-%d"), end.strftime("%Y-%m-%d")
        kk = kidx[(kidx.index > a) & (kidx.index <= b)]
        rows.append(dict(hit=bool(x["anchor_hit"]), result=len(rr) > 0, eps_up=bool(rr["eps_up"].any()), div_up=bool(rr["div_up"].any()),
                         cut=bool(((cuts > a) & (cuts <= b)).any()), hike=bool(((hikes > a) & (hikes <= b)).any()),
                         mkt10=bool(len(kk) > 5 and kk.iloc[-1] / kk.iloc[0] - 1 >= 0.10)))
    c = pd.DataFrame(rows)
    print("   in the 90 days before the anchor was reached (hits) or before the trade ended (no hit):")
    for k, lab in (("result", "a result came out"), ("eps_up", "a result with profit up 20%+"), ("div_up", "a dividend raised 10%+"),
                   ("cut", "SBP cut rates"), ("hike", "SBP raised rates"), ("mkt10", "KSE-100 (proxy) up 10%+")):
        print(f"     {lab:34s} hits {c[c['hit']][k].mean()*100:4.0f}%   no hit {c[~c['hit']][k].mean()*100:4.0f}%")
    print(f"     (hits {c['hit'].sum()}, no hit {(~c['hit']).sum()})")

    print("\n=== D. Month a big rise started (low day) vs an even spread ===")
    mm = r["low"].str[5:7].value_counts().sort_index()
    exp = len(r) / 12
    print("   " + "  ".join(f"{m}:{v} ({v/exp:.2f}x)" for m, v in mm.items()))
    r.to_csv(HERE / "kse_rises.csv.gz", index=False)


if __name__ == "__main__":
    main()
