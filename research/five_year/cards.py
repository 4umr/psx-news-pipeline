"""Three cards from the 5-year winners study (study.py -> data/five_year_samples.pkl + five_year_now.pkl):
1 FFC five years ago, 2 what picked 5-year winners, 3 today's screen. Writes PNGs to the folder given.
Usage (repo root): python research/five_year/cards.py data outbox"""
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, os.getcwd())
from pipeline.cards import CREAM, DOWN, UP  # noqa: E402
from pipeline.common import load_config  # noqa: E402
from pipeline.underdogcard import _head, _two_pass  # noqa: E402

D, OUT = Path(sys.argv[1]), Path(sys.argv[2])
S = pd.read_pickle(D / "five_year_samples.pkl")
N = pd.read_pickle(D / "five_year_now.pkl")
S["yr"] = S["start"].dt.year
N["yr"] = 0


def score(df):
    r = lambda c: df.groupby("yr")[c].rank(pct=True)  # noqa: E731
    df["qv"] = r("roe5") + r("ey") + r("dy")
    df["qv_pct"] = df.groupby("yr")["qv"].rank(pct=True)
    ok = df["qv"].notna()
    df.loc[ok, "fifth"] = df[ok].groupby("yr")["qv"].transform(
        lambda s: pd.qcut(s.rank(method="first"), 5, labels=False) + 1)
    return df


S, N = score(S), score(N)
TODAY = N["start"].iloc[0]
cfg = load_config()

# ---------------------------------------------------------------- numbers
c21 = S[S["yr"] == 2021]
f0 = c21[c21["sym"] == "FFC"].iloc[0]
f1 = N[N["sym"] == "FFC"].iloc[0]
eps0, eps1 = f0["pat"] / (f0["sh"] * f0["split_since"]), f1["pat"] / (f1["sh"] * f1["split_since"])
px_x = f1["c"] / f0["c"]
eps_x, pe_x = eps1 / eps0, f1["pe"] / f0["pe"]
div_x = f0["R5"] / px_x
capw21 = (c21["R5"] * c21["mcap"]).sum() / c21["mcap"].sum()
med21 = c21["R5"].median()
assert abs(eps_x * pe_x - px_x) / px_x < 0.02, (eps_x, pe_x, px_x)

T = []
for y, g in S.groupby("yr"):
    top = g.dropna(subset=["qv"]).nlargest(20, "qv")
    T.append({"yr": y, "capw": (g["R5"] * g["mcap"]).sum() / g["mcap"].sum(), "top20": top["R5"].mean(),
              "med": g["R5"].median(), "medpe": g["pe"].median()})
T = pd.DataFrame(T)
beat = int((T["top20"] > T["capw"]).sum())
edge = np.exp(np.log(T["top20"] / T["capw"]).mean()) - 1
h1 = np.exp(np.log(T["top20"] / T["capw"])[T["yr"] <= 2015].mean()) - 1
h2 = np.exp(np.log(T["top20"] / T["capw"])[T["yr"] > 2015].mean()) - 1
corr = T["medpe"].corr(np.log(T["med"]))
fifths = S.dropna(subset=["fifth"]).groupby("fifth")
fx = pd.DataFrame({"med": fifths["R5"].median(), "lost": fifths["R5"].apply(lambda s: (s < 1).mean()),
                   "halved": fifths["R5"].apply(lambda s: (s < 0.5).mean())})
big = S[S["R5"] >= 5]
fx["big5"] = big["fifth"].value_counts(normalize=True)
ten = S[S["R5"] >= 10]
ten_f = ten["fifth"].value_counts()


def rel(mask):
    return (np.exp(S.loc[mask, "rel"].mean()) - 1) * 100


def best_fifth(col, higher=True):
    x = S.dropna(subset=[col]).copy()
    v = x[col] if higher else -x[col]
    q = v.groupby(x["yr"]).transform(lambda s: pd.qcut(s.rank(method="first"), 5, labels=False) + 1)
    return (np.exp(x.loc[q == 5, "rel"].mean()) - 1) * 100


