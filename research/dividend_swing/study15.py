"""The two-engine portfolio run as REAL MONEY: Rs 500,000 from the 1 Dec 2023 open to the 15 Dec 2026 close (study15).

Same decisions as the live system (study14 / engines.py): Income = dividend v2 above its 200-day average, yield-weighted,
max 20% of the half, sold at yield 8% / dividend stop / out of the index; Growth = prediction model (walk-forward
scores) top 10, kept while top 20. Decided at each month-end close, traded at the next session's OPEN, both halves
back to 50 / 50 at every trade.
Money details the study numbers ignore ("blind spots"), each switchable:
  whole shares (or blocks of N), broker + CVT + slippage per side, 15% tax withheld on cash dividends, 15% capital gains
  tax on each year's net realised gain (paid at year end, losses offset within the year), idle cash at the policy rate.
Scenarios: ideal (fractional, 0.25%, no tax), realistic, worse costs, a day late, 100-share blocks, bigger capital,
other start dates; yardsticks: KSE-100 index (price, scstrade), KSE-100 proxy with dividends, T-bills.
Run: python research/dividend_swing/study15.py
"""
from __future__ import annotations

import math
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

END_DAY = "2026-12-15"


def decisions(p: pd.DataFrame, mr: pd.DataFrame) -> dict[str, tuple[dict, dict]]:
    li, lg = [], []
    study14.run_w(p, mr, buy="inc_buy", sell="sell", weight="y", log=li)
    q = p[p["pred"].notna()]
    study5.run(q, mr, buy="all_", sell="all_", score="pred", log=lg)
    gro = dict(lg)
    return {m: (w, gro.get(m, {})) for m, w in li}


