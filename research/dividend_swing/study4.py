"""Dividend model v2: which factors decide whether a high-yield PSX stock is a bargain or a trap (2011-2026).

Builds on study.py (the 10x-dividend rule: consistent payers at yield >= 10% beat the market over 12 months).
Adds point-in-time factors to every month-end row of the yield panel and tests each one:
  dividend record  : years paid in a row, payments a year, 3-year dividend growth, a cut in the last 3 years, steadiness
  profit           : trailing EPS (bonus adjusted), EPS growth vs a year ago, latest result vs a year earlier,
                     profit cover of the dividend, earnings yield
  statements       : ROE (latest, 5-year average, worst), cash from operations vs profit, free cash flow vs dividends,
                     interest-bearing debt vs equity, price to book (Karachi Stocks annual statements, counted only
                     from the day that year's annual result was announced)
  price            : 12-1 month momentum, last month, above the 200-day average, distance from the 52-week high,
                     60-day volatility, value traded
  market and rates : SBP policy rate level and cycle (last move a cut / hike within 12 months), yield minus policy rate,
                     market median yield of payers, yield rank within the month, KSE-100 above its 10-month average
  type             : sector, bank, state-owned, multinational subsidiary
Then: does the price come back to the anchor (yield 8% = 12.5x the dividend) and how far it falls first;
dividend announcement surprises (raise / cut / omission / resumption) and the drift after them;
the dividend-month premium (months a stock is expected to pay).
Outputs: study4.out (printed), panel4.csv.gz (the enriched panel, used by study5.py).
Run: python research/dividend_swing/study4.py   (about 5-8 minutes)
"""
from __future__ import annotations

import glob
import json
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))
import study  # noqa: E402
from pipeline.pf.data import POLICY, index_series  # noqa: E402

pd.set_option("display.width", 230)
pd.set_option("display.max_columns", 40)

SOE = {"NBP", "BOP", "OGDC", "PPL", "PSO", "SNGP", "SSGC", "PIAA"}
MNC = {"PAKT", "COLG", "ABOT", "GLAXO", "HALEON", "NESTLE", "UPFL", "SHEL", "SIEM", "SAPL", "HCAR", "PSMC", "SCBPL",
       "RMPL", "OTSU", "IBLHL", "BATA", "KHTC", "PAKOXY", "ICI"}
BONUS_PCT = (5, 7.5, 10, 12.5, 15, 17.5, 20, 25, 30, 33.33, 35, 40, 50, 60, 75, 100, 150, 200)
SPLITS = (2, 2.5, 3, 4, 5, 10)


# ----------------------------------------------------------------------------------------------- share events
def share_events(h: pd.DataFrame, ev: pd.DataFrame) -> dict[str, tuple[np.ndarray, np.ndarray]]:
    """Bonus issues and splits only: an ex-date gap that is not a matched cash dividend, snaps to a bonus ratio
    announced in the 120 days before (results row with bonus > 0) or to a split ratio (<= 1/2)."""
    res = pd.read_csv(ROOT / "data/results.csv.gz")
    bon = res[res["bonus"] > 0][["sym", "date", "bonus"]]
    bon_by = {s: g for s, g in bon.groupby("sym")}
    divrows = set(ev["row"].values)
    g = h[(h["gap"] < 0.97) & (h["gap"] > 0.05) & ~h.index.isin(divrows) & h["pc"].notna()]
    out: dict[str, list] = {}
    unexplained = 0
    for r in g.itertuples():
        gap, ok = r.gap, None
        b = bon_by.get(r.sym)
        if b is not None:
            d0 = (pd.Timestamp(r.date) - pd.Timedelta(days=120)).strftime("%Y-%m-%d")
            for bp in b[(b["date"] >= d0) & (b["date"] <= r.date)]["bonus"]:
                f = 100 / (100 + bp)
                if abs(gap / f - 1) < 0.03:
                    ok = f
        if ok is None:
            for sp in SPLITS:
                if abs(gap * sp - 1) < 0.03:
                    ok = 1 / sp
        if ok is None and gap <= 0.92:
            for bp in BONUS_PCT:
                f = 100 / (100 + bp)
                if abs(gap / f - 1) < 0.015:
                    ok = f
        if ok is None:
            unexplained += 1
            continue
        out.setdefault(r.sym, []).append((r.date, ok))
    print(f"share events (bonus / split): {sum(len(v) for v in out.values())} in {len(out)} stocks; "
          f"other ex-date gaps under 0.97 not used: {unexplained}")
    return {s: (np.array([d for d, _ in v]), np.array([f for _, f in v])) for s, v in out.items()}


def factor(sev: dict, s: str, frm: str, to: str) -> float:
    """Price factor of share events after `frm` up to `to` (multiply an old per-share figure by it)."""
    if s not in sev:
        return 1.0
    d, f = sev[s]
    m = (d > frm) & (d <= to)
    return float(np.prod(f[m])) if m.any() else 1.0


