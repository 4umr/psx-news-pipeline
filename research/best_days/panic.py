"""Selling in a fall, defined several ways, KSE-100 since 2006, Rs 1 lakh, waiting in cash (or T-bills). Hand check at the end."""
import pandas as pd
c=pd.read_pickle('data/kse_ohlc.pkl').c.astype(float).drop(pd.Timestamp('2024-01-07'),errors='ignore')['2006-01-01':]; bl=pd.read_pickle('data/together.pkl')['bill'].reindex(c.index).ffill().bfill()
def run(c,x,back,cash=None):
    v=1.;inn=True;pk=c.iloc[0];n=0
    for i in range(1,len(c)):
        p=c.iloc[i]
        if inn: v*=p/c.iloc[i-1]; pk=max(pk,p)
        elif cash is not None: v*=cash.iloc[i]/cash.iloc[i-1]
        if inn and p<=pk*(1-x): inn=False; sold=p; low=p; n+=1
        elif not inn:
            low=min(low,p)
            if (back=='old peak' and p>=pk) or (back=='price sold' and p>=sold and i) or (back=='10% off the low' and p>=low*1.1) or (back=='20% off the low' and p>=low*1.2): inn=True; pk=p
    return v,n
if __name__=='__main__':
    print('held all the time',round(c.iloc[-1]/c.iloc[0],1))
    for back in ('old peak','price sold','10% off the low','20% off the low'):
        print(back,'|',' | '.join(f'sell at -{x:.0%}: cash {run(c,x,back)[0]:.1f}, T-bills {run(c,x,back,bl)[0]:.1f} lakh ({run(c,x,back)[1]} sales)' for x in (.10,.15,.20)))
    t=pd.Series([100,90,80,90,100,110.]); assert abs(run(t,.10,'old peak')[0]-.9*1.1)<1e-9
