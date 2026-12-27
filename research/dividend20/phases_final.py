"""A given mix through every PSX phase since January 2008, with valuations at each turning point and today. Weights come from the command line. Dividends after tax, reinvested."""
import sys,warnings,logging,pickle; warnings.filterwarnings('ignore'); logging.disable(50); sys.path[:0]=['.','research/dividend20']; import pandas as pd,numpy as np
from pipeline import prices,earnings; from pipeline.pf import data
def split(a,pays,face):
    """Like data.split_series, but a drop counts as a bonus / split only when one was announced nearby or it is 20%+; everything else is a dividend and is taxed."""
    a=a.sort_values('date').set_index('date'); f=a.exf.astype(float); prev=a.c.shift(1); pf=pd.Series(1.,index=a.index); ev=[]
    for d in f.index[f<1]:
        near=[x for x in pays if abs((x['ex']-d).days)<=6]; bn=[x for x in near if x['bonus'] or x['right']]; k=1.
        if bn: x=bn[0]; k=min(1.,f[d]/max(.5,1-x['div']/100*face/prev[d]))
        elif f[d]<.80: k=f[d]
        pf[d]=k
        if k<1: ev.append(dict(date=d,factor=k,kind='capital'))
    t=f[::-1].cumprod()[::-1].shift(-1).fillna(1.); q=pf[::-1].cumprod()[::-1].shift(-1).fillna(1.); return a.c*t,a.c*q,ev
D='/tmp/claude-0/s/835112288022/scratchpad/div/long/'; W={k:float(v) for k,v in (x.split('=') for x in sys.argv[1:])}; SH=[s for s in W if s!='TB']; EQ=[s for s in SH if s!='GOLD']; TOT=sum(W.values()); ws=sum(W[s] for s in SH)
NOW=dict(POL=702.34,BAFL=58.30,HUBC=207.30,APL=563.45,OLPL=45.51); FACE=dict(OLPL=10); E=pd.Timestamp('2026-12-24'); dd=pd.date_range('2008-01-02',E)
TR,PR,FAC,EPS={}, {}, {}, {}
for s in EQ:
    df,pay=pickle.load(open(D+s+'.pkl','rb')); a=prices.adjust(df); t,p,ev=split(a,pay,FACE.get(s,10)); rt,rp=t.pct_change().fillna(0),p.pct_change().fillna(0); tax=.075 if s=='HUBC' else .15; dv=(rt-rp).where(lambda x:x.abs()>1e-9,0)
    if s=='BAFL': dv[pd.Timestamp('2026-05-05'):pd.Timestamp('2026-05-05')]*=.5
    n=(1+rp+dv*(1-tax)).cumprod(); f=lambda x:x[~x.index.duplicated()].reindex(dd).ffill().bfill(); last=p.index[p.index<=E][-1]
    TR[s]=f(n); PR[s]=f(p/p[last]*NOW[s]); raw=a.set_index('date').c; FAC[s]=f(p/raw/(p[last]/raw[last])); 
    big=[(str(d)[:10],round(float(x),2)) for d,x in rp.items() if abs(x)>.16]; print(s,'price jumps left',big[:6],'capital events',[(str(e['date'])[:10],round(e['factor'],2)) for e in ev if e['kind']=='capital'][-8:])
    for _ in range(4):
        c=earnings.company(s)
        if c is not None: break
    c=c.dropna(subset=['ttm']); e=pd.Series(c.ttm.values,index=pd.to_datetime(c.date)); e=e[~e.index.duplicated(keep='last')].sort_index()
    EPS[s]=e; F=pickle.load(open(D+s+'_f.pkl','rb')); EPS[s+'_f']=F
    print('  first ttm',str(e.index[0])[:10],round(e.iloc[0],2))
