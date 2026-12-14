"""Round 2 of the dividend swing study (needs the files written by study.py: panel.csv.gz, events.csv.gz).

(a) Can the run-up before a dividend be traded WITHOUT hindsight? Every results announcement of a liquid stock that
    paid a cash dividend for the same period a year earlier (so a dividend is expected; this year's may or may not
    come). Buy 5 or 10 sessions before the announcement, sell at the announcement close or on the last day with the
    dividend (ex-date - 1). Baseline: announcements of stocks that paid nothing a year earlier.
(b) The 10x-dividend rule as money: monthly portfolio of consistent payers, buy at yield >= 10% (or 12%), sell at a
    52-week high without a dividend increase or when the yield falls to 8%; at most 20% in one stock (rest cash at the
    policy rate); 0.25% cost a side. Versus the KSE-100, all consistent payers, the liquid market and cash.
(c) Dividend traps: is the high yield covered by profit (trailing 4-quarter EPS / trailing dividend)? How often do
    15%+ yields get cut, and what happens then?
(d) The teacher's short swings in banks: buy 5% under the 20-day average, sell back at the average + 2% or after 20
    sessions, vs random days in the same banks.
"""
from __future__ import annotations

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

SIDE = study.SIDE


def summ(s):
    return study.summ(pd.Series(s))


def pre_announcement(h: pd.DataFrame, ev: pd.DataFrame) -> None:
    res = pd.read_csv(ROOT / "data/results.csv.gz")
    res = res[res["kind"].isin(["1Q", "HY", "3Q", "FY", "CY"]) & res["yy"].notna()].copy()
    res["key"] = res["sym"] + "|" + res["kind"] + "|" + res["yy"].astype(int).astype(str)
    paid = set(res.loc[res["div"] > 0, "key"])
    res["expected"] = [f"{s}|{k}|{int(y) - 1}" in paid for s, k, y in zip(res["sym"], res["kind"], res["yy"])]
    pos = {s: (g["date"].values, g.index.values) for s, g in h.groupby("sym")}
    exd = {s: g["row"].values for s, g in ev.groupby("sym")}
    ex_, liq = h["ex"].values, h["liq"].values
    rows = []
    for r in res.itertuples():
        if r.sym not in pos:
            continue
        d, ix = pos[r.sym]
        k = np.searchsorted(d, r.date)
        if k >= len(ix) or k < 12:
            continue
        a = ix[k]
        if not liq[a - 5]:
            continue
        rec = dict(sym=r.sym, date=r.date, expected=r.expected, declared=bool(r.div > 0), yr=int(r.date[:4]))
        for lead in (5, 10):
            rec[f"in{lead}_ann"] = study.cum(ex_[a - lead + 1:a + 1]) - 2 * SIDE     # bought at close a-lead, sold at ann close
        # last day with the dividend: the first ex-date row within 40 sessions after the announcement
        er = exd.get(r.sym, np.array([]))
        nxt = er[(er > a) & (er <= a + 40)]
        end = nxt[0] - 1 if len(nxt) else min(a + 10, len(h) - 1)
        if h["sym"].values[end] == r.sym:
            rec["in5_cum"] = study.cum(ex_[a - 4:end + 1]) - 2 * SIDE
            rec["ann_cum"] = study.cum(ex_[a + 1:end + 1]) - 2 * SIDE      # bought at the announcement close
        rows.append(rec)
    t = pd.DataFrame(rows)
    print("=== (a) Run-up before results of stocks that paid a dividend for the same period last year (no hindsight) ===")
    for lab, g in (("expected payers", t[t["expected"]]), ("no dividend a year earlier", t[~t["expected"]])):
        print(f" {lab} ({len(g)} announcements)")
        for k, txt in (("in5_ann", "buy 5 sessions before, sell at the announcement close"),
                       ("in10_ann", "buy 10 sessions before, sell at the announcement close"),
                       ("in5_cum", "buy 5 sessions before, sell on the last day with the dividend"),
                       ("ann_cum", "buy at the announcement close, sell on the last day with the dividend")):
            print(f"   {txt:66s}", summ(g[k].dropna()))
    g = t[t["expected"]]
    for lo, hi in (("2011", "2017"), ("2018", "2022"), ("2023", "2026")):
        x = g[(g["date"] >= lo) & (g["date"] <= hi + "-12-31")]
        print(f"   expected payers {lo}-{hi}: 5 before -> announcement {summ(x['in5_ann'])} | -> last cum day {summ(x['in5_cum'].dropna())}")
    sec = json.load(open(ROOT / "data/history_2010.sectors.json"))
    b = g[g["sym"].map(sec) == "COMMERCIAL BANKS"]
    print("   banks, expected payers: 5 before -> ann", summ(b["in5_ann"]), "| -> last cum day", summ(b["in5_cum"].dropna()))


