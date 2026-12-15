"""The teacher's method as real money: Rs 500,000, 1 Dec 2023 to 15 Dec 2026, KSE-100 dividend payers (study16).

Teacher's rules: buy a steady payer at 10x its yearly dividend (yield 10%+), sell before the ex-date and buy back the
"bigger than dividend" dip, sell at last year's peak when the dividend was not raised (also at 12.5x / yield 8%, or
when the dividend stops). All money in this one strategy (max 20% a stock, rest T-bills), whole shares, 0.25% a side,
15% tax on dividends, 15% capital gains tax each year (simulator from study15).
Compared with the same rules without the swing, our Income engine (with and without the swing) and the two engines.
Run: python research/dividend_swing/study16.py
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
import study14  # noqa: E402
import study15  # noqa: E402


def main() -> None:
    h = kse.load()["h"]
    p = pd.read_csv(HERE / "kse_panel11.csv.gz")
    for c in ("v2", "cons", "raised"):
        p[c] = p[c].astype(bool)
    hi = h.assign(hi250=h.groupby("sym")["adj_c"].transform(lambda x: x.rolling(250, min_periods=200).max()))
    me = hi.groupby(["sym", "m"]).tail(1)[["sym", "m", "adj_c", "hi250"]]
    p = p.merge(me, on=["sym", "m"], how="left")
    p["at_high"] = p["adj_c"] >= 0.98 * p["hi250"]
    p["all_"] = True
    p["sir_buy"] = p["cons"] & (p["y"] >= 0.10)
    p["sir_sell"] = (p["at_high"] & ~p["raised"]) | (p["y"] <= 0.08) | ~p["cons"]
    p["inc_buy"] = p["v2"] & (p["above200"] == 1)
    p["sell"] = (p["y"] <= 0.08) | ~p["cons"]
    mr = h.assign(g=1 + h["tr"].fillna(0)).groupby(["sym", "m"])["g"].prod().sub(1).unstack()
    mr = mr.loc[:, [c for c in mr.columns if "2011-12" <= c <= "2026-12"]]

    def one_engine(buy, sell, weight="eq"):
        lg = []
        study14.run_w(p, mr, buy=buy, sell=sell, weight=weight, log=lg)
        return {m: (w, w) for m, w in lg}          # both halves the same = all money in this strategy

    sir = one_engine("sir_buy", "sir_sell")
    inc = one_engine("inc_buy", "sell", "y")
    two = study15.decisions(p, mr)
    cap = 500_000
    runs = [
        ("A Sir's full method (swing, buy back 1.45x dip)", sir, dict(swing_k=1.45)),
        ("B Sir's method, buy back at 1.0x dip", sir, dict(swing_k=1.0)),
        ("C Sir's method, buy back at 0.89x (avg close drop)", sir, dict(swing_k=0.89)),
        ("D Sir's rules WITHOUT the swing (hold for dividend)", sir, {}),
        ("E Our Income engine (200-day + yield weights)", inc, {}),
        ("F Our Income engine + the swing (1.0x)", inc, dict(swing_k=1.0)),
        ("G Two engines (live system, 5% trim band)", two, dict(band=0.05)),
    ]
    print("=== Rs 500,000, 1 Dec 2023 to 15 Dec 2026, whole shares, 0.25% a side, 15% dividend tax, 15% CGT ===")
    res = {}
    for lab, dec, kw in runs:
        r = study15.simulate(h, dec, "2023-11", **kw)
        res[lab] = r
        v = r["nav"]["nav"]
        yrs = (pd.Timestamp(v.index[-1]) - pd.Timestamp(v.index[0])).days / 365.25
        print(f"   {lab:52s} Rs {r['after_exit_tax']:>11,.0f} after all tax  ({((r['after_exit_tax'] / cap) ** (1 / yrs) - 1) * 100:5.1f}%/yr)"
              f"  worst fall {(v / v.cummax() - 1).min() * 100:6.1f}%  trades {r['trades']:4d}  costs Rs {r['taxes']['costs']:>8,.0f}"
              f"  tax Rs {r['taxes']['div'] + r['taxes']['cgt']:>9,.0f}")
    for lab in ("A Sir's full method (swing, buy back 1.45x dip)", "B Sir's method, buy back at 1.0x dip"):
        sw = pd.DataFrame(res[lab]["swings"])
        if sw.empty:
            continue
        gain = (sw["prev_px"] - sw["back_px"]) / sw["prev_px"] - sw["div"] / sw["prev_px"]
        print(f"   {lab[:30]}: swings {len(sw)}, dip limit filled {sw['lim_hit'].mean() * 100:.0f}%, bought back on average "
              f"{((sw['prev_px'] - sw['back_px']) / sw['div']).mean():.2f}x the dividend below the sale price "
              f"(gain vs keeping the dividend {gain.mean() * 100:+.2f}% a swing before costs and tax)")
    for y in ("2024", "2025", "2026"):
        row = []
        for lab, _, _ in runs:
            v = res[lab]["nav"]["nav"]
            z = v[v.index.str.startswith(y)]
            a = v[v.index < y + "-01-01"]
            a = a.iloc[-1] if len(a) else cap
            row.append(f"{lab[0]} {(z.iloc[-1] / a - 1) * 100:+6.1f}%")
        print(f"   {y}: " + " | ".join(row))
    from datetime import datetime
    idx = study5.index_series(datetime(2026, 12, 16))
    idx.index = [str(i)[:10] for i in idx.index]
    d0 = res[runs[0][0]]["nav"].index[0]
    ii = idx[(idx.index >= d0) & (idx.index <= study15.END_DAY)]
    print(f"   KSE-100 index (price only): Rs {cap * ii.iloc[-1] / ii.iloc[0]:,.0f}")


if __name__ == "__main__":
    main()
