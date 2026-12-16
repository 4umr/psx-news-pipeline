"""The teacher's dividend CYCLE, tested trade by trade (study18).

His rule (owner, 15 Dec 2026): in solid dividend payers (banks like BOP, BAFL, UBL) buy after the ex-date drop
("bigger than the dividend"), sell when the price comes back to where it was before the dividend (his "value it
always returns to"), ideally before the next ex-date; if it does not come back, hold, collect the next dividend and
sell at the next chance.

Every cash ex-date 2012-2026 of liquid KSE-100 members (point in time). Prices split/bonus-adjusted (c x F).
Entry: A = ex-date close, B = limit at pre-ex close - 1.45 x dividend (fill if the day's low reaches it; the dip size
the earlier study found at the intraday low), C = buy 5 sessions after the ex-date (the "dip settles" idea).
Exit: first session whose high reaches the pre-ex close (sold there, or at the open if it opens above), dividends
received meanwhile count (15% tax), 0.25% cost a side; no recovery within MAX sessions = sold at the close then.
Yardsticks over the SAME days: the same stock held (total return), the KSE-100 members equal-weight.
Run: python research/dividend_swing/study18.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
sys.path.insert(0, str(HERE))
import kse  # noqa: E402

SIDE, WHT, MAX = 0.0025, 0.15, 500
BANKS = {"BOP", "BAFL", "UBL", "MCB", "HBL", "NBP", "ABL", "BAHL", "MEBL", "AKBL", "FABL", "HMB", "JSBL", "SNBL", "BIPL", "SCBPL"}


def main() -> None:
    h = kse.load()["h"].sort_values(["sym", "date"]).reset_index(drop=True)
    h = h[h["date"] >= "2011-06-01"]
    mk = h[h["member"].astype(bool)].groupby("date")["tr"].mean()          # members equal weight, daily
    mk_cum = (1 + mk.fillna(0)).cumprod()
    rows = []
    for s, g in h.groupby("sym", sort=False):
        g = g.reset_index(drop=True)
        a_c, a_h, a_l, a_o = (g[k].to_numpy(float) * g["F"].to_numpy(float) for k in ("c", "h", "l", "o"))
        dv = g["div"].to_numpy(float)
        tri = g["tri"].to_numpy(float)
        dates = g["date"].to_numpy()
        ok = g["member"].astype(bool).to_numpy() & g["liq"].astype(bool).to_numpy() & g["cons"].astype(bool).to_numpy()
        exs = np.where(dv > 0)[0]
        for t in exs:
            if t < 1 or not ok[t] or dates[t] < "2012-01-01" or np.isnan(a_c[t - 1]):
                continue
            pre, d0 = a_c[t - 1], dv[t]
            nxt = exs[exs > t]
            nxt = int(nxt[0]) if len(nxt) else None
            for kind in ("A", "B", "C"):
                if kind == "A":
                    e_i, e_px = t, a_c[t]
                elif kind == "B":
                    lim = pre - 1.45 * d0
                    if a_l[t] > lim:
                        continue
                    e_i, e_px = t, min(lim, a_o[t])
                else:
                    e_i = t + 5
                    if e_i >= len(g):
                        continue
                    e_px = a_c[e_i]
                if e_px >= pre:                          # no drop: nothing to win back
                    continue
                cash_div, x_i, x_px = 0.0, None, None
                for k in range(e_i + 1, min(len(g), e_i + 1 + MAX)):
                    if dv[k] > 0:
                        cash_div += dv[k] * (1 - WHT)
                    if a_h[k] >= pre:
                        x_i, x_px = k, max(pre, a_o[k]) if a_o[k] >= pre else pre
                        break
                done = x_i is not None
                if not done:
                    x_i = min(len(g) - 1, e_i + MAX)
                    x_px = a_c[x_i]
                    if x_i == len(g) - 1 and x_i - e_i < MAX:
                        continue                            # still open today: not scored
                ret = (x_px * (1 - SIDE) + cash_div) / (e_px * (1 + SIDE)) - 1
                held = tri[x_i] / tri[e_i] - 1               # the same stock held the same days (close to close)
                d_in, d_out = dates[e_i], dates[x_i]
                mret = mk_cum.get(d_out, np.nan) / mk_cum.get(d_in, np.nan) - 1
                rows.append({"sym": s, "bank": s in BANKS, "kind": kind, "ex": dates[t], "days": int(x_i - e_i),
                             "won_back": done, "before_next": bool(done and (nxt is None or x_i < nxt)),
                             "drop_x_div": (pre - a_c[t]) / d0, "ret": ret, "held": held, "mkt": mret,
                             "y": g["y"].iloc[t], "year": dates[t][:4]})
    r = pd.DataFrame(rows)
    r.to_csv(HERE / "study18_trades.csv.gz", index=False)
    print(f"Ex-dates of liquid KSE-100 payers 2012-2026: {r[r.kind == 'A'].shape[0]} (drop at the ex-date close = "
          f"{r[r.kind == 'A']['drop_x_div'].median():.2f}x the dividend, median)")
    for grp, sub in (("ALL payers", r), ("BANKS", r[r.bank]), ("yield 10%+", r[r.y >= 0.10])):
        print(f"\n=== {grp} ===")
        for kind, lab in (("A", "buy at the ex-date close"), ("B", "buy at a 1.45x-dividend dip (limit)"),
                          ("C", "buy 5 sessions after the ex-date")):
            x = sub[sub.kind == kind]
            if x.empty:
                continue
            yrs = x["days"].sum() / 248
            print(f"  {lab:38s} n {len(x):4d} | back to the pre-dividend price {x.won_back.mean() * 100:4.0f}%"
                  f" (before the next ex-date {x.before_next.mean() * 100:3.0f}%), median {x.loc[x.won_back, 'days'].median():4.0f} sessions"
                  f" | avg trade {x.ret.mean() * 100:+5.1f}% (median {x.ret.median() * 100:+5.1f}%), worst tenth {x.ret.quantile(.1) * 100:+5.1f}%"
                  f" | same stock held {x.held.mean() * 100:+5.1f}%, KSE-100 members {x.mkt.mean() * 100:+5.1f}%"
                  f" | per year in the trade {(x.ret.sum() / yrs) * 100:5.1f}% vs held {(x.held.sum() / yrs) * 100:5.1f}%")
            st = x[~x.won_back]
            if len(st):
                print(f"      stuck {MAX} sessions: {len(st)} trades, avg {st.ret.mean() * 100:+.1f}%")
    a = r[(r.kind == "A") & r.bank]
    print("\nBanks, buy at the ex-date close, by year: " + ", ".join(
        f"{y} {g.ret.mean() * 100:+.1f}%/{g.held.mean() * 100:+.1f}%" for y, g in a.groupby("year")))
    for s in ("BAFL", "BOP", "UBL", "MCB", "HBL", "NBP", "BAHL", "MEBL"):
        x = r[(r.sym == s) & (r.kind == "A")]
        if len(x):
            print(f"  {s:5s} n {len(x):2d} back {x.won_back.mean() * 100:3.0f}%  median {x.loc[x.won_back, 'days'].median():4.0f} sessions"
                  f"  avg {x.ret.mean() * 100:+5.1f}%  held same days {x.held.mean() * 100:+5.1f}%")


if __name__ == "__main__":
    main()