# ------------------------------------------------------------------------------------------------- features
def price_features(h: pd.DataFrame, rows: np.ndarray, p: pd.DataFrame) -> pd.DataFrame:
    sym = h["sym"].values
    tr = h["tr"].fillna(0).values
    tri = h.assign(g=1 + h["tr"].fillna(0)).groupby("sym")["g"].cumprod().values
    ma200 = pd.Series(tri).groupby(sym).transform(lambda s: s.rolling(200, min_periods=150).mean()).values
    c, adtv = h["c"].values, h["adtv"].values
    out = {k: [] for k in ("mom12_1", "ret1m", "above200", "dd_hi", "vol60", "adtv", "f252abs", "mae252", "reach252",
                           "reach_m", "reach_mae")}
    for r, dps in zip(rows, p["dps12"].values):
        s = sym[r]
        ok = lambda k: 0 <= k < len(sym) and sym[k] == s  # noqa: E731
        out["mom12_1"].append(tri[r - 21] / tri[r - 252] - 1 if ok(r - 252) else np.nan)
        out["ret1m"].append(tri[r] / tri[r - 21] - 1 if ok(r - 21) else np.nan)
        out["above200"].append(tri[r] > ma200[r] if not np.isnan(ma200[r]) else np.nan)
        out["dd_hi"].append(tri[r] / tri[max(r - 250, 0):r + 1][sym[max(r - 250, 0):r + 1] == s].max() - 1)
        w = tr[r - 59:r + 1] if ok(r - 59) else None
        out["vol60"].append(np.std(w) * np.sqrt(250) if w is not None else np.nan)
        out["adtv"].append(adtv[r])
        if ok(r + 252):
            fw = tri[r + 1:r + 253] / tri[r]
            out["f252abs"].append(fw[-1] - 1)
            out["mae252"].append(fw.min() - 1)
            tgt = dps / 0.08                       # price at a yield of 8% (12.5x the dividend), dividend unchanged
            hit = np.where(c[r + 1:r + 253] >= tgt)[0]
            out["reach252"].append(len(hit) > 0 or c[r] >= tgt)
            out["reach_m"].append((hit[0] + 1) / 21 if len(hit) else np.nan)
            out["reach_mae"].append(fw[:hit[0] + 1].min() - 1 if len(hit) else np.nan)
        else:
            for k in ("f252abs", "mae252", "reach252", "reach_m", "reach_mae"):
                out[k].append(np.nan)
    return pd.DataFrame(out, index=p.index)


def dividend_features(p: pd.DataFrame, ev: pd.DataFrame, sev: dict) -> pd.DataFrame:
    evs = {s: g.sort_values("date") for s, g in ev.groupby("sym")}
    out = {k: [] for k in ("dps12b", "dps_prevb", "streak", "n_pay12", "g3", "cut3", "steady")}
    for s, d in zip(p["sym"], p["date"]):
        g = evs[s]
        g = g[g["date"] <= d]
        amt = np.array([a * factor(sev, s, x, d) for a, x in zip(g["dps"].values, g["date"].values)])
        dd = g["date"].values
        yr = []
        for k in range(6):          # annual dividends: 0-1 years ago, 1-2, ... 5-6
            hi_ = (pd.Timestamp(d) - pd.Timedelta(days=365 * k)).strftime("%Y-%m-%d")
            lo_ = (pd.Timestamp(d) - pd.Timedelta(days=365 * (k + 1))).strftime("%Y-%m-%d")
            yr.append(amt[(dd > lo_) & (dd <= hi_)].sum())
        out["dps12b"].append(yr[0])
        out["dps_prevb"].append(yr[1])
        st = 0
        for v in yr:
            if v > 0:
                st += 1
            else:
                break
        known = (pd.Timestamp(d) - pd.Timestamp("2010-06-30")).days // 365   # years of data before d
        out["streak"].append(min(st, known))
        out["n_pay12"].append(int(((dd > (pd.Timestamp(d) - pd.Timedelta(days=365)).strftime("%Y-%m-%d"))).sum()))
        out["g3"].append(yr[0] / yr[3] - 1 if yr[3] > 0 else np.nan)
        out["cut3"].append(any(yr[k] < 0.8 * yr[k + 1] for k in range(3) if yr[k + 1] > 0))
        a4 = np.array(yr[:4])
        out["steady"].append(a4.std() / a4.mean() if (a4 > 0).all() else np.nan)
    return pd.DataFrame(out, index=p.index)


