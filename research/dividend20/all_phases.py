"""Total return (dividends after 15% tax, reinvested) against T-bills after tax: every market phase and every rolling window since 2010."""
import sys; sys.path.insert(0,'research/dividend20'); import total_return as T; from total_return import *; import numpy as np
from multiprocessing import Pool; from datetime import datetime; from pipeline.pf.data import index_series,POLICY
T.h=pd.read_csv('data/history_2010.csv.gz',parse_dates=['date']).sort_values(['sym','date']); A0=pd.Timestamp('2010-01-04'); E=pd.Timestamp('2026-12-24')
k=index_series(datetime(2026,12,27)); k.index=pd.to_datetime(k.index); k=k[(k.index>=A0)&(k.index<=E)]
dd=pd.date_range(A0,E); P=pd.Series({pd.Timestamp(a):v for a,v in POLICY}).sort_index(); P=P.reindex(dd.union(P.index)).ffill().reindex(dd); TB=(1+P*.85/36500).cumprod()
top17=k['2017'].idxmax(); lo19=k['2019'].idxmin(); top21=k['2021'].idxmax(); lo23=k['2023-01':'2023-07'].idxmin(); top=k['2025-06':].idxmax()
PH=[('flat 10-11',A0,pd.Timestamp('2011-12-30')),('bull 12-17',pd.Timestamp('2011-12-30'),top17),('bust 17-19',top17,lo19),('rebound 19-21',lo19,top21),('slide 21-23',top21,lo23),('bull 23-26',lo23,top),('fall 2026',top,E)]
def one(s):
    try:
        n=nav(s,.15,A0)
        if len(n)<250*9: return None
        n=n[~n.index.duplicated()]; bad=(n.pct_change().abs()>.5).sum(); return s,n.reindex(dd).ffill(limit=30),int(bad)
    except Exception as e: return None
if __name__=='__main__':
    for n,a,b in PH: print(n,a.date(),b.date(),'KSE',f'{k[b]/k[:a].iloc[-1] -1 if a>=k.index[0] else k[b]/k.iloc[0]-1:+.0%}','T-bill',f'{TB[b]/TB[a]-1:+.0%}')
    H=T.h; H=H.assign(val=H.c*H.v); liq=H[H.date>='2026-06-15'].groupby('sym').val.median(); L=[s for s in liq[liq>5e6].index if s in PX]; print('liquid',len(L))
    with Pool(4) as p: Q=[q for q in p.map(one,L,chunksize=4) if q]
    print('with 9+ years',len(Q)); K=k.reindex(dd).ffill(); Z=[]
    def roll(n,y,a=None,b=None):
        d=int(365.25*y); r1=(n.shift(-d)/n)[::21]; t=(TB.shift(-d)/TB)[::21]; x=(r1-t).dropna(); x=x[(x.index>=(a or dd[0]))&(x.index+pd.Timedelta(days=d)<=(b or dd[-1]))]; return (x>0).mean() if len(x)>5 else np.nan
    mid=pd.Timestamp('2018-06-30')
    for s,n,bad in Q+[('KSE100',K,0)]:
        ph=[(n[b]/n[a]-1)-(TB[b]/TB[a]-1) if n[a]==n[a] and n[b]==n[b] else np.nan for _,a,b in PH]; ph2=[n[b]/n[a]-1 for _,a,b in PH]
        f=n.dropna(); y=(f.index[-1]-f.index[0]).days/365.25; w=((f.shift(-1826)/f)**.2-1).min()
        Z.append(dict(s=s,bad=bad,yrs=round(y,1),cagr=(f.iloc[-1]/f.iloc[0])**(1/y)-1,win=sum(v>0 for v in ph if v==v),of=sum(v==v for v in ph),r1=roll(n,1),r3=roll(n,3),r5=roll(n,5),worst5=w,mdd=(f/f.cummax()-1).min(),h1=roll(n,3,None,mid),h2=roll(n,3,mid,None),**{q[0]:round(v,2) for q,v in zip(PH,ph2)}))
    Z=pd.DataFrame(Z); Z=Z[Z.bad<=2]  # broken price series left out
    Z.to_pickle(D+'phases.pkl'); pd.set_option('display.width',330,'display.max_columns',40)
    C=Z[Z.s!='KSE100']; print('phases won, count of stocks',C[C.of==7].win.value_counts().sort_index().to_dict(),' median r3',C.r3.median(),'r5',C.r5.median())
    c=C.dropna(subset=['h1','h2']); t=c.h1>=.8; print('persistence: rank link of 3y win share before/after mid-2018',round(c.h1.rank().corr(c.h2.rank()),2),'| after-share for those 80%+ before',round(c.h2[t].mean(),2),'n',t.sum(),'| others',round(c.h2[~t].mean(),2))
    print(Z.sort_values(['r5','r3'],ascending=False).head(32).round(2).to_string()); print(Z[Z.s.isin(['KSE100','POL','UBL','HMB','MCB','APL','BAFL','OGDC','LUCK','HUBC'])].round(2).to_string()); print(Z[Z.win>=6].sort_values('win').round(2).to_string())
