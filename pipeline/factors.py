"""Seven extra inputs of the prediction model v2 (24 Dec 2026, research/model2). ONE function, used by the research
panel and by the live system, so what was tested is what runs. Everything is known at the close of `asof`.

  ivol    volatility of the stock's own moves (market part removed), 60 sessions: calmer is better
  max5    average of its 5 best days in the last 21 sessions: recent spikes tend to fade
  resmom  12-month trend without the last month and without the market part, divided by its bumpiness: steady is better
  rev_sr  last month's return minus its sector's: a stock that ran ahead of its sector tends to give some back
  sec3    the sector's return over 3 months minus all liquid stocks'
  y, y_sr dividend yield (12 months of cash dividends / price), and the same minus the sector's average
"""
from __future__ import annotations

import numpy as np
import pandas as pd

EXTRA = ["ivol", "max5", "resmom", "rev_sr", "sec3", "y", "y_sr"]


def extra(ac: pd.DataFrame, asof, universe: list[str], sectors: dict, dy: pd.Series | None) -> pd.DataFrame:
    """Raw values for `universe`. ac = adjusted closes (dividends included), dates x symbols; sectors = {sym: name};
    dy = dividend yield by symbol (missing = pays none = 0; dy None = unknown = NaN for everyone)."""
    a = ac.loc[:asof].tail(260)
    a = a.loc[:, [s for s in dict.fromkeys(universe) if s in a.columns]]
    tr = a.ffill().pct_change(fill_method=None).where(a.notna()).clip(-0.25, 0.25).iloc[1:]
    mk = tr.mean(axis=1)
    out = pd.DataFrame(index=a.columns)
    n = tr.notna().sum()
    b = tr.apply(lambda x: x.cov(mk)) / mk.var()
    res = tr.sub(np.outer(mk.values, b.values)).where(tr.notna())
    out["ivol"] = res.tail(60).std().where(tr.tail(60).notna().sum() >= 40)
    t21 = tr.tail(21)
    out["max5"] = t21.apply(lambda x: x.nlargest(5).mean()).where(t21.notna().sum() >= 15)
    w = res.iloc[:-21]
    out["resmom"] = (w.sum() / w.std()).where(n >= 170)
    f = a.ffill()
    m1 = f.iloc[-1] / f.iloc[-22] - 1 if len(f) >= 22 else pd.Series(np.nan, index=a.columns)
    m3 = f.iloc[-1] / f.iloc[-64] - 1 if len(f) >= 64 else pd.Series(np.nan, index=a.columns)
    sec = pd.Series({s: sectors.get(s) or "?" for s in a.columns})
    out["rev_sr"] = m1 - m1.groupby(sec).transform("mean")
    x3 = m3.clip(-0.6, 1.5)
    out["sec3"] = x3.groupby(sec).transform("mean") - x3.mean()
    if dy is None:
        out["y"] = np.nan
    else:
        out["y"] = dy.reindex(a.columns).fillna(0.0).clip(0, 0.4)
    out["y_sr"] = out["y"] - out["y"].groupby(sec).transform("mean")
    return out[EXTRA]