def earnings_features(p: pd.DataFrame, sev: dict) -> pd.DataFrame:
    res = pd.read_csv(ROOT / "data/results.csv.gz").dropna(subset=["eps_cum", "yy"])
    res = res[res["kind"].isin(["1Q", "HY", "3Q", "FY", "CY"])].copy()
    res["full"] = res["kind"].isin(["FY", "CY"])
    res["yy"] = res["yy"].astype(int)
    by = {s: g.sort_values("date") for s, g in res.groupby("sym")}
    out = {k: [] for k in ("ttm", "ttm_prev", "res_yoy", "res_date")}

    def find(g, kind_full, kind, yy):
        x = g[(g["full"]) & (g["yy"] == yy)] if kind_full else g[(g["kind"] == kind) & (g["yy"] == yy)]
        return x.iloc[-1] if len(x) else None

    for s, d in zip(p["sym"], p["date"]):
        g = by.get(s)
        if g is None:
            for k in out:
                out[k].append(np.nan)
            continue
        g = g[g["date"] < d]
        if g.empty:
            for k in out:
                out[k].append(np.nan)
            continue
        r = g.iloc[-1]
        adj = lambda row: row["eps_cum"] * factor(sev, s, row["date"], d)  # noqa: E731
        ttm = ttm_prev = yoy = np.nan
        if r["full"]:
            ttm = adj(r)
            fp = find(g, True, None, r["yy"] - 1)
            if fp is not None:
                ttm_prev = adj(fp)
                yoy = (ttm - ttm_prev) / abs(ttm_prev) if ttm_prev != 0 else np.nan
        else:
            fp, sp = find(g, True, None, r["yy"] - 1), find(g, False, r["kind"], r["yy"] - 1)
            if fp is not None and sp is not None:
                ttm = adj(r) + adj(fp) - adj(sp)
                yoy = (adj(r) - adj(sp)) / abs(adj(sp)) if adj(sp) != 0 else np.nan
                fp2, sp2 = find(g, True, None, r["yy"] - 2), find(g, False, r["kind"], r["yy"] - 2)
                if fp2 is not None and sp2 is not None:
                    ttm_prev = adj(sp) + adj(fp2) - adj(sp2)
        out["ttm"].append(ttm)
        out["ttm_prev"].append(ttm_prev)
        out["res_yoy"].append(yoy)
        out["res_date"].append(r["date"])
    return pd.DataFrame(out, index=p.index)


def _num(v):
    try:
        return float(str(v).replace(",", ""))
    except (TypeError, ValueError):
        return np.nan


def statement_features(p: pd.DataFrame, sev: dict) -> pd.DataFrame:
    res = pd.read_csv(ROOT / "data/results.csv.gz")
    ann = res[res["kind"].isin(["FY", "CY"])].dropna(subset=["yy"])
    ann_date = {(s, int(y)): d for s, y, d in zip(ann["sym"], ann["yy"], ann["date"])}
    fin = {}
    for f in glob.glob(str(ROOT / "data/khi_fin/*.json")):
        s = Path(f).stem
        d = json.load(open(f))
        yrs = d.get("years") or []
        rows = []
        for i, y in enumerate(yrs):
            try:
                y = int(y)
            except ValueError:
                continue
            avail = ann_date.get((s, y % 100)) or f"{y + 1}-05-31"    # conservative when the result date is unknown
            g = lambda k: _num(d[k][i]) if k in d and i < len(d[k]) else np.nan  # noqa: E731
            bvps = g("Book Value per Share")
            if np.isnan(bvps):
                bvps = g("Book Value Per Share")
            rows.append(dict(y=y, avail=avail, roe=g("Return on Equity (%)"), ocf=g("Operating Cash Flow"), pat=g("PAT"),
                             fcfe=g("FCFE"), cdiv=g("Cash Dividend"), eq=g("Shareholder Equity"),
                             ib=np.nansum([g("Interest Bearing Long Term Liability"), g("Interest Bearing Short Term Liability")])
                             if ("Interest Bearing Long Term Liability" in d or "Interest Bearing Short Term Liability" in d) else np.nan,
                             bvps=bvps, bank="Deposits" in d))
        if rows:
            fin[s] = pd.DataFrame(rows).sort_values("avail")
    out = {k: [] for k in ("roe", "roe5", "roe5min", "ocf_pat", "fcf_div", "de_ib", "pb", "bank_fin")}
    for s, d, c in zip(p["sym"], p["date"], p["c"]):
        f = fin.get(s)
        x = f[f["avail"] < d].sort_values("y") if f is not None else None
        if x is None or x.empty:
            for k in out:
                out[k].append(np.nan)
            continue
        last = x.iloc[-1]
        l5 = x.tail(5)
        l3 = x.tail(3)
        out["roe"].append(last["roe"])
        out["roe5"].append(l5["roe"].mean() if l5["roe"].notna().sum() >= 3 else np.nan)
        out["roe5min"].append(l5["roe"].min() if l5["roe"].notna().sum() >= 3 else np.nan)
        bank = bool(last["bank"])
        out["bank_fin"].append(bank)
        sp, so, sf, sd = l3["pat"].sum(), l3["ocf"].sum(), l3["fcfe"].sum(), l3["cdiv"].sum()
        out["ocf_pat"].append(so / sp if (not bank and sp > 0 and l3["ocf"].notna().all()) else np.nan)
        out["fcf_div"].append(sf / sd if (not bank and sd > 0 and l3["fcfe"].notna().all()) else np.nan)
        out["de_ib"].append(last["ib"] / last["eq"] if (not bank and last["eq"] > 0 and not np.isnan(last["ib"])) else np.nan)
        bv = last["bvps"] * factor(sev, s, last["avail"], d) if last["bvps"] and last["bvps"] > 0 else np.nan
        out["pb"].append(c / bv if bv and bv > 0 else np.nan)
    return pd.DataFrame(out, index=p.index)


