"""The figures used in the reel "Kaun jeeta" (Rs 1 lakh, before tax, zakat and costs, to 24 Dec 2026). Gold = 24k per tola in the local market as
reported that day, KSE-100 total return, T-bills = 3-month bills rolled over (PKRV)."""
END=dict(gold=387136,kse=167226.65)
START={10:dict(gold=[50300],kse=46633.99),5:dict(gold=[117300,120200,125200],kse=None),1:dict(gold=[472862],kse=None)}   # Daily Pakistan 22 Dec 2016; BOL / PakistanPoint / Daily Pakistan 24 Dec 2021; UrduPoint 24 Dec 2025
import pandas as pd
c=pd.read_pickle('data/kse_ohlc.pkl').c.astype(float); START[5]['kse']=c[:'2021-12-24'].iloc[-1]; START[1]['kse']=c[:'2025-12-24'].iloc[-1]
TB={10:3.203,5:2.108,1:1.117}
for y,s in START.items():
    g=[END['gold']/x for x in s['gold']]; k=END['kse']/s['kse']; print(y,'years: gold',[round(x,2) for x in g],'KSE-100',round(k,2),'T-bills',TB[y]); W='gold' if min(g)>max(k,TB[y]) else 'KSE' if k>max(max(g),TB[y]) else 'T-bills' if TB[y]>max(max(g),k) else 'unclear'; print('   winner',W)