def monthly_returns(h: pd.DataFrame) -> pd.DataFrame:
    x = h[["sym", "date", "tr"]].copy()
    x["m"] = x["date"].str[:7]
    x["g"] = 1 + x["tr"].fillna(0)
    return x.groupby(["sym", "m"])["g"].prod().sub(1).unstack()


def stats(r: pd.Series, label: str) -> str:
    r = r.dropna()
    v = (1 + r).cumprod()
    yrs = len(r) / 12
    cagr = v.iloc[-1] ** (1 / yrs) - 1
    dd = (v / v.cummax() - 1).min()
    vol = r.std() * np.sqrt(12)
    return f"{label:44s} CAGR {cagr*100:6.1f}%  vol {vol*100:5.1f}%  worst fall {dd*100:6.1f}%  Rs 1m -> Rs {v.iloc[-1]:6.1f}m"


def portfolio(p: pd.DataFrame, mr: pd.DataFrame, rule: str, buy_y: float, banks_only: bool, sec: dict,
              cap: float = 0.20) -> tuple[pd.Series, pd.Series]:
    p = p.copy()
    p["m"] = p["date"].str[:7]
    if banks_only:
        p = p[p["sym"].map(sec) == "COMMERCIAL BANKS"]
    months = sorted(mr.columns)
    held: set[str] = set()
    out, n_held = {}, {}
    pol = pd.DataFrame(POLICY, columns=["d", "r"])
    by_m = {m: g.set_index("sym") for m, g in p.groupby("m")}
    w_prev: dict[str, float] = {}
    for i, m in enumerate(months[:-1]):
        nxt = months[i + 1]
        g = by_m.get(m)
        if g is not None:
            for s in list(held):
                if s not in g.index:
                    held.discard(s)
                    continue
                r = g.loc[s]
                if (r["at_high"] and not r["raised"]) or r["y"] <= 0.08:
                    held.discard(s)
            if rule == "all":
                held = set(g.index)
            else:
                for s, r in g.iterrows():
                    if r["y"] >= buy_y:
                        held.add(s)
        names = sorted(held)
        w = {s: min(cap, 1 / len(names)) for s in names} if names else {}
        cash = 1 - sum(w.values())
        rf = pol["r"].values[np.searchsorted(pol["d"].values, nxt + "-01", side="right") - 1] / 100 / 12
        ret = sum(wt * np.nan_to_num(mr.at[s, nxt]) for s, wt in w.items()) + cash * rf
        turn = sum(abs(w.get(s, 0) - w_prev.get(s, 0)) for s in set(w) | set(w_prev))
        out[nxt] = ret - turn * SIDE
        n_held[nxt] = len(names)
        w_prev = w
    return pd.Series(out), pd.Series(n_held)