def macro_features(p: pd.DataFrame) -> pd.DataFrame:
    pol = pd.DataFrame(POLICY, columns=["d", "r"])
    pol["chg"] = pol["r"].diff()
    chg = pol[pol["chg"].fillna(0) != 0]
    cyc, last_move = [], []
    for d in p["date"]:
        x = chg[chg["d"] <= d]
        if x.empty:
            cyc.append("hold")
            last_move.append(np.nan)
            continue
        lm = x.iloc[-1]
        months = (pd.Timestamp(d) - pd.Timestamp(lm["d"])).days / 30.4
        cyc.append(("cutting" if lm["chg"] < 0 else "hiking") if months <= 12 else "hold")
        last_move.append(lm["chg"])
    # hindsight only (explains, never used to choose): policy rate 12 months later minus now
    fut = [pol["r"].values[np.searchsorted(pol["d"].values, (pd.Timestamp(d) + pd.Timedelta(days=365)).strftime("%Y-%m-%d"), side="right") - 1]
           for d in p["date"]]
    k = index_series(datetime(2026, 12, 14))
    k.index = pd.to_datetime(k.index)
    km = k.resample("ME").last()
    ma10 = km.rolling(10).mean()
    tr = (km > ma10).rename("kse_up")
    p_me = pd.to_datetime(p["date"]).dt.to_period("M")
    kse_up = p_me.map({kk.to_period("M"): v for kk, v in tr.items()})
    return pd.DataFrame({"cycle": cyc, "last_move": last_move, "policy_12m_later": fut, "kse_up": kse_up.values}, index=p.index)


# ------------------------------------------------------------------------------------------------ reporting
def fm_t(g: pd.DataFrame, mask_a: pd.Series, mask_b: pd.Series, col: str = "f252", overlap: int = 12) -> tuple[float, float, int]:
    """Monthly mean of group A minus group B, t with the month count divided by the overlap (12 for 252 sessions)."""
    m = g.assign(a=mask_a, b=mask_b).dropna(subset=[col])
    d = []
    for _, x in m.groupby(m["date"].str[:7]):
        a, b = x[x["a"]][col], x[x["b"]][col]
        if len(a) and len(b):
            d.append(a.mean() - b.mean())
    d = np.array(d)
    if len(d) < 12:
        return np.nan, np.nan, len(d)
    return d.mean(), d.mean() / (d.std(ddof=1) / np.sqrt(len(d) / overlap)), len(d)


def tab(g: pd.DataFrame, lab: str, groups: list[tuple[str, pd.Series]]) -> None:
    print(f"\n  {lab}")
    print(f"   {'group':34s} {'rows':>5s} {'stocks':>6s} {'63d':>6s} {'252d':>7s} {'median':>7s} {'beat':>5s} "
          f"{'2011-18':>8s} {'2019-26':>8s} {'years+':>7s}")
    for name, mask in groups:
        x = g[mask.fillna(False).astype(bool)]
        s = x["f252"].dropna()
        if len(s) < 15:
            print(f"   {name:34s} {len(x):5d}  (too few)")
            continue
        e = x[x["date"] < "2019"]["f252"].dropna()
        l_ = x[x["date"] >= "2019"]["f252"].dropna()
        yrs = x.dropna(subset=["f252"]).groupby(x["date"].str[:4])["f252"].mean()
        print(f"   {name:34s} {len(x):5d} {x['sym'].nunique():6d} {x['f63'].mean()*100:+6.1f} {s.mean()*100:+7.1f} "
              f"{s.median()*100:+7.1f} {(s > 0).mean()*100:5.0f} "
              f"{(e.mean()*100 if len(e) >= 10 else np.nan):+8.1f} {(l_.mean()*100 if len(l_) >= 10 else np.nan):+8.1f} "
              f"{(yrs > 0).sum():>3d}/{len(yrs):<3d}")
    if len(groups) >= 2:
        a, b = groups[0][1].fillna(False).astype(bool), groups[-1][1].fillna(False).astype(bool)
        dm, t, n = fm_t(g, a, b)
        if not np.isnan(dm):
            print(f"   first minus last group, month by month: {dm*100:+.1f} points a year, t {t:+.2f} (overlap-adjusted, {n} months)")