if 'GOLD' in W:
    g_,u=(pd.read_pickle(D+x) for x in('GC.pkl','PK.pkl')); u[u.index>='2026-12-19']=276.11; r=(g_.reindex(dd).ffill()*u.reindex(dd).ffill()).bfill(); TR['GOLD']=PR['GOLD']=r; EPS['GOLD']=pd.Series(dtype=float); EPS['GOLD_f']={'years':[],'rows':{}}; FAC['GOLD']=r*0+1
K=pickle.load(open(D+'idx.pkl','rb')); K.index=pd.to_datetime(K.index); K=K[~K.index.duplicated()].reindex(dd).ffill().bfill()
sch=pd.Series({pd.Timestamp(d):r for d,r in data.POLICY}).sort_index(); pol=sch.reindex(dd,method='ffill'); TB=(1+pol/100*.85).pow(1/365.25).cumprod()
Y={2007:64.8,2008:77.9,2009:88.5,2010:100,2011:111.9,2012:122.8,2013:132.2,2014:141.7,2015:145.3,2016:150.8,2017:156.9,2018:164.9,2019:182.3,2020:200.1,2021:219.1,2022:262.6,2023:343.4,2024:386.8,2025:400.5}
c=pd.Series({pd.Timestamp(f'{y}-07-01'):np.log(v) for y,v in Y.items()}); c[pd.Timestamp('2026-11-30')]=np.log(400.5)+.021+np.log(1.097); c[E]=c[pd.Timestamp('2026-11-30')]+.005; C=np.exp(c.sort_index().reindex(dd.union(c.index)).interpolate('time')).reindex(dd)
def g(a,b): return (sum(W[s]*TR[s][b]/TR[s][a] for s in SH)+W['TB']*TB[b]/TB[a])/TOT, sum(W[s]*TR[s][b]/TR[s][a] for s in SH)/ws
Pz=[('2008 crash','2008-04-18','2009-01-26'),('Long bull','2009-01-26','2017-05-24'),('2017-19 bust','2017-05-24','2019-08-16'),('Rebound','2019-08-16','2020-01-13'),('COVID crash','2020-01-13','2020-03-25'),('COVID recovery','2020-03-25','2021-06-14'),('2021-23 slide','2021-06-14','2023-01-17'),('Bull run','2023-01-17','2026-01-23'),('2026 fall','2026-01-23','2026-12-24')]
print('\nPHASES total return'); 
for n,a,b in Pz:
    a,b=map(pd.Timestamp,(a,b)); p,s_=g(a,b); y=(b-a).days/365.25; print(f'{n:15s} {y:4.1f}y plan {p-1:+7.1%} shares {s_-1:+7.1%} KSE {K[b]/K[a]-1:+7.1%} TB {TB[b]/TB[a]-1:+6.1%} CPI {C[b]/C[a]-1:+6.1%} | a year plan {p**(1/y)-1:+.1%} KSE {(K[b]/K[a])**(1/y)-1:+.1%} | each',{s:f'{TR[s][b]/TR[s][a]-1:+.0%}' for s in SH})
for nm,a in (('since Jan 2008','2008-01-02'),('since Apr 2008 peak','2008-04-18'),('15y','2011-12-24'),('10y','2016-12-24'),('5y','2021-12-24')):
    a=pd.Timestamp(a); y=(E-a).days/365.25; p,_=g(a,E); print(f'{nm:20s} plan {p**(1/y)-1:.1%} KSE {(K[E]/K[a])**(1/y)-1:.1%} TB {(TB[E]/TB[a])**(1/y)-1:.1%} CPI {(C[E]/C[a])**(1/y)-1:.1%}')
# yearly reset to target weights
v=[1.]; yr=[]
for y in range(2008,2027):
    a=pd.Timestamp(f'{y-1}-12-31') if y>2008 else dd[0]; b=min(pd.Timestamp(f'{y}-12-31'),E); yr.append((y,g(a,b)[0]-1,K[b]/K[a]-1,TB[b]/TB[a]-1,C[b]/C[a]-1)); v.append(v[-1]*(1+yr[-1][1]))