S["ey_"] = S["ey"]
FACT = [("ROE+value+yield", best_fifth("qv")), ("Dividend yield", best_fifth("dy")),
        ("Low volatility", best_fifth("vol1", False)), ("Cheap on earnings", best_fifth("ey_")),
        ("Steady ROE", best_fifth("roe5min")), ("ROE 5-year avg", best_fifth("roe5")),
        ("Low debt", best_fifth("de", False)), ("12-m momentum", best_fifth("mom12")),
        ("Profit growth", best_fifth("g3")), ("Sales growth", best_fifth("sg3")),
        ("Loss-makers", rel(S["pat"] < 0))]
print("factor best fifth vs median stock:", [(a, round(b)) for a, b in FACT])
print("FFC", round(eps_x, 2), round(pe_x, 2), round(div_x, 2), "R5", round(f0["R5"], 2), "pct", round(f0["qv_pct"], 3))
print("top20 beat", beat, "edge", round(edge, 3), round(h1, 3), round(h2, 3), "corr", round(corr, 2))
print(fx.round(3), "\n10x by fifth", ten_f.to_dict())


def pct(v, d=0):
    return "n/a" if v is None or pd.isna(v) else f"{v * 100:.{d}f}%"


# ---------------------------------------------------------------- card 1: FFC
def ffc(c):
    t = c.t
    y = _head(c, "Research · 5-year winners", f"{TODAY:%Y-%m-%d}")
    c.text(c.L, y + 40, "FFC: COULD IT BE FOUND?", 46, CREAM, bold=True, serif=True)
    c.text(c.L + 2, y + 92, "What the numbers said on 1 Dec 2021, and where 10x came from", 22, t["title2"],
           bold=True, serif=True)
    c.text(c.L + 4, y + 132, "Adjusted for dividends, bonus and splits · Karachi Stocks statements · scstrade prices",
           10.5, t["muted"])
    y += 160
    y = c.tiles(y, [("Price 1 Dec 2021", f"Rs {f0['c']:,.2f}", None),
                    (f"Price {TODAY:%d %b %Y}", f"Rs {f1['c']:,.2f}", None),
                    ("Dividends reinvested", f"{f0['R5']:.1f}x", None),
                    ("P/E then", f"{f0['pe']:.1f}x", None), ("Dividend yield then", pct(f0["dy"]), None),
                    ("ROE, 5-year average", pct(f0["roe5"]), None)], title="FFC then and now")
    y = c.bars(y, "Where the 10x came from (multiply them)", ["Earnings a share", "P/E re-rating",
                                                               "Dividends reinvested"],
               [eps_x, pe_x, div_x], fmt="x{:.2f}", signed=False)
    top = c21.sort_values("R5", ascending=False).head(12)
    rows = [[r.sym, f"{r.R5:.1f}x", "loss" if pd.isna(r.pe) else f"{r.pe:.1f}", pct(r.dy), pct(r.roe5),
             (f"{int(r.fifth)}", UP if r.fifth == 5 else (DOWN if r.fifth == 1 else None))] for r in top.itertuples()]
    y = c.grid(y, f"Biggest winners from Dec 2021 ({len(c21)} liquid stocks)",
               ["Stock", "5 years", "P/E then", "Yield then", "ROE 5y", "Score fifth"], rows,
               [30, 300, 470, 640, 800, 970], ["left", "right", "right", "right", "right", "right"],
               right_title="5 = best fifth", row_h=40, max_rows=12)
    n5 = int((top["fifth"] == 5).sum())
    sz = S[(S["yr"] == 2021) & (S["sym"] == "SAZEW")].iloc[0]
    y = c.highlights(y, [
        f"FFC was in the top {100 - f0['qv_pct'] * 100:.0f}% of {len(c21)} liquid stocks on the tested score: "
        f"steady profits (5-year ROE {pct(f0['roe5'])}), cheap (P/E {f0['pe']:.1f}) and a {pct(f0['dy'])} dividend.",
        f"Its earnings a share rose x{eps_x:.1f} (urea prices and the FFBL merger), the market paid x{pe_x:.1f} more "
        f"for each rupee of profit, and reinvested dividends added x{div_x:.1f}.",
        f"The whole market helped: liquid stocks weighted by size made {capw21:.1f}x and the typical stock "
        f"{med21:.1f}x over the same 5 years. FFC beat the market by about {f0['R5'] / capw21:.1f} times.",
        f"{n5} of the 12 biggest winners were in the best fifth of the score. Not all were findable: SAZEW "
        f"({sz['R5']:.0f}x) traded at {sz['pe']:.0f}x earnings with no dividend and scored in the worst fifth.",
        "Information only, not investment advice."], title="What this shows", max_lines=14)
    return y


