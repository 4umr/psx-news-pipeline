"""Do fundamental rules and 'the value a stock comes back to' predict the next 12 months on PSX? (11 Dec 2026)

Annual test, 2012-2025 formations. Each 1 May (first session on/after) we use statements of the fiscal year labelled
Y-1 (June year-ends are out by October, December year-ends by April: 1 May is safe for both), Karachi Stocks
statements (data/khi_fin, 10-20 years). Universe = stocks trading Rs 2m+/day (60-day median) with statements.
Outcome = adjusted total return to the next formation (about 12 months) minus the equal-weight universe.
Every rule is split into fifths (or groups); reported: average excess, median, share beating, years the top group
beat the bottom group, t on the yearly spreads, both halves.
"""
import glob, json, os, sys, warnings
warnings.filterwarnings("ignore")
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); sys.path.insert(0, ROOT)
import numpy as np, pandas as pd
from pipeline import prices

raw = pd.read_csv(os.path.join(ROOT, "data", "history_2010.csv.gz"), parse_dates=["date"])
px = prices.adjust(raw)
AC = px.pivot(index="date", columns="sym", values="ac").sort_index()
C = px.pivot(index="date", columns="sym", values="c").sort_index()
V = px.pivot(index="date", columns="sym", values="val").sort_index().rolling(60, min_periods=40).median()
F = {}
for f in glob.glob(os.path.join(ROOT, "data", "khi_fin", "*.json")):
    d = json.load(open(f)); ys = d.get("years") or []
    if not ys: continue
    F[os.path.basename(f)[:-5]] = {k: dict(zip(ys, v)) for k, v in d.items() if isinstance(v, list) and len(v) == len(ys)}
def g(sym, key, y):
    v = F.get(sym, {}).get(key, {}).get(str(y))
    try: v = float(v)
    except (TypeError, ValueError): return np.nan
    return v if np.isfinite(v) else np.nan
forms = [AC.index[AC.index.searchsorted(pd.Timestamp(f"{y}-05-01"))] for y in range(2012, 2027) if pd.Timestamp(f"{y}-05-01") < AC.index[-1]]
rows = []
for a, b in zip(forms[:-1], forms[1:]):
    Y = a.year - 1
    for s in AC.columns:
        if s not in F or not (V.at[a, s] >= 2e6): continue
        p, pa, pb = C.at[a, s], AC.at[a, s], AC.at[b, s]
        if not (p > 0 and pa > 0 and pb > 0): continue
        bv, eps = g(s, "Book Value per Share", Y), g(s, "EPS", Y)
        # own history: P/B and P/E at each earlier formation (price that day / that year's figures)
        pbh, peh = [], []
        for k in range(1, 9):
            dk = AC.index[AC.index.searchsorted(pd.Timestamp(f"{a.year - k}-05-01"))] if pd.Timestamp(f"{a.year - k}-05-01") > AC.index[0] else None
            if dk is None: break
            ck, bk, ek = C.at[dk, s], g(s, "Book Value per Share", Y - k), g(s, "EPS", Y - k)
            if ck > 0 and bk > 0: pbh.append(ck / bk)
            if ck > 0 and ek > 0: peh.append(ck / ek)
        ta, ta1 = g(s, "Total Assets", Y), g(s, "Total Assets", Y - 1)
        pat, pat1 = g(s, "PAT", Y), g(s, "PAT", Y - 1)
        ocf = g(s, "Operating Cash Flow", Y)
        ltl, ltl1 = g(s, "Total Non Current Liabilities", Y), g(s, "Total Non Current Liabilities", Y - 1)
        cr, cr1 = g(s, "Current Ratio (Times)", Y), g(s, "Current Ratio (Times)", Y - 1)
        sh, sh1 = g(s, "Number of Shares", Y), g(s, "Number of Shares", Y - 1)
        sales, sales1 = g(s, "Sales", Y), g(s, "Sales", Y - 1)
        gp, gp1 = g(s, "Gross Profit", Y), g(s, "Gross Profit", Y - 1)
        ta2 = g(s, "Total Assets", Y - 2)
        roa, roa1 = pat / ta if ta else np.nan, pat1 / ta1 if ta1 else np.nan
        fs = [roa > 0, ocf > 0, roa > roa1, ocf > pat,
              (ltl / ta) < (ltl1 / ta1) if ta and ta1 else False, cr > cr1, not (sh > sh1 * 1.01),
              (gp / sales) > (gp1 / sales1) if sales and sales1 else False,
              (sales / ta) > (sales1 / ta2) if ta and ta2 else False]
        known = sum(1 for x in (roa, roa1, ocf, cr, cr1, sh, sh1, sales, sales1, gp, gp1, ta2) if x == x)
        roes = [g(s, "Return on Equity (%)", Y - k) for k in range(5)]
        roes = [x for x in roes if x == x]
        divs = [g(s, "Annual Dividend per Share", Y - k) for k in range(6)]
        epss = [g(s, "EPS", Y - k) for k in range(6)]
        paid = sum(1 for x in divs[:5] if x and x > 0)
        rows.append(dict(y=a.year, sym=s, ret=pb / pa - 1, pb=p / bv if bv and bv > 0 else np.nan,
            pe=p / eps if eps and eps > 0 else np.nan, dy=divs[0] / p if divs[0] == divs[0] else np.nan,
            pb_rel=(p / bv) / np.median(pbh) if bv and bv > 0 and len(pbh) >= 4 else np.nan,
            pe_rel=(p / eps) / np.median(peh) if eps and eps > 0 and len(peh) >= 4 else np.nan,
            fscore=sum(bool(x) for x in fs) if known >= 9 else np.nan,
            roe5=np.mean(roes) if len(roes) >= 4 else np.nan, roe_sd=np.std(roes) if len(roes) >= 4 else np.nan,
            div5=paid if sum(1 for x in divs[:5] if x == x) >= 4 else np.nan,
            div_up=(divs[0] > divs[1]) if divs[0] == divs[0] and divs[1] == divs[1] and divs[1] > 0 else np.nan,
            eps_cagr=(epss[0] / epss[5]) ** 0.2 - 1 if epss[0] == epss[0] and epss[5] == epss[5] and epss[0] > 0 and epss[5] > 0 else np.nan,
            eps_up=sum(1 for i in range(5) if epss[i] == epss[i] and epss[i + 1] == epss[i + 1] and epss[i] > epss[i + 1]),
            loss_any=any(x < 0 for x in epss if x == x)))
