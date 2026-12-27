"""Which fair value formula has said something about the next 12 and 36 months? KSE-100 members, month by month, point in time.
Chosen on 2011-2018, checked on 2019 on. Value is per rupee of price: v = fair value / price."""
import sys,pickle,warnings,logging; warnings.filterwarnings('ignore'); logging.disable(50); sys.path[:0]=['.']
import numpy as np,pandas as pd
from pipeline.pf import data
A=pickle.load(open('data/model2_v2.pkl','rb'))['A'].copy(); A['date']=pd.to_datetime(A.date)
pol=pd.Series({pd.Timestamp(d):r for d,r in data.POLICY}).sort_index().reindex(pd.date_range('2008-01-01','2026-12-31'),method='ffill'); A['pol']=pol.reindex(A.date).values/100
C=pickle.load(open('data/kse_cache.pkl','rb')); h=C['h']; P=h.pivot_table(index='date',columns='sym',values='tri',aggfunc='last'); P.index=pd.to_datetime(P.index); P=P.sort_index().ffill(limit=30)
i=P.index.searchsorted(A.date); 
def fwd(n):
    out=np.full(len(A),np.nan); col={s:k for k,s in enumerate(P.columns)}; M=P.values
    for j,(a,s) in enumerate(zip(i,A.sym)):
        if a+n<len(M) and s in col: out[j]=M[a+n,col[s]]/M[a,col[s]]-1
    return out
A['r12']=fwd(248); A['r36']=fwd(744)
print('rows',len(A),A.date.min().date(),A.date.max().date(),'have ep',A.ep.notna().mean().round(2),'bp',A.bp.notna().mean().round(2),'roe5',A.roe5.notna().mean().round(2)); print(A[['ep','bp','y','roe5','pol']].describe().round(3).loc[['min','25%','50%','75%','max']].to_string())
r=A.pol.clip(.09,.16)+.05; roe=(A.ep/A.bp).where(A.bp>0); pay=(A.y/A.ep).where(A.ep>0).clip(0,1)
nroe=(roe.clip(-.2,.6)+(A.roe5/100).clip(-.2,.6))/2; nroe=nroe.where(A.roe5.notna(),roe)
def ri(bp,q,p,r,years=10,cap=.08):
    g=np.minimum(np.minimum((q*(1-p)).clip(0),cap),r-.04); v=bp.copy();b=bp.copy();x=q*(1+g)
    for t in range(1,years+1): v+=(x+(r-x)*(t-1)/years-r)*b/(1+r)**t; b*=1+g
    return v,g
A['v_fade'],g=ri(A.bp,roe,pay,r)                                     # what we use now (returns fade)
A['v_stay']=A.bp*(roe*(1+g)-g)/(r-g)                                 # what we use now (returns stay)
A['v_norm'],gn=ri(A.bp,nroe,pay,r)                                   # same, on a normal year's profit
d=A.y; ddm=0; D=d.copy()                                             # dividends only: 5 years of growth, then 5%
for t in range(1,6): D=D*(1+gn); ddm=ddm+D/(1+r)**t
A['v_ddm']=ddm+D*1.05/(r-.05)/(1+r)**5
A['v_eps']=(nroe*A.bp)/r                                             # normal profit, no growth
A['v_mix']=(A.v_norm+A.v_ddm+A.v_eps)/3
A['v_two']=(A.v_fade+A.v_ddm)/2; A['v_three']=(A.v_fade+A.v_stay+A.v_ddm)/3
A['pay']=pay
A['plain E/P']=A.ep; A['plain dividend yield']=A.y; A['plain B/P']=A.bp
ok=A[A.ep.notna()&A.bp.notna()&(A.bp>0)]; H=[('2011-18',ok[ok.date<'2019']),('2019-25',ok[ok.date>='2019'])]
def ic(x,c,f):
    z=x[[c,f,'m']].dropna(); q=z.groupby('m').apply(lambda k:k[c].corr(k[f],method='spearman') if len(k)>20 else np.nan).dropna(); y=q.groupby(q.index.str[:4]).mean(); return q.mean(),y.mean()/(y.std(ddof=1)/len(y)**.5) if len(y)>2 else np.nan,(y>0).sum(),len(y)
def top(x,c,f):
    z=x[[c,f,'m']].dropna().copy(); z['q']=z.groupby('m')[c].rank(pct=True); z['e']=z[f]-z.groupby('m')[f].transform('median'); t=z[z.q>.8]; b=z[z.q<=.2]; return t.e.mean(),b.e.mean(),(t.e>0).mean()
for f in ('r12','r36'):
    print('\nNEXT',{'r12':'12 months','r36':'36 months'}[f],' rank link (t over years, years positive) | cheapest fifth, dearest fifth against the middle share, share beating it')
    for c in ('v_fade','v_stay','v_norm','v_ddm','v_eps','v_mix','v_two','v_three','plain E/P','plain dividend yield','plain B/P'):
        s=f'{c:22s}'
        for n,x in H: a=ic(x,c,f); b=top(x,c,f); s+=f' {n}: {a[0]:+.2f} (t {a[1]:+.1f}, {a[2]}/{a[3]}) {b[0]:+.0%} {b[1]:+.0%} {b[2]:.0%} |'
        print(s)
A[['sym','date','m','sector','pol','r12','r36']+[c for c in A if c.startswith('v_')]+['ep','bp','y','roe5']].to_pickle('/tmp/claude-0/s/835112288022/scratchpad/fv.pkl')

print('\nhave book value by year',ok.groupby(ok.date.dt.year).size().to_dict())
# level test: does "below fair value" mean anything, and does company health add to it?
T=(1+A.pol)**1-1
def show(nm,x,q):
    z=x[q]; a=z.dropna(subset=['r12']); b=z.dropna(subset=['r36']); m1=x.groupby('m').r12.transform('median').loc[a.index]; m3=x.groupby('m').r36.transform('median').loc[b.index]; yy=(a.r12-m1).groupby(a.date.dt.year).mean()
    print(f"{nm:58s} n {len(a):5d} shares a month {len(a)/max(1,a.m.nunique()):4.1f} | 12m mid {a.r12.median():+.0%} over middle {(a.r12-m1).mean():+.0%} beat it {(a.r12>m1).mean():.0%} made money {(a.r12>0).mean():.0%} years ahead {(yy>0).sum()}/{len(yy)} | 36m a year {((1+b.r36.median())**(1/3)-1):+.0%} beat middle {(b.r36>m3).mean():.0%} lost {(b.r36<0).mean():.0%}")
h1=(ok.pay<=.8)&(ok.pay>0); h2=ok.roe5>=10; h3=ok.fscore>=6; h4=~ok.loss_any.astype(bool); h5=ok.eg>0; score=h1.astype(int)+h2+h3+h4+h5; ok['score']=score
for n,x in (('2011-18',ok[ok.date<'2019']),('2019-25',ok[ok.date>='2019']),('ALL',ok)):
    print('\n',n); v=x.v_two
    show('all',x,v>-9); show('price at least 25% below value',x,v>=1.333); show('price 0 to 25% below value',x,v.between(1,1.333)); show('price above value',x,v<1); show('price 30%+ above value',x,v<.77)
    show('health 4-5 of 5',x,x.score>=4); show('health 0-1 of 5',x,x.score<=1); show('25% below value and health 4-5',x,(v>=1.333)&(x.score>=4)); show('25% below value and health 0-2',x,(v>=1.333)&(x.score<=2)); show('above value and health 4-5',x,(v<1)&(x.score>=4)); show('above value and health 0-2',x,(v<1)&(x.score<=2))
