"""Infographic: the high-risk Momentum 8 + 10-month trend filter, back-test 2010-2026, brand light scheme."""
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mt
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = r"C:\Users\umera\Documents\new pipeline\out\momentum8_card.png"
BG, PANEL, EDGE, GREEN, GOLD, MUTED, UP, DOWN = "#f3efe4", "#ffffff", "#e1dccd", "#1d6b3c", "#a87b22", "#6b766e", "#1a8a4a", "#c8372f"
plt.rcParams.update({"font.family": "DejaVu Sans", "text.parse_math": False})

c = pd.read_csv(os.path.join(HERE, "mom8_curves.csv"), index_col=0, parse_dates=True)
k = pd.read_csv(os.environ.get("CURVES", os.path.join(HERE, "curves.csv")), index_col=0, parse_dates=True)["KSE-100 with dividends (index fund)"]
c = c[c.index >= "2010-01-04"]
k = k.reindex(c.index).ffill().bfill()
S = {"Momentum 8 + trend switch": c["mom8_filter"], "Momentum 8, no switch": c["mom8_nofilter"],
     "KSE-100 with dividends": k, "T-bills": c["tbill"]}
S = {n: s / s.iloc[0] for n, s in S.items()}
COL = {"Momentum 8 + trend switch": GREEN, "Momentum 8, no switch": "#9bb8a5", "KSE-100 with dividends": GOLD, "T-bills": MUTED}
yrs = (c.index[-1] - c.index[0]).days / 365.25
cagr = lambda s: (s.iloc[-1] ** (1 / yrs) - 1) * 100
dd = lambda s: (s / s.cummax() - 1) * 100

fig = plt.figure(figsize=(10.8, 15.6), dpi=100, facecolor=BG)


def panel(x, y, w, h):
    ax = fig.add_axes([x, y, w, h])
    ax.set_facecolor(PANEL)
    for sp in ax.spines.values():
        sp.set_color(EDGE)
    ax.tick_params(colors=MUTED, labelsize=10)
    return ax


# header
fig.text(0.05, 0.965, "PAKISTAN INVESTORS  |  RESEARCH", color=MUTED, fontsize=11, weight="bold")
fig.text(0.05, 0.935, "High-Risk Momentum 8", color=GOLD, fontsize=30, family="serif", weight="bold")
fig.text(0.05, 0.913, "8 PSX stocks with the strongest 12-month run, a monthly trend switch to T-bills."
         "\nBack-test Jan 2010 to Dec 2026, costs and dividends included.", color=GREEN, fontsize=12.5, va="top")

# tiles
m8 = S["Momentum 8 + trend switch"]
tiles = [("A YEAR", f"{cagr(m8):.1f}%", GREEN), ("AFTER TAX", "~29%", GREEN),
         ("WORST FALL", f"{dd(m8).min():.0f}%", DOWN), ("KSE-100 + DIV", f"{cagr(S['KSE-100 with dividends']):.1f}%", GOLD)]
for i, (lab, val, col) in enumerate(tiles):
    ax = panel(0.05 + i * 0.228, 0.80, 0.21, 0.07)
    ax.set_xticks([]); ax.set_yticks([])
    ax.text(0.08, 0.72, lab, color=MUTED, fontsize=10, weight="bold", transform=ax.transAxes)
    ax.text(0.08, 0.22, val, color=col, fontsize=24, weight="bold", transform=ax.transAxes)

# growth chart
ax = panel(0.09, 0.52, 0.86, 0.25)
on = c["on"]
out_ = on == 0
blocks = (out_ != out_.shift()).cumsum()
for _, g in out_[out_].groupby(blocks[out_]):
    ax.axvspan(g.index[0], g.index[-1], color="#efe6cf", lw=0)
for n, s in S.items():
    ax.plot(s.index, s * 1, color=COL[n], lw=2.6 if n.startswith("Momentum 8 +") else 1.6,
            ls="--" if "no switch" in n else "-", label=f"{n}: Rs {s.iloc[-1]:,.0f}m")