def simulate(h: pd.DataFrame, dec: dict, start_m: str, cap: float = 500_000, side: float = 0.0025, frac: bool = False,
             lot: int = 1, wht: float = 0.15, cgt: float = 0.15, delay: int = 0, end: str = END_DAY, band: float = 0.0, swing_k: float | None = None) -> dict:
    """start_m = the month whose month-end close makes the first decision (trade at the next open)."""
    months = sorted(m for m in dec if m >= start_m)
    days = sorted(h.loc[(h["date"] > start_m + "-31") & (h["date"] <= end), "date"].unique())
    syms = sorted({s for m in months for half in dec[m] for s in half})
    x = h[h["sym"].isin(syms) & (h["date"].isin(days))]
    O = x.pivot(index="date", columns="sym", values="o").reindex(days)
    C = x.pivot(index="date", columns="sym", values="c").reindex(days)
    F = x.pivot(index="date", columns="sym", values="F").reindex(days)
    D = x.pivot(index="date", columns="sym", values="div").reindex(days).fillna(0.0)
    L = x.pivot(index="date", columns="sym", values="l").reindex(days)
    nxt_day = {a: b for a, b in zip(days[:-1], days[1:])}
    prv_day = {b: a for a, b in zip(days[:-1], days[1:])}
    parked: dict[str, float] = {}           # swing: rupees from a sale the day before the ex-date
    swings = []
    # trade day for each decision month: the first session of the next month (+ delay sessions)
    trade_on = {}
    for m in months:
        nxt = [d for d in days if d[:7] > m]
        if len(nxt) > delay:
            trade_on[nxt[delay]] = m
    units: dict[str, float] = {}           # in today's share basis (raw shares = units x F)
    cost_basis: dict[str, float] = {}       # rupees paid for the units held
    cash = cap
    realised = {}                           # year -> net realised gain
    taxes = {"div": 0.0, "cgt": 0.0, "costs": 0.0}
    divs_net = 0.0
    nav_hist, trades = [], 0
    prev_year = days[0][:4]
    for d in days:
        if d[:4] != prev_year:              # capital gains tax for the year just ended
            g = realised.get(prev_year, 0.0)
            if g > 0 and cgt:
                cash -= g * cgt
                taxes["cgt"] += g * cgt
            prev_year = d[:4]
        cash *= (1 + study5.rf_month(d[:7])) ** (1 / 21)
        for s, u in list(units.items()):    # cash dividends (ex-date), tax withheld; before the swing buy-back (bought on the ex-date = no dividend)
            dv = D.at[d, s] if s in D.columns else 0.0
            if dv > 0 and u > 0:
                gross = u * dv
                cash += gross * (1 - wht)
                taxes["div"] += gross * wht
                divs_net += gross * (1 - wht)
        for s, val in list(parked.items()):  # swing: buy back on the ex-date dip (limit k x dividend below)
            parked.pop(s)
            if pd.isna(C.at[d, s]):
                cash += val
                continue
            f = F.at[d, s]
            pd_ = prv_day.get(d)
            lim = C.at[pd_, s] * F.at[pd_, s] - swing_k * D.at[d, s]
            o_u, l_u, c_u = O.at[d, s] * f, L.at[d, s] * f, C.at[d, s] * f
            fill = o_u if o_u <= lim else (lim if l_u <= lim else c_u)
            raw_px = fill / f
            raw = math.floor(val / (1 + side) / raw_px / lot) * lot if not frac else val / (1 + side) / raw_px
            du = raw / f
            spent = du * fill * (1 + side)
            cash += val - spent
            taxes["costs"] += du * fill * side
            cost_basis[s] = cost_basis.get(s, 0.0) + spent
            units[s] = units.get(s, 0.0) + du
            trades += 1
            swings.append({"sym": s, "d": d, "sold": val, "back_px": fill, "lim_hit": fill <= lim + 1e-9,
                           "close_px": c_u, "prev_px": C.at[pd_, s] * F.at[pd_, s], "div": D.at[d, s]})
        if d in trade_on:
            inc_w, gro_w = dec[trade_on[d]]
            target = {}
            for w in (inc_w, gro_w):
                for s, v in w.items():
                    target[s] = target.get(s, 0.0) + 0.5 * v
            px_open = {s: O.at[d, s] * F.at[d, s] for s in O.columns if pd.notna(O.at[d, s]) and O.at[d, s] > 0}
            nav = cash + sum(u * px_open.get(s, C.loc[:d, s].dropna().iloc[-1] * F.loc[:d, s].dropna().iloc[-1]
                                             if C.loc[:d, s].notna().any() else 0) for s, u in units.items())
            # sells first
            for s in sorted(set(units) | set(target)):
                if s not in px_open:
                    continue                            # suspended / no open: hold as is
                pu = px_open[s]                         # price per unit (today's basis)
                raw_px = O.at[d, s]
                want_val = target.get(s, 0.0) * nav
                if frac:
                    want_u = want_val / pu
                else:
                    raw = math.floor(want_val / raw_px / lot) * lot
                    want_u = raw / F.at[d, s]
                have = units.get(s, 0.0)
                du = want_u - have
                if band and want_u > 0 and abs(du) * pu < band * nav:
                    continue                             # small top-up / trim skipped (fewer trades, less tax)
                if du < -1e-9:                           # sell
                    val = -du * pu
                    avg = cost_basis.get(s, 0.0) / have if have else 0.0
                    gain = val * (1 - side) - avg * (-du)
                    realised[d[:4]] = realised.get(d[:4], 0.0) + gain
                    cash += val * (1 - side)
                    taxes["costs"] += val * side
                    cost_basis[s] = cost_basis.get(s, 0.0) - avg * (-du)
                    units[s] = want_u
                    trades += 1
            for s in sorted(target):
                if s not in px_open:
                    continue
                pu = px_open[s]
                raw_px = O.at[d, s]
                want_val = target[s] * nav
                if frac:
                    want_u = want_val / pu
                else:
                    raw = math.floor(want_val / raw_px / lot) * lot
                    want_u = raw / F.at[d, s]
                du = want_u - units.get(s, 0.0)
                if band and units.get(s, 0.0) > 0 and du * pu < band * nav:
                    continue
                if du > 1e-9:
                    val = du * pu
                    if val * (1 + side) > cash:          # not enough cash after rounding: buy what fits
                        du = math.floor(cash / (1 + side) / raw_px / lot) * lot / F.at[d, s] if not frac else cash / (1 + side) / pu
                        val = du * pu
                    if du <= 0:
                        continue
                    cash -= val * (1 + side)
                    taxes["costs"] += val * side
                    cost_basis[s] = cost_basis.get(s, 0.0) + val * (1 + side)
                    units[s] = units.get(s, 0.0) + du
                    trades += 1
            units = {s: u for s, u in units.items() if u > 1e-9}
        nd = nxt_day.get(d)
        if swing_k is not None and nd:      # swing: sell at today's close when tomorrow is an ex-date
            for s in [s for s, u in units.items() if u > 0 and s in D.columns and D.at[nd, s] > 0 and pd.notna(C.at[d, s])]:
                u = units.pop(s)
                pu = C.at[d, s] * F.at[d, s]
                val = u * pu
                avg = cost_basis.pop(s, 0.0)
                realised[d[:4]] = realised.get(d[:4], 0.0) + val * (1 - side) - avg
                taxes["costs"] += val * side
                parked[s] = val * (1 - side)
                trades += 1
        mv = sum(parked.values())
        for s, u in units.items():
            c = C.at[d, s] if pd.notna(C.at[d, s]) else C.loc[:d, s].dropna().iloc[-1]
            f = F.at[d, s] if pd.notna(F.at[d, s]) else F.loc[:d, s].dropna().iloc[-1]
            mv += u * c * f
        nav_hist.append((d, cash + mv, cash))
    nv = pd.DataFrame(nav_hist, columns=["date", "nav", "cash"]).set_index("date")
    # unrealised gain tax if sold everything on the last day (what you would keep)
    last = nv["nav"].iloc[-1]
    open_gain = (last - nv["cash"].iloc[-1]) - sum(cost_basis.values())
    yr = realised.get(prev_year, 0.0)
    exit_tax = max(0.0, (yr + open_gain)) * cgt if cgt else 0.0
    return {"swings": swings, "nav": nv, "end": last, "after_exit_tax": last - exit_tax, "taxes": taxes, "divs": divs_net,
            "trades": trades, "realised": realised, "units": units, "cash": nv["cash"].iloc[-1]}