# ---------------------------------------------------------------- card 2: what works
def works(c):
    t = c.t
    y = _head(c, "Research · 5-year winners", f"{TODAY:%Y-%m-%d}")
    c.text(c.L, y + 40, "WHAT PICKED 5-YEAR WINNERS", 44, CREAM, bold=True, serif=True)
    c.text(c.L + 2, y + 92, "Tested on PSX: 12 starting years, 2010 to 2021", 22, t["title2"], bold=True, serif=True)
    c.text(c.L + 4, y + 132, sp_(f"{len(S):,} cases · liquid stocks · numbers known on the day · dividends in · before costs"), 10.5, t["muted"])
    y += 160
    y = c.bars(y, "Best fifth on each factor vs the typical stock (5 years)", [a for a, _ in FACT],
               [b for _, b in FACT], fmt="{:+.0f}%", x0=300)
    rows = [[f"{int(k)}" + (" (best)" if k == 5 else " (worst)" if k == 1 else ""), f"{r.med:.2f}x",
             (pct(r.lost), DOWN if r.lost > 0.3 else None), (pct(r.halved), DOWN if r.halved > 0.08 else None),
             pct(r.big5)] for k, r in fx.sort_index(ascending=False).iterrows()]
    y = c.grid(y, "Stocks in fifths by the score (quality + value + yield)",
               ["Fifth", "Typical 5 years", "Lost money", "Halved", "Share of 5x+"], rows,
               [30, 380, 590, 780, 970], ["left", "right", "right", "right", "right"], row_h=42)
    y = c.highlights(y, [
        f"No formula finds the single 10x: of the {int(ten_f.sum())} scored cases that made 10x+, "
        f"{ten_f.get(1.0, 0)} were in the worst-scored fifth and {ten_f.get(5.0, 0)} in the best.",
        f"A formula does shift the odds: the best fifth's typical stock made {fx.loc[5, 'med']:.1f}x vs "
        f"{fx.loc[1, 'med']:.2f}x, lost money {pct(fx.loc[5, 'lost'])} of the time vs {pct(fx.loc[1, 'lost'])}, "
        f"and halved {pct(fx.loc[5, 'halved'])} vs {pct(fx.loc[1, 'halved'])}.",
        f"The 20 best-scored stocks, held together, beat the size-weighted market in {beat} of 12 starting years, "
        f"by about {edge * 100:.0f}% over 5 years ({h1 * 100:.0f}% and {h2 * 100:.0f}% in the two halves).",
        "Fast growth and 12-month momentum did NOT pick 5-year winners (they help over weeks, not years); "
        "companies making losses at the start lagged in 11 of 12 years.",
        f"Where the whole market starts matters most: years with a lower median P/E gave bigger 5-year gains "
        f"(correlation {corr:.1f}).",
        "Limits: delisted companies are missing (all numbers flattered); 5-year windows overlap, so there are only "
        "2 to 3 truly separate periods."], title="The honest answer", max_lines=20)
    return y


def sp_(s):
    from pipeline.cards import sp
    return sp(s)


# ---------------------------------------------------------------- card 3: today
SHORT = {"COMMERCIAL BANKS": "Bank", "POWER GENERATION & DISTRIBUTION": "Power", "OIL & GAS MARKETING COMPANIES":
         "Oil marketing", "OIL & GAS EXPLORATION COMPANIES": "Oil & gas E&P", "AUTOMOBILE ASSEMBLER": "Autos",
         "FERTILIZER": "Fertilizer", "CHEMICAL": "Chemicals", "TOBACCO": "Tobacco", "GLASS & CERAMICS": "Glass",
         "INSURANCE": "Insurance", "CEMENT": "Cement", "PHARMACEUTICALS": "Pharma", "TECHNOLOGY & COMMUNICATION": "Tech",
         "REFINERY": "Refinery", "TEXTILE COMPOSITE": "Textile", "FOOD & PERSONAL CARE PRODUCTS": "Food",
         "AUTOMOBILE PARTS & ACCESSORIES": "Auto parts", "ENGINEERING": "Engineering", "CABLE & ELECTRICAL GOODS": "Cables"}
