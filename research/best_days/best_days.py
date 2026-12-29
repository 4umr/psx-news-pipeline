"""Rs 1 lakh in the KSE-100 (total return index) since the first close of 2006: with every day, without its best days, and for someone
who sells in a fall and waits. 7 Jan 2024 (a Sunday, wrong close of 78,824) is left out. Before tax and costs."""
import pandas as pd, numpy as np
c=pd.read_pickle('data/kse_ohlc.pkl').c.astype(float).drop(pd.Timestamp('2024-01-07'),errors='ignore'); full=c.copy(); c=c['2006-01-01':]; r=c.pct_change().dropna(); y=(c.index[-1]-c.index[0]).days/365.25
print(c.index[0].date(),c.iloc[0],c.index[-1].date(),c.iloc[-1],'days',len(r),'years',round(y,2),'missing prices',c.isna().sum())
b=r.sort_values(ascending=False); w=r.sort_values()
for n in (0,10,20,40):
    g=(1+r.drop(b.index[:n])).prod(); h=(1+r.drop(w.index[:n])).prod(); print(f'without best {n}: {g:.2f} lakh, {g**(1/y)-1:.1%} a year | without worst {n}: {h:.1f}')
B=b.index[:40]; dd=c/c.cummax()-1; pos={d:i for i,d in enumerate(r.index)}; W=[pos[d] for d in w.index[:40]]
near=lambda k:np.mean([min(abs(pos[d]-x) for x in W)<=k for d in B]); base=lambda k:np.mean([min(abs(i-x) for x in W)<=k for i in range(len(r))])
for k in (5,10,20): print(f'best 40 within {k} sessions of a worst-40 day {near(k):.0%} (any day {base(k):.0%})')
aft=lambda k:np.mean([any(0<pos[d]-x<=k for x in W) for d in B]); print('best day within 20 sessions AFTER a worst day',f'{aft(20):.0%}')
prev=dd.shift(1); print('the evening before the best 40 the index was 10%+ under its peak:',f'{(prev[B]<=-.10).mean():.0%}',' all days',f'{(prev<=-.10).mean():.0%}', '| 20%+:',f'{(prev[B]<=-.20).mean():.0%}', f'{(prev<=-.20).mean():.0%}')
print('by year',pd.Series(B.year).value_counts().sort_index().to_dict(),'smallest of the 40',f'{b.iloc[39]:.1%}','biggest',f'{b.iloc[0]:.1%}',b.index[0].date())
bill=pd.read_pickle('data/together.pkl'); print(bill.columns.tolist(), bill.index[0].date()); bl=bill['bill'].reindex(c.index).ffill().bfill()
print('\npanic: sell at the close once the index is X under its peak since buying, wait in cash or T-bills, buy back when it is back at the price sold')
for x in (.10,.15,.20):
  for cash in (0,1):
    v=1.;inn=True;pk=c.iloc[0];n=0;sold=0
    for i in range(1,len(c)):
        if inn: v*=c.iloc[i]/c.iloc[i-1]; pk=max(pk,c.iloc[i])
        elif cash: v*=bl.iloc[i]/bl.iloc[i-1]
        if inn and c.iloc[i]<=pk*(1-x): inn=False; sold=c.iloc[i]; n+=1
        elif not inn and c.iloc[i]>=sold and i: 
            if c.iloc[i]>=sold*1.0 and c.iloc[i-1]<sold or c.iloc[i]>=sold*1.05: inn=True; pk=c.iloc[i]
    print(f' {x:.0%} fall, {"T-bills" if cash else "cash"}: {v:.1f} lakh, sold {n} times')
m=full.groupby(full.index.to_period('M')).first(); print()
for yrs in (1,3,5,7,10): q=(m.shift(-12*yrs)/m).dropna(); print(yrs,'years: lost money',f'{(q<1).mean():.0%} of',len(q),'worst',f'{q.min()-1:.0%}')
print('red days share',f'{(r<0).mean():.0%}')

# hand check: product of all days = last / first; the best 40 listed
assert abs((1+r).prod()-c.iloc[-1]/c.iloc[0])<1e-9
print('best 40:',', '.join(f'{d.date()} {x:+.1%}' for d,x in b.iloc[:40].items()))
print('40 of',len(r),'=',f'{40/len(r):.2%}','of days')
