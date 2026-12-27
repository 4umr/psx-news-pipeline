import sys; sys.path.insert(0,'research/dividend20'); from total_return import *; import numpy as np
from pipeline.pf.data import index_series; from datetime import datetime
S=list(X); 
# second method: price today / price then in today's shares, plus yearly dividends reinvested at the average price of the following spring/autumn
def second(s):
    d=X[s]; x=h[h.sym==s].set_index('date'); f=1.
    for t,b in bon(s):
        if t>=pd.Timestamp('2016-12-20'): f*=1+b
    f*={'NATF':5,'LCI':5,'UBL':2,'SYS':5,'MTL':2}.get(s,1); p0=x.c[x.index>=A].iloc[0]/f; cy=fye(s)=='CY'; m=1.
    for y,v in zip(d['Y'],d['dps']):
        t=pd.Timestamp(y+(1 if cy else 0),3 if cy else 10,20)
        if t<A: continue
        g=1.
        for q,b in bon(s):
            if q>=t: g*=1+b
        for k,(dt,z) in {'NATF':('2026-12-14',5),'UBL':('2025-06-23',2),'SYS':('2025-06-02',5)}.items():
            if s==k and t<pd.Timestamp(dt): g*=z
        w=x.c[(x.index>=t)&(x.index<=t+pd.Timedelta(days=40))]
        if len(w): m*=1+v*.85/(w.mean()/g)
    return m*PX[s][0]/p0,p0
for s in S: 
    a=nav(s); q,p0=second(s); print(f"{s:6} method1 {a.iloc[-1]/a.iloc[0]:.1f}x method2 {q:.1f}x (2016 price in today's shares {p0:.1f})")
x=h[h.sym=='SINDM']; print(x[(x.date>='2016-12-20')&(x.date<='2017-01-05')][['date','c','ref','v']].to_string()); print(x[(x.ref/x.c.shift(1)<.95)][['date','c','ref']].to_string())
# do winners repeat? all liquid stocks: rank of 5-year return 2011-16 vs 2016-21, 2016-21 vs 2021-26 (adjusted for ex-dates)
H=pd.read_csv('data/history_2010.csv.gz',parse_dates=['date']).sort_values(['sym','date']); H['p']=H.groupby('sym').c.shift(1); H['rr']=(H.c/H.ref).where((H.ref/H.p).between(.05,1.05),H.c/H.p); H=H[(H.rr>.5)&(H.rr<2)]; H['val']=H.c*H.v
def ret(a,b): z=H[(H.date>a)&(H.date<=b)]; g=z.groupby('sym'); return np.exp(g.rr.apply(lambda v:np.log(v).sum()))[g.size()>1000]
P=[('2011-12-23','2016-12-23'),('2016-12-23','2021-12-24'),('2021-12-24','2026-12-15')]; Rr=[ret(*p) for p in P]
for i in (0,1):
    a,b=Rr[i],Rr[i+1]; l=H[(H.date>pd.Timestamp(P[i][1])-pd.Timedelta(days=120))&(H.date<=P[i][1])].groupby('sym').val.median(); c=[s for s in a.index if s in b.index and l.get(s,0)>5e6]; a,b=a[c],b[c]; t=a>=a.quantile(.8)
    print('winners repeat?',P[i],'n',len(c),'rank link',round(a.rank().corr(b.rank()),2),'next 5y median: past top fifth',round(b[t].median(),2),'x others',round(b[~t].median(),2),'x; top fifth beating the middle',round((b[t]>b.median()).mean(),2))
k=index_series(datetime(2026,12,27)); k.index=pd.to_datetime(k.index)
B3=['FFC','UBL','HMB']; N=pd.concat({s:nav(s) for s in B3},axis=1).ffill(); N=N/N.iloc[0]; b=N.mean(axis=1)*20; print('basket 3: 20 lac ->',round(b.iloc[-1],1),'CAGR',f'{(b.iloc[-1]/20)**.1-1:.1%}','worst fall',f'{(b/b.cummax()-1).min():.0%}','after 5y',round(b[:"2021-12-24"].iloc[-1],1)); print({y:round(b[:f'{y}-12-24'].iloc[-1],1) for y in range(2017,2027)}); print('index 20 ->',{y:round(20*k[:f'{y}-12-24'].iloc[-1]/k[:A].iloc[-1],1) for y in range(2017,2027)})
for s in B3: d=X[s]; print(s,'net yield',round(d['ny'],4),'income on 20 lac',round(20*d['ny'],2),'EPS cagr',round((d['te']/d['eps'][0])**.1-1,3),'PE then',round(second(s)[1]/d['eps'][0],1),'now',round(d['px']/d['te'],1))
ny=np.mean([X[s]['ny'] for s in B3]); print('basket net yield',ny)
for n,g,pe in (('weak',.03,-.03),('middle',.08,0),('good',.12,.01)):
    t=(1+ny)*(1+g)*(1+pe)-1; print(n,f'{t:.1%}',[round(20*(1+t)**y,1) for y in (1,3,5,10)])
print('inflation need 8/10/11.3%',[round(20*(1+i)**10,1) for i in(.08,.10,.113)],'tbill 11%',round(20*1.11**10,1))