r = pd.DataFrame(rows)
r["ex"] = r["ret"].clip(-0.9, 3) - r.groupby("y")["ret"].transform(lambda x: x.clip(-0.9, 3).mean())
r.to_csv(os.path.join(HERE, "fundamentals_rows.csv.gz"), index=False)
print(f"{len(r)} stock-years, {r.sym.nunique()} stocks, {r.y.min()}-{r.y.max()} formations")

def groups(col, q=5, labels=None, asc=True):
    x = r[r[col].notna()].copy()
    if labels is None:
        x["gq"] = x.groupby("y")[col].transform(lambda s: pd.qcut(s.rank(method="first"), q, labels=False) + 1)
    else:
        x["gq"] = x[col]
    out = []
    for k, z in x.groupby("gq"):
        out.append(f"   {labels[k] if labels else k}: n {len(z):4d} avg {z.ex.mean()*100:+5.1f}% med {z.ex.median()*100:+5.1f}% beat {(z.ex>0).mean()*100:3.0f}%")
    hi, lo = x.gq.max(), x.gq.min()
    sp = x[x.gq == hi].groupby("y").ex.mean() - x[x.gq == lo].groupby("y").ex.mean()
    sp = sp.dropna()
    t = sp.mean() / sp.std() * np.sqrt(len(sp)) if len(sp) > 2 else np.nan
    h1, h2 = sp[sp.index <= 2018].mean(), sp[sp.index >= 2019].mean()
    print("\n".join(out)); print(f"   top minus bottom {sp.mean()*100:+5.1f}%/yr, top won {(sp>0).sum()}/{len(sp)} yrs, t {t:4.2f}, 2012-18 {h1*100:+5.1f} / 2019-25 {h2*100:+5.1f}")

print("\n1. P/B vs the stock's OWN usual P/B (1 = cheapest vs its history)"); groups("pb_rel")
print("\n2. P/E vs its own usual P/E (1 = cheapest vs its history)"); groups("pe_rel")
print("\n3. Plain P/B (1 = cheapest)"); groups("pb")
print("\n4. Plain P/E (1 = cheapest)"); groups("pe")
print("\n5. Piotroski F-score (0-9), groups 0-3 / 4-5 / 6-7 / 8-9")
r["fg"] = pd.cut(r["fscore"], [-1, 3, 5, 7, 9], labels=False) + 1
groups("fg", labels={1: "F 0-3", 2: "F 4-5", 3: "F 6-7", 4: "F 8-9"})
print("\n6. 5-year average ROE (1 = lowest)"); groups("roe5")
print("\n7. ROE steadiness (1 = steadiest)"); groups("roe_sd")
print("\n8. Dividend paid in how many of the last 5 years"); r["dg"] = r["div5"].clip(0, 5); groups("dg", labels={0: "0 yrs", 1: "1", 2: "2", 3: "3", 4: "4", 5: "all 5"})
print("\n9. Dividend raised last year (0 = no, 1 = yes)"); r["du"] = r["div_up"].map({True: 1, False: 0}); groups("du", labels={0: "not raised", 1: "raised"})
print("\n10. Dividend yield (1 = lowest)"); groups("dy")
print("\n11. 5-year EPS growth rate (1 = slowest)"); groups("eps_cagr")
print("\n12. Years EPS grew, of the last 5"); groups("eps_up", labels={i: f"{i} of 5" for i in range(6)})
print("\n13. Any loss in the last 6 years"); r["la"] = r["loss_any"].astype(int); groups("la", labels={0: "never a loss", 1: "a loss"})
q = r[(r.fscore >= 6) & (r.pb_rel < 0.8)]; z = r[r.fscore.notna() & r.pb_rel.notna()]
print(f"\n14. F-score 6+ AND below 0.8x its own usual P/B: n {len(q)} avg {q.ex.mean()*100:+.1f}% med {q.ex.median()*100:+.1f}% beat {(q.ex>0).mean()*100:.0f}% (all with both: {z.ex.mean()*100:+.1f}%), yrs + {(q.groupby('y').ex.mean()>0).sum()}/{q.y.nunique()}")
q = r[(r.div5 == 5) & (r.roe5 >= 15) & (r.pb_rel < 1)]
print(f"15. Paid every year + ROE 15%+ + below its usual P/B: n {len(q)} avg {q.ex.mean()*100:+.1f}% med {q.ex.median()*100:+.1f}% beat {(q.ex>0).mean()*100:.0f}% yrs + {(q.groupby('y').ex.mean()>0).sum()}/{q.y.nunique()}")