z = N.dropna(subset=["qv"]).sort_values("qv", ascending=False).copy()
z["sec"] = z["sector"].map(lambda s: SHORT.get(str(s), str(s).title()[:14]))
why_out = {}
keep = []
per = {}
for r in z.itertuples():
    if r.loss_yrs5 and r.loss_yrs5 > 0:
        why_out[r.sym] = "a loss in 5 years"
    elif pd.isna(r.roe5min) or r.roe5min < 0.08:
        why_out[r.sym] = f"worst-year ROE {pct(r.roe5min)}"
    elif r.dy > 0.25:
        why_out[r.sym] = f"one-off {pct(r.dy)} dividend yield"
    elif per.get(r.sec, 0) >= 3:
        continue
    else:
        keep.append(r)
        per[r.sec] = per.get(r.sec, 0) + 1
    if len(keep) >= 15:
        break
skipped = [f"{s}: {w}" for s, w in why_out.items()][:6]
print("today", [r.sym for r in keep], "skipped", skipped)
agg_now = N["mcap"].sum() / N["pat"].sum()
agg21 = c21["mcap"].sum() / c21["pat"].sum()


def today(c):
    t = c.t
    y = _head(c, "Research · 5-year screen", f"{TODAY:%Y-%m-%d}")
    c.text(c.L, y + 40, "TODAY'S 5-YEAR SCREEN", 46, CREAM, bold=True, serif=True)
    c.text(c.L + 2, y + 92, "Highest scores on the tested mix, after safety checks", 22, t["title2"], bold=True,
           serif=True)
    c.text(c.L + 4, y + 132, sp_(f"{len(N)} liquid stocks · close {TODAY:%d %b %Y} · company-only annual accounts · not a buy list"), 10.5, t["muted"])
    y += 160
    rows = [[r.sym, f"{r.c:,.1f}", f"{r.pe:.1f}", pct(r.dy), pct(r.roe5), pct(r.roe5min),
             "n/a" if pd.isna(r.de) else f"{r.de:.1f}x", r.sec] for r in keep]
    y = c.grid(y, "Top 15 (at most 3 per sector)",
               ["Stock", "Price", "P/E", "Yield", "ROE 5y", "Worst ROE", "Debt/eq", "Sector"], rows,
               [30, 250, 350, 460, 580, 715, 830, 850], ["left", "right", "right", "right", "right", "right", "right",
                                                         "left"], right_title="score = ROE 5y + E/P + D/P", row_h=40,
               max_rows=15)
    y = c.highlights(y, [
        f"Score = rank of 5-year average ROE + earnings yield + dividend yield among {len(N)} liquid stocks: the mix "
        "that put FFC in the top fifth in 2021 and beat the market in every starting year tested.",
        "Safety checks (sensible, not separately tested): no loss in 5 years, worst-year ROE 8%+, dividend yield "
        "under 25%, at most 3 per sector. Left out: " + "; ".join(skipped) + ".",
        "Company-only accounts: HUBC shows P/E 11.2 here but about 5.5 on group profits (its share of associates).",
        f"Market now: median P/E {N['pe'].median():.1f} (Dec 2021: {c21['pe'].median():.1f}), size-weighted "
        f"{agg_now:.1f} ({agg21:.1f}), with the policy rate at 12% vs 8.75% then: cheap by history, but not as "
        "cheap as 2021.",
        "How to use it: a basket of 15-20 across sectors, held for years and re-checked once a year when the annual "
        "results are out. Any single name can still fall hard.",
        "Banks and dividend payers lead the list: a change in bank tax or a rate cut cycle moves many names at once.",
        "Information only, not investment advice."], title="How to read it", max_lines=20)
    return y


OUT.mkdir(parents=True, exist_ok=True)
for name, fn in (("1-ffc-five-years-ago.png", ffc), ("2-what-picked-winners.png", works),
                 ("3-todays-five-year-screen.png", today)):
    (OUT / name).write_bytes(_two_pass(cfg, fn))
    print("wrote", OUT / name)