def announcement_events(h: pd.DataFrame, sev: dict) -> None:
    print("\n=== 9. Dividend announcements: raise / cut / omission / resumption vs the same period last year ===")
    res = pd.read_csv(ROOT / "data/results.csv.gz").dropna(subset=["yy"])
    res = res[res["kind"].isin(["1Q", "HY", "3Q", "FY", "CY"])].copy()
    res["yy"] = res["yy"].astype(int)
    res["div"] = res["div"].fillna(0)
    key = {(s, k, y): (dv, d, b, e) for s, k, y, dv, d, b, e in zip(res["sym"], res["kind"], res["yy"], res["div"], res["date"],
                                                                     res["bonus"].fillna(0), res["eps_cum"])}
    idx = {s: (g["date"].values, g.index.values) for s, g in h.groupby("sym")}
    ex_, liq = h["ex"].values, h["liq"].values
    rows = []
    for (s, k, y), (dv, d, b, e) in key.items():
        prev = key.get((s, k, y - 1))
        if prev is None or s not in idx or b > 0 or prev[2] > 0:
            continue
        if factor(sev, s, prev[1], d) < 0.99:       # shares changed in between: % of face value not comparable
            continue
        dp = prev[0]
        if dp > 0 and dv == 0:
            cls = "omitted"
        elif dp == 0 and dv > 0:
            cls = "resumed / first"
        elif dp > 0 and dv >= 1.1 * dp:
            cls = "raised 10%+"
        elif dp > 0 and dv <= 0.9 * dp:
            cls = "cut 10%+"
        elif dp > 0:
            cls = "same"
        else:
            continue
        dates, ix = idx[s]
        j = np.searchsorted(dates, d)
        if j + 61 >= len(ix) or not liq[ix[j]]:
            continue
        r0 = ix[j]
        e_prev = prev[3]
        eg = (e - e_prev) / abs(e_prev) if (pd.notna(e) and pd.notna(e_prev) and e_prev != 0) else np.nan
        rows.append(dict(sym=s, date=d, cls=cls, react=study.cum(ex_[r0:r0 + 2]), d20=study.cum(ex_[r0 + 2:r0 + 22]),
                         d60=study.cum(ex_[r0 + 2:r0 + 62]), eps_g=eg))
    t = pd.DataFrame(rows)
    t["eclass"] = np.where(t["eps_g"] >= 0.2, "profit up 20%+", np.where(t["eps_g"] <= -0.2, "profit down 20%+", "profit flat"))
    print("  excess vs the liquid market. react = announcement day + next day; drift from the close of the day after")
    for c in ("raised 10%+", "same", "cut 10%+", "omitted", "resumed / first"):
        x = t[t["cls"] == c]
        print(f"   {c:16s} react {study.summ(x['react'])}")
        print(f"   {'':16s} 20d   {study.summ(x['d20'])}")
        print(f"   {'':16s} 60d   {study.summ(x['d60'])}")
    print("  dividend decision inside the same profit change (60 sessions after):")
    for ec in ("profit up 20%+", "profit flat", "profit down 20%+"):
        line = f"   {ec:17s}"
        for c in ("raised 10%+", "same", "cut 10%+", "omitted"):
            x = t[(t["eclass"] == ec) & (t["cls"] == c)]["d60"].dropna()
            line += f" | {c} {x.mean()*100:+5.1f}% (n {len(x)})" if len(x) >= 10 else f" | {c} n {len(x)}"
        print(line)
    for lo, hi in (("2011", "2018"), ("2019", "2026")):
        x = t[(t["date"] >= lo) & (t["date"] <= hi + "-12-31")]
        print(f"   {lo}-{hi}: raised 60d {x[x['cls']=='raised 10%+']['d60'].mean()*100:+.1f}%  cut 60d "
              f"{x[x['cls']=='cut 10%+']['d60'].mean()*100:+.1f}%  omitted 60d {x[x['cls']=='omitted']['d60'].mean()*100:+.1f}%")