yr=pd.DataFrame(yr,columns='y plan kse tb cpi'.split()).set_index('y'); print((yr*100).round(1).T.to_string()); n=(E-dd[0]).days/365.25; print('reset yearly',f"plan {v[-1]**(1/n)-1:.1%}",'years beat CPI',(yr.plan>yr.cpi).sum(),'beat TB',(yr.plan>yr.tb).sum(),'beat KSE',(yr.plan>yr.kse).sum(),'lost',(yr.plan<0).sum(),'of',len(yr))
path=[]; base=1.
for y in range(2008,2027):
    a=pd.Timestamp(f'{y-1}-12-31') if y>2008 else dd[0]; b=min(pd.Timestamp(f'{y}-12-31'),E); i=dd[(dd>=a)&(dd<=b)]; q=(sum(W[s]*TR[s][i]/TR[s][a] for s in SH)+W['TB']*TB[i]/TB[a])/TOT*base; path.append(q if y==2008 else q[1:]); base=q.iloc[-1]
path=pd.concat(path); dr=path/path.cummax()-1; kd=K/K.cummax()-1; print('worst fall plan',f'{dr.min():.0%}',dr.idxmin().date(),'KSE',f'{kd.min():.0%}',kd.idxmin().date())
for y in (1,3,5,7):
    d=int(365.25*y); w=np.array([(path.iloc[i+d]/path.iloc[i],C.iloc[i+d]/C.iloc[i],TB.iloc[i+d]/TB.iloc[i],K.iloc[i+d]/K.iloc[i]) for i in range(0,len(dd)-d,21)]); print(f'{y}y n {len(w)} beat CPI {(w[:,0]>w[:,1]).mean():.0%} TB {(w[:,0]>w[:,2]).mean():.0%} KSE {(w[:,0]>w[:,3]).mean():.0%} lost {(w[:,0]<1).mean():.0%} worst {w[:,0].min():.2f} mid {np.median(w[:,0]):.2f} | KSE beat CPI {(w[:,3]>w[:,1]).mean():.0%} lost {(w[:,3]<1).mean():.0%}')
print('\nVALUATION')
def eps(s,t):
    e=EPS[s]; q=e[e.index<=t]
    if len(q): return q.iloc[-1]*1.0,'ttm'
    F=EPS[s+'_f']; 
    return np.nan,'none'
out={}
for t in ('2008-04-18','2009-01-26','2012-01-02','2017-05-24','2019-08-16','2020-01-13','2020-03-25','2021-06-14','2023-01-17','2026-01-23','2026-12-24'):
    T=pd.Timestamp(t); o={}
    for s in SH:
        x,_=eps(s,T); a=max(T-pd.Timedelta(days=365),dd[0]); yy=(TR[s][T]/TR[s][a])/(PR[s][T]/PR[s][a])-1; o[s]=(round(PR[s][T],1),round(PR[s][T]/x,1) if x==x and x>0 else None,round(yy*100,1))
    pes=[W[s]/o[s][1] for s in SH if o[s][1]]; out[t]=o; print(t,'KSE',round(K[T]),'policy',pol[T],o,'| basket P/E',round(sum(W[s] for s in SH if o[s][1])/sum(pes),1) if pes else None,'yield',round(sum(W[s]*o[s][2] for s in SH)/ws,1))
pickle.dump((out,TR,PR),open(D+'val.pkl','wb')); 
for s in SH:
    F=EPS[s+'_f']; R=F.get('rows',F); k=[x for x in R if str(x).lower() in('eps','earning per share')]; print(s,F['years'][-3:] if 'years' in F else '',R[k[0]][-3:] if k else list(R)[:4],'factor to today 2008-06',round(FAC[s]['2008-06-30'],4),'2008-12',round(FAC[s]['2008-12-31'],4))
