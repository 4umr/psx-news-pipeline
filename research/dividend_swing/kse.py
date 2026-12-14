"""Shared daily data for the KSE-100 study (study7 / study8 / study9).

Builds once and caches to data/kse_cache.pkl (git-ignored):
  daily rows for every stock 2010-2026 with
    tr      total return of the day (study.load: close / PSX reference price)
    F       price factor of later bonus issues / splits (study4.share_events); adj_c = close x F is comparable over time
    dps12   cash dividends of the last 365 days, per share of today's count (bonus adjusted), prev = the 365 days before
    y       dividend yield (dps12 / adj_c), cons (paid in both years), raised (dps12 > 1.02 x prev)
    v2      the dividend model v2 buy condition: cons, y >= 10%, power plants / chemicals only when raised
    tri     total-return index (dividends reinvested)
  membership: KSE-100 PROXY at each month-end = the 100 largest by market value (adj_c x today's share count from
    state/meta.json) among stocks trading Rs 1m+ a day; it applies to the next month's sessions. Point in time except
    for rights issues / buy-backs (share counts are today's, scaled back by bonus factors). Also today's real members.
  daily universe returns: equal weight (uni_ew) and market-value weight (uni_cw) of the month's proxy members.
"""
from __future__ import annotations

import json
import pickle
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))
import study  # noqa: E402
import study4  # noqa: E402

CACHE = ROOT / "data/kse_cache.pkl"
TRAP = {"POWER GENERATION & DISTRIBUTION", "CHEMICAL"}
KSE100_NOW = ['ABL', 'ABOT', 'AGP', 'AHCL', 'AICL', 'AIRLINK', 'AKBL', 'APL', 'ATLH', 'ATRL', 'BAFL', 'BAHL', 'BML', 'BNWM',
              'BOP', 'BWCL', 'CHCC', 'CNERGY', 'COLG', 'CPHL', 'DCR', 'DGKC', 'EFERT', 'ENGROH', 'FABL', 'FATIMA', 'FCCL', 'FFC',
              'FFL', 'FHAM', 'GADT', 'GAL', 'GHGL', 'GHNI', 'GLAXO', 'HALEON', 'HBL', 'HCAR', 'HGFA', 'HINOON', 'HMB', 'HUBC',
              'IBFL', 'ILP', 'IMAGE', 'INDU', 'INIL', 'ISL', 'JDWS', 'JVDC', 'KAPCO', 'KEL', 'KOHC', 'KTML', 'LCI', 'LUCK',
              'MARI', 'MCB', 'MEBL', 'MLCF', 'MTL', 'MUREB', 'NATF', 'NBP', 'NCPL', 'NESTLE', 'NML', 'NOVENTRA', 'NPL', 'OGDC',
              'PAEL', 'PAKT', 'PGLC', 'PIBTL', 'PIOC', 'PKGS', 'POL', 'POWER', 'PPL', 'PSEL', 'PSO', 'PSX', 'PTC', 'SAZEW',
              'SCBPL', 'SEARL', 'SHFA', 'SNGP', 'SRVI', 'SSGC', 'SSOM', 'SYS', 'TGL', 'THALL', 'THCCL', 'TPLRF1', 'TRG', 'UBL',
              'UPFL', 'YOUW']   # dps.psx.com.pk/indices/KSE100, 14 Dec 2026