def money(h: pd.DataFrame, p: pd.DataFrame) -> None:
    print("\n=== (b) The 10x-dividend rule as a portfolio (monthly, 20% cap a stock, cash at the policy rate, costs) ===")
    sec = json.load(open(ROOT / "data/history_2010.sectors.json"))
    mr = monthly_returns(h)
    mr = mr.loc[:, [c for c in mr.columns if "2012-01" <= c <= "2026-11"]]
    # one market value a day (mkt is repeated on every stock's row): the same day must not be compounded twice
    one = h[h["liq"]].drop_duplicates("date")[["date", "mkt"]]
    liq_m = one.assign(m=one["date"].str[:7]).groupby("m")["mkt"].apply(lambda s: np.prod(1 + s) - 1)
    try:
        k = index_series(datetime(2026, 12, 14))
        k.index = pd.to_datetime(k.index)
        kse = k.resample("ME").last().pct_change()
        kse.index = kse.index.strftime("%Y-%m")
    except Exception as e:  # noqa: BLE001
        print("KSE-100 history not available:", e)
        kse = None
    res = {}
    for lab, rule, by, bo in (("Yield >= 10% (his 10x rule)", "y", 0.10, False), ("Yield >= 12%", "y", 0.12, False),
                              ("Banks only, yield >= 10%", "y", 0.10, True), ("All consistent payers (no rule)", "all", 0, False)):
        r, n = portfolio(p, mr, rule, by, bo, sec)
        r = r[r.index >= "2012-02"]
        res[lab] = r
        print(stats(r, lab), f" avg names held {n[n.index >= '2012-02'].mean():.1f}")
    lm = liq_m[(liq_m.index >= "2012-02") & (liq_m.index <= "2026-11")]
    print(stats(lm, "Liquid market, equal weight (total return)"))
    if kse is not None:
        ks = kse[(kse.index >= "2012-02") & (kse.index <= "2026-11")]
        print(stats(ks, "KSE-100 (price only, no dividends)"))
    pol = pd.DataFrame(POLICY, columns=["d", "r"])
    cash = pd.Series({m: pol["r"].values[np.searchsorted(pol["d"].values, m + "-01", side="right") - 1] / 1200 for m in lm.index})
    print(stats(cash, "T-bills (policy rate)"))
    print("\n  by period, CAGR:")
    for lo, hi in (("2012-02", "2018-12"), ("2019-01", "2026-11")):
        line = f"   {lo[:4]}-{hi[:4]}:"
        for lab, r in list(res.items()) + [("liquid mkt", lm)] + ([("KSE-100", ks)] if kse is not None else []):
            x = r[(r.index >= lo) & (r.index <= hi)].dropna()
            line += f"  {lab.split(' (')[0][:22]} {((1 + x).prod() ** (12 / len(x)) - 1) * 100:5.1f}%"
        print(line)
    print("\n  calendar years:")
    yrs = sorted({m[:4] for m in lm.index})
    for y in yrs:
        line = f"   {y}:"
        for lab, r in list(res.items())[:3] + ([("KSE-100", ks)] if kse is not None else []):
            x = r[r.index.str.startswith(y)].dropna()
            line += f"  {lab.split(',')[0].split(' (')[0][:18]:18s} {((1 + x).prod() - 1) * 100:6.1f}%"
        print(line)