def dividend_month(h: pd.DataFrame, ev: pd.DataFrame) -> None:
    print("\n=== 10. Dividend-month premium: months a stock is expected to pay (paid in the same month last year) ===")
    x = h[["sym", "date", "tr", "mkt", "liq"]].copy()
    x["m"] = x["date"].str[:7]
    x["g"] = 1 + x["tr"].fillna(0)
    x["gm"] = 1 + x["mkt"]
    mo = x.groupby(["sym", "m"]).agg(r=("g", "prod"), liq=("liq", "first"))
    mk = x.drop_duplicates("date").groupby("m")["gm"].prod()
    mo = mo.reset_index()
    mo["ex"] = mo["r"] - mo["m"].map(mk)
    paid = set(zip(ev["sym"], ev["date"].str[:7]))
    mo["mp"] = pd.PeriodIndex(mo["m"], freq="M")
    mo["exp"] = [(s, str(p_ - 12)) in paid for s, p_ in zip(mo["sym"], mo["mp"])]
    payers = {s for s, _ in paid}
    z = mo[mo["liq"] & mo["sym"].isin(payers) & (mo["m"] >= "2011-06")]
    d = []
    for m, g in z.groupby("m"):
        a, b = g[g["exp"]]["ex"], g[~g["exp"]]["ex"]
        if len(a) >= 3 and len(b) >= 3:
            d.append(a.mean() - b.mean())
    d = np.array(d)
    print(f"   expected-dividend months minus other months: {d.mean()*100:+.2f}% a month, t {d.mean()/(d.std(ddof=1)/np.sqrt(len(d))):+.2f}, "
          f"{len(d)} months, positive {(d > 0).mean()*100:.0f}%")
    for lo, hi in (("2011", "2018"), ("2019", "2026")):
        dd = np.array([v for v, m in zip(d, sorted(z["m"].unique())) if lo <= m[:4] <= hi])
        print(f"   {lo}-{hi}: {dd.mean()*100:+.2f}% a month (n {len(dd)})")