def build() -> dict:
    h = study.load()
    ev = study.dividends(h)
    sev = study4.share_events(h, ev)
    sec = json.load(open(ROOT / "data/history_2010.sectors.json"))
    meta = json.load(open(ROOT / "state/meta.json"))
    h["sector"] = h["sym"].map(sec)
    # later bonus / split factor
    fe = np.ones(len(h))
    pos = {(s, d): i for i, (s, d) in enumerate(zip(h["sym"].values, h["date"].values))}
    for s, (dd, ff) in sev.items():
        for d, f in zip(dd, ff):
            i = pos.get((s, d))
            if i is not None:
                fe[i] = f
    h["fe"] = fe
    rc = h.iloc[::-1].groupby("sym")["fe"].cumprod().iloc[::-1]
    h["F"] = rc / h["fe"]                      # product of factors strictly after the row
    h["adj_c"] = h["c"] * h["F"]
    h["adj_o"] = h["o"] * h["F"]
    h["tri"] = h.assign(g=1 + h["tr"].fillna(0)).groupby("sym")["g"].cumprod()
    # dividends in today's share basis on their ex-date rows
    h["div"] = 0.0
    h.loc[ev["row"].values, "div"] = ev["dps"].values * h.loc[ev["row"].values, "F"].values
    h["dt"] = pd.to_datetime(h["date"])
    out = []
    for s, g in h.groupby("sym", sort=False):
        x = g.set_index("dt")["div"]
        d12 = x.rolling("365D").sum()
        d24 = x.rolling("730D").sum()
        out.append(pd.DataFrame({"dps12": d12.values, "prev": (d24 - d12).values}, index=g.index))
    h = h.join(pd.concat(out))
    h["y"] = h["dps12"] / h["adj_c"]
    h["cons"] = (h["dps12"] > 0) & (h["prev"] > 0) & (h["dt"] >= "2011-06-30")
    h["raised"] = h["dps12"] > 1.02 * h["prev"]
    h["v2"] = h["cons"] & (h["y"] >= 0.10) & (~h["sector"].isin(TRAP) | h["raised"])
    h["shares"] = h["sym"].map(lambda s: (meta.get(s) or {}).get("shares") or np.nan)
    h["mcap"] = h["adj_c"] * h["shares"]
    h["m"] = h["date"].str[:7]
    # month-end membership: proxy top 100 by market value among Rs 1m+/day
    me = h.groupby(["sym", "m"]).tail(1)
    me = me[(me["adtv"] >= 1e6) & me["mcap"].notna()]
    mem = me.sort_values("mcap", ascending=False).groupby("m").head(100)[["sym", "m", "mcap"]]
    months = sorted(h["m"].unique())
    nxt = {m: months[i + 1] for i, m in enumerate(months[:-1])}
    mem["applies"] = mem["m"].map(nxt)
    mem = mem.dropna(subset=["applies"])
    key = mem.set_index(["sym", "applies"])["mcap"]
    h["member"] = pd.MultiIndex.from_arrays([h["sym"], h["m"]]).isin(key.index)
    h["w_cap"] = key.reindex(pd.MultiIndex.from_arrays([h["sym"], h["m"]])).values
    u = h[h["member"] & h["tr"].notna()]
    ew = u.groupby("date")["tr"].mean()
    cw = u.assign(x=u["tr"] * u["w_cap"]).groupby("date").apply(lambda g: g["x"].sum() / g["w_cap"].sum())
    h["uni_ew"] = h["date"].map(ew).fillna(0.0)
    h["uni_cw"] = h["date"].map(cw).fillna(0.0)
    h["kse_now"] = h["sym"].isin(KSE100_NOW)
    keep = ["sym", "date", "dt", "m", "o", "h", "l", "c", "v", "adtv", "liq", "tr", "gap", "mkt", "ex", "sector", "F", "adj_c",
            "adj_o", "tri", "div", "dps12", "prev", "y", "cons", "raised", "v2", "mcap", "member", "uni_ew", "uni_cw", "kse_now"]
    data = {"h": h[keep].reset_index(drop=True), "ev": ev, "mem": mem, "sev": sev}
    pickle.dump(data, open(CACHE, "wb"))
    return data


def load() -> dict:
    if CACHE.exists():
        return pickle.load(open(CACHE, "rb"))
    return build()


if __name__ == "__main__":
    d = build()
    h = d["h"]
    print("rows", len(h), "members per month", d["mem"].groupby("m").size().describe().round(1).to_dict())
    print("today's KSE-100 in the last proxy month:", len(set(d["mem"][d["mem"]["m"] == d["mem"]["m"].max()]["sym"]) & set(KSE100_NOW)))


def open_bench(h: pd.DataFrame) -> np.ndarray:
    """Equal-weight members' OPEN-to-close return of each day, aligned to h's rows: the fair day-one yardstick for an
    entry at the open. Members open +0.24% above the previous close on average and then fall -0.15% to the close
    (2011-2026), so a close-to-close yardstick makes every open entry look ~0.24% worse on its first day."""
    m = h["member"] & (h["o"] > 0) & (h["c"] > 0) & (h["gap"] >= 0.997)
    x = (h.loc[m, "c"] / h.loc[m, "o"] - 1).clip(-0.2, 0.2)
    oc = x.groupby(h.loc[m, "date"]).mean()
    return h["date"].map(oc).fillna(h["uni_ew"]).values

