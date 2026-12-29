"""Rs 1 lakh in four places: a current account, 3-month T-bills, gold in rupees (world price x dollar), the KSE-100 (total return), against the
cost of living (CPI). Before tax, zakat and costs. Arg: folder with etf_cmp.pkl and long/."""
import pandas as pd, numpy as np, pickle, sys
D=sys.argv[1]; T=lambda x:pd.Timestamp(x)
K=pd.read_pickle('data/kse_ohlc.pkl').c.astype(float).drop(T('2024-01-07'),errors='ignore'); B=pd.read_pickle('data/together.pkl')['bill']
g,u=(pd.read_pickle(D+'long/'+x).astype(float) for x in ('GC.pkl','PK.pkl')); C=pickle.load(open(D+'etf_cmp.pkl','rb'))[4].dropna()
print('gold $',g.iloc[0],g.iloc[-1],'| Rs/$',u.iloc[0],u.iloc[-1],u.tail(8).tolist(),'| CPI',type(C).__name__,C.index[0],C.index[-1]); print('odd dollar moves',u.pct_change().abs().nlargest(6).round(3).to_dict()); print('odd gold moves',g.pct_change().abs().nlargest(4).round(3).to_dict())
i=pd.date_range('2008-01-01','2026-12-24'); u=u.copy(); u[u.index>='2026-12-19']=276.11
f=lambda s:s[~s.index.duplicated()].sort_index().reindex(s.index.union(i)).ffill().reindex(i)
X=pd.DataFrame({'KSE':f(K),'gold':f(g)*f(u),'tbill':f(B),'cpi':f(C)}); end=X.iloc[-1]
print('gold Rs per tola at world price',round(end.gold/31.1035*11.6638)); M=X[X.index.day==1]
print('\nfrom | KSE gold T-bill cost of living')
for y in range(2008,2026):
    a=X.loc[f'{y}-12-24'] if y>2007 else None; q=end/a; print(f'24 Dec {y} ({2026-y}y)',' '.join(f'{v:6.2f}' for v in q),'winner',q[['KSE','gold','tbill']].idxmax(),'| idle Rs 1 lakh buys what','n.a.' if q.cpi!=q.cpi else round(100000/q.cpi),'did')
print('a year from 24 Dec 2016:',((end/X.loc['2016-12-24'])**.1-1).round(3).to_dict())
for n in (1,3,5,10):
    q=(M.shift(-12*n)/M).dropna(); w=q[['KSE','gold','tbill']].idxmax(axis=1).value_counts(normalize=True).round(2).to_dict(); print(f'{n}y windows {len(q)}: winner {w} | beat cost of living',{c:round((q[c]>q.cpi)[q.cpi.notna()].mean(),2) for c in ('KSE','gold','tbill')},'| lost rupees',{c:round((q[c]<1).mean(),2) for c in ('KSE','gold')},'| worst',q.min().round(2).to_dict())
y=X[(X.index.month==12)&(X.index.day==24)].pct_change().dropna(); print('\ncalendar-like years to 24 Dec'); print((y*100).round(0).to_string()); print(y[['KSE','gold','tbill']].idxmax(axis=1).value_counts().to_dict())
print('worst fall',{c:round(float((X[c]/X[c].cummax()-1).min()),2) for c in ('KSE','gold')}, 'since Dec 2016',{c:round(float((X[c]['2016-12-24':]/X[c]['2016-12-24':].cummax()-1).min()),2) for c in ('KSE','gold')})