def line(lab: str, r: dict, cap: float) -> str:
    v = r["nav"]["nav"]
    yrs = (pd.Timestamp(v.index[-1]) - pd.Timestamp(v.index[0])).days / 365.25
    cagr = (r["end"] / cap) ** (1 / yrs) - 1
    dd = (v / v.cummax() - 1).min()
    return (f"   {lab:44s} Rs {r['end']:>12,.0f}  ({(r['end'] / cap - 1) * 100:+6.1f}%, {cagr * 100:5.1f}%/yr)  worst fall {dd * 100:6.1f}%  "
            f"after selling all + tax Rs {r['after_exit_tax']:>12,.0f}")


def main() -> None:
    d = kse.load()
    h = d["h"]
    p = pd.read_csv(HERE / "kse_panel11.csv.gz")
    for c in ("v2", "cons"):
        p[c] = p[c].astype(bool)
    p["all_"] = True
    p["sell"] = (p["y"] <= 0.08) | ~p["cons"]
    p["inc_buy"] = p["v2"] & (p["above200"] == 1)
    mr = h.assign(g=1 + h["tr"].fillna(0)).groupby(["sym", "m"])["g"].prod().sub(1).unstack()
    mr = mr.loc[:, [c for c in mr.columns if "2011-12" <= c <= "2026-12"]]
    dec = decisions(p, mr)
    cap = 500_000
    print("=== Rs 500,000, 1 Dec 2023 open to 15 Dec 2026 close (decision at the 30 Nov 2023 close) ===")
    base = simulate(h, dec, "2023-11")
    runs = {
        "A ideal (fractions, 0.25%, no tax)": dict(frac=True, wht=0, cgt=0),
        "B REALISTIC (whole shares, 0.25%, taxes)": {},
        "C costs 0.5% a side": dict(side=0.005),
        "D costs 1% a side (bad fills)": dict(side=0.01),
        "E trades one session late": dict(delay=1),
        "F only 100-share blocks": dict(lot=100),
        "G non-filer taxes (30% div, 30% CGT)": dict(wht=0.30, cgt=0.30),
        "I trim/top-up only if off by 2% of money": dict(band=0.02),
        "J trim/top-up only if off by 5% of money": dict(band=0.05),
    }
    res = {}
    for lab, kw in runs.items():
        res[lab] = base if not kw else simulate(h, dec, "2023-11", **kw)
        print(line(lab, res[lab], cap))
    for c2 in (100_000, 2_000_000):
        r = simulate(h, dec, "2023-11", cap=c2)
        print(line(f"H capital Rs {c2:,}", r, c2))
    # yardsticks
    days = base["nav"].index
    from datetime import datetime
    idx = study5.index_series(datetime(2026, 12, 16))
    idx.index = [str(i)[:10] for i in idx.index]
    idx = idx[(idx.index >= days[0]) & (idx.index <= days[-1])]
    u = h.drop_duplicates("date").set_index("date")["uni_cw"]
    u = u[(u.index >= days[0]) & (u.index <= days[-1])]
    proxy = cap * (1 + u).cumprod()
    tb = cap * np.prod([(1 + study5.rf_month(x[:7])) ** (1 / 21) for x in days])
    print(f"   {'KSE-100 index (price only)':44s} Rs {cap * idx.iloc[-1] / idx.iloc[0]:>12,.0f}  ({(idx.iloc[-1] / idx.iloc[0] - 1) * 100:+6.1f}%)  "
          f"worst fall {((idx / idx.cummax()) - 1).min() * 100:6.1f}%")
    print(f"   {'KSE-100 proxy with dividends, no costs':44s} Rs {proxy.iloc[-1]:>12,.0f}  ({(proxy.iloc[-1] / cap - 1) * 100:+6.1f}%)  "
          f"worst fall {((proxy / proxy.cummax()) - 1).min() * 100:6.1f}%")
    print(f"   {'T-bills (policy rate, before tax)':44s} Rs {tb:>12,.0f}  ({(tb / cap - 1) * 100:+6.1f}%)")

    print("\n=== Realistic run, details ===")
    r = base
    for lab in ("I trim/top-up only if off by 2% of money", "J trim/top-up only if off by 5% of money"):
        q = res[lab]
        print(f"   {lab}: trades {q['trades']}, costs Rs {q['taxes']['costs']:,.0f}, capital gains tax Rs {q['taxes']['cgt']:,.0f}")
    print(f"   trades {r['trades']}; costs Rs {r['taxes']['costs']:,.0f}; dividend tax Rs {r['taxes']['div']:,.0f}; "
          f"capital gains tax paid Rs {r['taxes']['cgt']:,.0f}; dividends received after tax Rs {r['divs']:,.0f}")
    print(f"   realised gains by year: " + ", ".join(f"{y} Rs {g:,.0f}" for y, g in sorted(r['realised'].items())))
    print(f"   cash at the end Rs {r['cash']:,.0f}; holdings {len(r['units'])}")
    v = r["nav"]["nav"]
    for y in ("2024", "2025", "2026"):
        z = v[v.index.str.startswith(y)]
        prev = v[v.index < y + "-01-01"]
        a = prev.iloc[-1] if len(prev) else cap
        kz = idx[idx.index.str.startswith(y)]
        kp = idx[idx.index < y + "-01-01"]
        ka = kp.iloc[-1] if len(kp) else idx.iloc[0]
        print(f"   {y}: portfolio {(z.iloc[-1] / a - 1) * 100:+6.1f}%  | KSE-100 index {(kz.iloc[-1] / ka - 1) * 100:+6.1f}%")
    m = v.groupby(v.index.str[:7]).last()
    print("   month ends (Rs): " + ", ".join(f"{k[2:]} {x / 1000:,.0f}k" for k, x in m.items()))
    print("\n=== Other start dates (realistic, Rs 500,000, to 15 Dec 2026) ===")
    for sm in ("2024-05", "2024-11", "2025-05", "2025-11"):
        rr = simulate(h, dec, sm)
        dd = rr["nav"].index
        ii = idx[(idx.index >= dd[0])]
        print(line(f"start {dd[0]}", rr, cap) + f"   | KSE-100 {(ii.iloc[-1] / ii.iloc[0] - 1) * 100:+6.1f}%")


if __name__ == "__main__":
    main()
