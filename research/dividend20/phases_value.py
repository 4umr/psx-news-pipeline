"""Valuation of the five shares at each market top and bottom, on the figures known that day, and what those valuations would mean at today's profits."""
import sys,warnings,logging,pickle; warnings.filterwarnings('ignore'); logging.disable(50); sys.path[:0]=['.','research/dividend20']; import total_return as TR; from total_return import *; import numpy as np
from pipeline.sources import khi
D2='/tmp/claude-0/s/835112288022/scratchpad/div/long/'; W={k:float(v) for k,v in (x.split('=') for x in sys.argv[2:])}; TOT=float(sys.argv[1]); SUM=sum(W.values()); T0=['2017-05-24','2019-08-16','2020-03-25','2021-06-14','2023-01-17','2026-01-23','2026-12-24']; TX={'HUBC':.075}
H=pd.read_csv('data/history_2010.csv.gz',parse_dates=['date']); from pipeline import earnings; V={}
for s in W:
    TR.h=H[H.sym==s].sort_values('date'); g=nav(s,1.,pd.Timestamp('2010-01-04')); g=g[~g.index.duplicated()]; g0=nav(s,0.,pd.Timestamp('2010-01-04')); g0=g0[~g0.index.duplicated()]; g=g/g.iloc[-1]*PX[s][0]; dv=((g0/g0.shift(1))-(g/g.shift(1)))*g.shift(1); dv=dv.where(dv.abs()>.005,0)
    if s=='BAFL': dv[(dv.index>='2026-05-01')&(dv.index<='2026-05-10')]*=.5
    for _ in range(4):
        c=earnings.company(s)
        if c is not None: break
    c['date']=pd.to_datetime(c.date); 
    for t in T0:
        T=pd.Timestamp(t); q=c[(c.date<=T)&c.eps_q.notna()].sort_values('date').tail(4); e=q.eps_q.sum() if len(q)==4 else np.nan; p=g[:T].iloc[-1]; d=dv[T-pd.Timedelta(days=365):T].sum()*(1-TX.get(s,.15)); V[s,t]=(p,e,p/e,d/p)
        if s in('BAFL','APL') : print(s,t,round(p,1),[(l,round(x,2)) for l,x in zip(q.label,q.eps_q)])
for t in T0:
    pe=SUM/sum(W[s]/V[s,t][2] for s in W); print(t,{s:(round(V[s,t][0],1),round(V[s,t][2],1),f'{V[s,t][3]:.1%}') for s in W},f'basket P/E {pe:.1f} yield {sum(W[s]*V[s,t][3] for s in W)/SUM:.1%}')
NE=dict(POL=122.18,BAFL=11.89,HUBC=39.16,APL=112.94,OLPL=7.81); print('now, normal APL', round(SUM/sum(W[s]/(PX[s][0]/NE[s]) for s in W),1))
def mv(m,f=1.): r={s:m[s]*NE[s]*f/PX[s][0]-1 for s in W}; a=sum(W[s]*r[s] for s in W)/SUM; return r,a
for t in T0[:-1]:
    r,a=mv({s:V[s,t][2] for s in W}); r2,a2=mv({s:V[s,t][2] for s in W},.7); print('if P/E of',t,{s:f'{x:+.0%}' for s,x in r.items()},f'shares {a:+.0%} plan {a*SUM/TOT:+.0%} -> Rs {TOT+SUM*a:.1f} | profits also -30%: shares {a2:+.0%} plan -> {TOT+SUM*a2:.1f}')
    ry={s:V[s,t][3] for s in W}
print('2008, raw figures')
for s in W:
    df,_=pickle.load(open(D2+s+'.pkl','rb')); df=df.sort_values('date').set_index('date').c; F=pickle.load(open(D2+s+'_f.pkl','rb')); R=F.get('rows',F); k=[x for x in R if str(x).lower() in('eps','earning per share')][0]; e=dict(zip(F['years'],R[k])) if 'years' in F else {}
    try: dl=khi.dividends(s); dl=[x for x in dl if '2007-04'<=str(x.get('date') or x.get('ex') or x)[:7]<='2009-07'][:8]
    except Exception as ex: dl=repr(ex)[:80]
    print(s,'Apr 2008',df[:'2008-04-18'].iloc[-1],'Jan 2009',df[:'2009-01-26'].iloc[-1],'EPS',{y:e.get(y) for y in('2008','2009','2010')},'div',dl)