def main() -> None:
    h = study.load()
    ev = study.dividends(h)
    sev = share_events(h, ev)
    p = pd.read_csv(HERE / "panel.csv.gz")
    sec = json.load(open(ROOT / "data/history_2010.sectors.json"))
    idx = {(s, d): i for i, (s, d) in enumerate(zip(h["sym"].values, h["date"].values))}
    rows = np.array([idx[(s, d)] for s, d in zip(p["sym"], p["date"])])
    print("building features ...")
    p = pd.concat([p, price_features(h, rows, p), dividend_features(p, ev, sev), earnings_features(p, sev),
                   statement_features(p, sev), macro_features(p)], axis=1)
    p["y_old"] = p["y"]
    p["y"] = p["dps12b"] / p["c"]
    p = p[(p["dps12b"] > 0) & (p["dps_prevb"] > 0)].copy()
    p["raised"] = p["dps12b"] > p["dps_prevb"] * 1.02
    p["gapy"] = p["y"] * 100 - p["policy"]
    p["cover"] = p["ttm"] / p["dps12b"]
    p["ep"] = p["ttm"] / p["c"]
    p["eps_g"] = np.where(p["ttm_prev"] > 0, p["ttm"] / p["ttm_prev"] - 1, np.nan)
    p["sector"] = p["sym"].map(sec)
    p["bank"] = p["sector"] == "COMMERCIAL BANKS"
    p["soe"] = p["sym"].isin(SOE)
    p["mnc"] = p["sym"].isin(MNC)
    p["m"] = p["date"].str[:7]
    p["mkt_y"] = p.groupby("m")["y"].transform("median")
    p["y_rank"] = p.groupby("m")["y"].rank(pct=True)
    p["y_vs_mkt"] = p["y"] / p["mkt_y"]
    p.to_csv(HERE / "panel4.csv.gz", index=False)
    print(f"rows {len(p)}  stocks {p['sym'].nunique()}  yield changed by the bonus check in {(abs(p['y']/p['y_old']-1) > 0.02).mean()*100:.1f}% of rows")
    cov = {k: p[k].notna().mean() for k in ("ttm", "eps_g", "res_yoy", "roe5", "ocf_pat", "fcf_div", "de_ib", "pb", "mom12_1", "vol60")}
    print("coverage:", {k: f"{v*100:.0f}%" for k, v in cov.items()})

    hi = p[p["y"] >= 0.10]
    print("\n=== 1. Baseline (excess total return vs the liquid market, after nothing; next 252 sessions) ===")
    tab(p, "all consistent payers by yield", [("yield 15%+", p["y"] >= 0.15), ("yield 10-15%", (p["y"] >= 0.10) & (p["y"] < 0.15)),
                                              ("yield 6-10%", (p["y"] >= 0.06) & (p["y"] < 0.10)), ("yield < 6%", p["y"] < 0.06)])
    tab(p, "yield rank inside the month (relative, removes the market's level)",
        [("top fifth", p["y_rank"] >= 0.8), ("middle", (p["y_rank"] >= 0.2) & (p["y_rank"] < 0.8)), ("bottom fifth", p["y_rank"] < 0.2)])

    print("\n=== 2. Dividend record (inside yield 10%+) ===")
    tab(hi, "years paid in a row", [("5+ years", hi["streak"] >= 5), ("3-4 years", hi["streak"].between(3, 4)), ("2 years", hi["streak"] <= 2)])
    tab(hi, "dividend vs a year ago", [("raised", hi["raised"]), ("not raised", ~hi["raised"])])
    tab(hi, "3-year dividend growth", [("+30% or more", hi["g3"] >= 0.3), ("0 to +30%", hi["g3"].between(0, 0.3)), ("lower than 3 years ago", hi["g3"] < 0)])
    tab(hi, "a cut of 20%+ in the last 3 years", [("no cut", ~hi["cut3"].astype(bool)), ("cut", hi["cut3"].astype(bool))])
    tab(hi, "payments a year", [("3-4 (quarterly)", hi["n_pay12"] >= 3), ("2", hi["n_pay12"] == 2), ("1", hi["n_pay12"] == 1)])

    print("\n=== 3. Profit (inside yield 10%+) ===")
    tab(hi, "profit covers the dividend (trailing EPS / dividend)", [("2x+", hi["cover"] >= 2), ("1.3-2x", hi["cover"].between(1.3, 2)),
                                                                     ("1-1.3x", hi["cover"].between(1.0, 1.3, inclusive="left")), ("under 1x", hi["cover"] < 1)])
    tab(hi, "trailing EPS vs a year ago", [("up 20%+", hi["eps_g"] >= 0.2), ("-10% to +20%", hi["eps_g"].between(-0.1, 0.2, inclusive="left")),
                                          ("down 10%+", hi["eps_g"] < -0.1)])
    tab(hi, "latest result vs a year earlier", [("up 20%+", hi["res_yoy"] >= 0.2), ("flat", hi["res_yoy"].between(-0.2, 0.2, inclusive="neither")),
                                               ("down 20%+", hi["res_yoy"] <= -0.2)])
    tab(hi, "earnings yield (trailing P/E)", [("P/E under 5", hi["ep"] > 0.2), ("P/E 5-8", hi["ep"].between(0.125, 0.2)), ("P/E above 8", hi["ep"] < 0.125)])

    print("\n=== 4. Statements (inside yield 10%+, Karachi Stocks annual figures) ===")
    tab(hi, "5-year average ROE", [("25%+", hi["roe5"] >= 25), ("15-25%", hi["roe5"].between(15, 25, inclusive="left")), ("under 15%", hi["roe5"] < 15)])
    tab(hi, "worst ROE in 5 years", [("12%+", hi["roe5min"] >= 12), ("under 12%", hi["roe5min"] < 12)])
    tab(hi, "cash from operations vs profit, 3 years (non-banks)", [("0.8x+", hi["ocf_pat"] >= 0.8), ("under 0.8x", hi["ocf_pat"] < 0.8)])
    tab(hi, "free cash flow vs dividends paid, 3 years (non-banks)", [("1x+", hi["fcf_div"] >= 1), ("under 1x", hi["fcf_div"] < 1)])
    tab(hi, "borrowings vs equity (non-banks)", [("under 0.3x", hi["de_ib"] < 0.3), ("0.3-1x", hi["de_ib"].between(0.3, 1)), ("over 1x", hi["de_ib"] > 1)])
    tab(hi, "price to book", [("under 1", hi["pb"] < 1), ("1-2", hi["pb"].between(1, 2)), ("over 2", hi["pb"] > 2)])

    print("\n=== 5. Price (inside yield 10%+) ===")
    tab(hi, "12-1 month momentum", [("top third", hi["mom12_1"] >= hi["mom12_1"].quantile(2 / 3)),
                                    ("middle", hi["mom12_1"].between(hi["mom12_1"].quantile(1 / 3), hi["mom12_1"].quantile(2 / 3), inclusive="left")),
                                    ("bottom third", hi["mom12_1"] < hi["mom12_1"].quantile(1 / 3))])
    tab(hi, "total-return price vs its 200-day average", [("above", hi["above200"] == True), ("below", hi["above200"] == False)])  # noqa: E712
    tab(hi, "fall from the 52-week high", [("within 10%", hi["dd_hi"] > -0.10), ("10-25% down", hi["dd_hi"].between(-0.25, -0.10)), ("25%+ down", hi["dd_hi"] < -0.25)])
    tab(hi, "last month", [("up 5%+", hi["ret1m"] >= 0.05), ("-5% to +5%", hi["ret1m"].between(-0.05, 0.05, inclusive="left")), ("down 5%+", hi["ret1m"] < -0.05)])
    tab(hi, "60-day volatility", [("low third", hi["vol60"] < hi["vol60"].quantile(1 / 3)), ("middle", hi["vol60"].between(hi["vol60"].quantile(1 / 3), hi["vol60"].quantile(2 / 3))),
                                  ("high third", hi["vol60"] > hi["vol60"].quantile(2 / 3))])
    tab(hi, "value traded a day", [("Rs 100m+", hi["adtv"] >= 100e6), ("Rs 30-100m", hi["adtv"].between(30e6, 100e6, inclusive="left")), ("Rs 10-30m", hi["adtv"] < 30e6)])

    print("\n=== 6. Market and rates (inside yield 10%+) ===")
    tab(hi, "SBP cycle at the time (last move within 12 months)", [("cutting", hi["cycle"] == "cutting"), ("hold", hi["cycle"] == "hold"), ("hiking", hi["cycle"] == "hiking")])
    tab(hi, "yield minus the policy rate", [("+3 points or more", hi["gapy"] >= 3), ("-3 to +3", hi["gapy"].between(-3, 3, inclusive="left")), ("below -3", hi["gapy"] < -3)])
    tab(hi, "KSE-100 vs its 10-month average", [("above (up-trend)", hi["kse_up"] == True), ("below", hi["kse_up"] == False)])  # noqa: E712
    tab(hi, "market median payer yield", [("market yield 8%+ (cheap market)", hi["mkt_y"] >= 0.08), ("6-8%", hi["mkt_y"].between(0.06, 0.08, inclusive="left")),
                                          ("under 6% (dear market)", hi["mkt_y"] < 0.06)])
    tab(hi, "HINDSIGHT (not usable): policy rate 12 months later", [("cut 2+ points", hi["policy_12m_later"] - hi["policy"] <= -2),
                                                                    ("within 2 points", (hi["policy_12m_later"] - hi["policy"]).abs() < 2),
                                                                    ("raised 2+ points", hi["policy_12m_later"] - hi["policy"] >= 2)])

    print("\n=== 7. Type (inside yield 10%+) ===")
    tab(hi, "owner", [("state-owned", hi["soe"]), ("multinational subsidiary", hi["mnc"]), ("other private", ~hi["soe"] & ~hi["mnc"])])
    tab(hi, "banks vs the rest", [("banks", hi["bank"]), ("not banks", ~hi["bank"])])
    print("\n   by sector (yield 10%+, sectors with 40+ rows):")
    for s_, g_ in hi.groupby("sector"):
        if len(g_) >= 40:
            v = g_["f252"].dropna()
            e = g_[g_["date"] < "2019"]["f252"].dropna()
            l_ = g_[g_["date"] >= "2019"]["f252"].dropna()
            print(f"   {s_[:34]:34s} rows {len(g_):4d} stocks {g_['sym'].nunique():3d}  252d {v.mean()*100:+6.1f}%  median {v.median()*100:+6.1f}%  "
                  f"2011-18 {e.mean()*100:+6.1f}% 2019-26 {l_.mean()*100:+6.1f}%")

    print("\n=== 8. Does the price come back to the anchor? (yield 8% = 12.5x the dividend, dividend held constant, within 12 months) ===")
    for lab, g_ in (("yield 15%+", p[p["y"] >= 0.15]), ("yield 12-15%", p[p["y"].between(0.12, 0.15, inclusive="left")]),
                    ("yield 10-12%", p[p["y"].between(0.10, 0.12, inclusive="left")]), ("yield 8-10% (already near)", p[p["y"].between(0.08, 0.10, inclusive="left")])):
        x = g_.dropna(subset=["reach252"])
        need = (x["y"] / 0.08 - 1).median()
        rm = x[x["reach252"] == True]  # noqa: E712
        print(f"   {lab:26s} rows {len(x):4d}  reached {x['reach252'].astype(bool).mean()*100:4.0f}%  (median rise needed {need*100:4.0f}%)  "
              f"median months to reach {rm['reach_m'].median():4.1f}  fell 10%+ first {(rm['reach_mae'] <= -0.10).mean()*100:3.0f}%  "
              f"worst fall in the year: median {x['mae252'].median()*100:+4.0f}%, 1 in 4 {x['mae252'].quantile(0.25)*100:+4.0f}%")
    # baseline: any liquid payer rising by the same amount in a year
    x = p.dropna(subset=["f252abs"])
    print(f"   baseline: share of all payer rows whose total return rose 25%+ within the year end: {(x['f252abs'] >= 0.25).mean()*100:.0f}%")
    print("   yield 10%+: reached the anchor, by quality")
    for lab, m in (("profit covers 1.3x+ and EPS not down 10%+", (hi["cover"] >= 1.3) & (hi["eps_g"] >= -0.1)),
                   ("profit cover under 1x or EPS down 10%+", (hi["cover"] < 1) | (hi["eps_g"] < -0.1))):
        x = hi[m].dropna(subset=["reach252"])
        print(f"     {lab:46s} rows {len(x):4d} reached {x['reach252'].astype(bool).mean()*100:3.0f}%  252d excess {x['f252'].mean()*100:+5.1f}%")

    announcement_events(h, sev)
    dividend_month(h, ev)


if __name__ == "__main__":
    main()