def traps(p: pd.DataFrame) -> None:
    print("\n=== (c) Dividend traps: is the dividend covered by profit? ===")
    res = pd.read_csv(ROOT / "data/results.csv.gz").sort_values("date")
    eps = {s: g[["date", "eps_q"]].dropna() for s, g in res.groupby("sym")}
    cov = []
    for s, d, dps in zip(p["sym"], p["date"], p["dps12"]):
        g = eps.get(s)
        if g is None:
            cov.append(np.nan)
            continue
        q = g[g["date"] <= d].tail(4)
        cov.append(q["eps_q"].sum() / dps if len(q) == 4 else np.nan)
    p = p.copy()
    p["cover"] = cov
    hi = p[p["y"] >= 0.10]
    for lab, g in (("yield 10%+, profit covers the dividend 1.2x+", hi[hi["cover"] >= 1.2]),
                   ("yield 10%+, covered 0.9-1.2x", hi[(hi["cover"] >= 0.9) & (hi["cover"] < 1.2)]),
                   ("yield 10%+, NOT covered (< 0.9x)", hi[hi["cover"] < 0.9])):
        early = g[g["date"] < "2019"]["f252"].dropna()
        late = g[g["date"] >= "2019"]["f252"].dropna()
        print(f"  {lab:46s} 252d", summ(g["f252"].dropna()), f"| 2011-18 {early.mean()*100:+.1f}% (n {len(early)}) 2019-26 {late.mean()*100:+.1f}% (n {len(late)})")
    # cuts: dividend a year later vs now (from the panel itself)
    p = p.sort_values(["sym", "date"])
    p["dps_next"] = p.groupby("sym")["dps12"].shift(-12)
    z = p[(p["y"] >= 0.15) & p["dps_next"].notna()]
    cut = z["dps_next"] < 0.8 * z["dps12"]
    print(f"  yield 15%+: dividend cut by 20%+ within a year in {cut.mean()*100:.0f}% of cases (n {len(z)});"
          f" 252d excess when cut {z[cut]['f252'].mean()*100:+.1f}%, when kept {z[~cut]['f252'].mean()*100:+.1f}%")
    z = p[(p["y"] >= 0.10) & (p["y"] < 0.15) & p["dps_next"].notna()]
    cut = z["dps_next"] < 0.8 * z["dps12"]
    print(f"  yield 10-15%: cut in {cut.mean()*100:.0f}% (n {len(z)}); 252d when cut {z[cut]['f252'].mean()*100:+.1f}%, kept {z[~cut]['f252'].mean()*100:+.1f}%")
    p.to_csv(HERE / "panel2.csv.gz", index=False)


def bank_swings(h: pd.DataFrame) -> None:
    print("\n=== (d) Short swings in banks: buy 5% under the 20-day average, sell at the average + 2% or after 20 sessions ===")
    sec = json.load(open(ROOT / "data/history_2010.sectors.json"))
    b = h[h["sym"].map(sec) == "COMMERCIAL BANKS"].copy()
    trades, rand = [], []
    rng = np.random.default_rng(7)
    for s, g in b.groupby("sym"):
        g = g.reset_index()
        sma = g["c"].rolling(20).mean()
        i = 25
        while i < len(g) - 21:
            if g.at[i, "liq"] and g.at[i, "c"] <= 0.95 * sma[i]:
                j = i + 1
                while j < min(i + 21, len(g) - 1) and g.at[j, "c"] < 1.02 * sma[j]:
                    j += 1
                trades.append(dict(sym=s, d=g.at[i, "date"], n=j - i, ret=study.cum(g["ex"].values[i + 1:j + 1]) - 2 * SIDE))
                k = int(rng.integers(25, len(g) - 21))
                if g.at[k, "liq"]:
                    rand.append(study.cum(g["ex"].values[k + 1:k + 1 + (j - i)]) - 2 * SIDE)
                i = j + 1
            else:
                i += 1
    t = pd.DataFrame(trades)
    print("  dip trades in banks       ", summ(t["ret"]), f" avg {t['n'].mean():.1f} sessions")
    print("  random entries, same holds", summ(pd.Series(rand)))
    for lo, hi in (("2011", "2018"), ("2019", "2026")):
        x = t[(t["d"] >= lo) & (t["d"] <= hi + "-12-31")]
        print(f"   {lo}-{hi}:", summ(x["ret"]))


def main() -> None:
    h = study.load()
    ev = study.dividends(h)
    pre_announcement(h, ev)
    p = pd.read_csv(HERE / "panel.csv.gz")
    money(h, p)
    traps(p)
    bank_swings(h)


if __name__ == "__main__":
    main()