ax.set_yscale("log")
ax.yaxis.set_major_formatter(mt.FuncFormatter(lambda v, _: f"Rs {v:g}m"))
ax.legend(loc="upper left", fontsize=10, frameon=False, labelcolor=GREEN)
ax.grid(axis="y", color=EDGE, lw=0.8)
fig.text(0.05, 0.783, "What Rs 1 million became (shaded = switched to T-bills)", color=GOLD, fontsize=15, weight="bold")

# drawdown
ax = panel(0.09, 0.385, 0.86, 0.095)
for n in ("Momentum 8, no switch", "Momentum 8 + trend switch"):
    d = dd(S[n])
    ax.fill_between(d.index, d, 0, color=COL[n], alpha=0.35 if "no" in n else 0.8, lw=0,
                    label=f"{n.replace('Momentum 8', 'Mom 8')}: worst {d.min():.0f}%")
ax.yaxis.set_major_formatter(mt.FuncFormatter(lambda v, _: f"{v:.0f}%"))
ax.legend(loc="lower left", fontsize=9.5, frameon=False, labelcolor=GREEN, ncol=2)
ax.grid(axis="y", color=EDGE, lw=0.8)
fig.text(0.05, 0.488, "Falls from the last peak: the switch is what keeps it survivable", color=GOLD, fontsize=15, weight="bold")

# calendar years
Y = pd.DataFrame({"m": m8, "k": S["KSE-100 with dividends"]}).resample("YE").last()
Y = pd.concat([pd.DataFrame({"m": [1.0], "k": [1.0]}, index=[c.index[0]]), Y]).pct_change().dropna() * 100
ax = panel(0.09, 0.19, 0.86, 0.15)
x = np.arange(len(Y))
ax.bar(x - 0.2, Y["m"], 0.4, color=[UP if v >= 0 else DOWN for v in Y["m"]], label="Momentum 8 + switch")
ax.bar(x + 0.2, Y["k"], 0.4, color=GOLD, alpha=0.55, label="KSE-100 with dividends")
ax.set_xticks(x); ax.set_xticklabels([f"{d.year % 100:02d}" for d in Y.index])
ax.axhline(0, color=MUTED, lw=0.8)
ax.yaxis.set_major_formatter(mt.FuncFormatter(lambda v, _: f"{v:.0f}%"))
ax.set_ylim(top=Y.values.max() * 1.3)
ax.legend(loc="upper left", fontsize=9.5, frameon=False, labelcolor=GREEN, ncol=2)
ax.grid(axis="y", color=EDGE, lw=0.8)
beat = int((Y["m"] > Y["k"]).sum())
fig.text(0.05, 0.348, f"Year by year: ahead of the index in {beat} of {len(Y)} years", color=GOLD, fontsize=15, weight="bold")

# how it works + today
ax = panel(0.05, 0.045, 0.9, 0.12)
ax.set_xticks([]); ax.set_yticks([])
lines = [("HOW IT WORKS", GOLD, True),
         ("1  Quarter end: buy equal amounts of the 8 liquid stocks with the best 12-month run (last month left out).", GREEN, False),
         ("2  Month end: KSE-100 below its 10-month average? Sell all, park in T-bills until it is back above.", GREEN, False),
         ("3  Expect falls of 35-45% and years behind the index (2025: +29% vs +51%). Never skip the switch.", GREEN, False),
         ("TODAY'S 8 (4 Dec):  ZUMA  ASTM  PRL  MACFL  JVDC  NCPL  PASL  FCEPL      Switch: INVESTED", DOWN if False else GREEN, True)]
for i, (t, col, b) in enumerate(lines):
    ax.text(0.025, 0.85 - i * 0.185, t, color=col, fontsize=11 if not b else 11.5, weight="bold" if b else "normal",
            transform=ax.transAxes, va="center")
fig.text(0.05, 0.02, "Back-test, not a promise: today's listed stocks only (flatters results). Plan on ~25% a year before tax.",
         color=MUTED, fontsize=9.5)
fig.text(0.95, 0.02, "Information only, not investment advice", color=MUTED, fontsize=9.5, ha="right")
os.makedirs(os.path.dirname(OUT), exist_ok=True)
fig.savefig(OUT, facecolor=BG)
print(OUT, {n: round(s.iloc[-1], 1) for n, s in S.items()}, "beat", beat, len(Y))
