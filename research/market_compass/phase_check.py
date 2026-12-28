"""Try to break the phase finding of index_rules.py: every episode, other settings, both halves, a placebo (yields shifted in
time), and as a rule with real money (out of shares only while the index is under its 200-day average AND T-bill yields are up)."""
import sys,warnings; warnings.filterwarnings('ignore')
import numpy as np,pandas as pd
K=pd.read_pickle('data/kse_ohlc.pkl'); c=K.c.astype(float); r=c.pct_change(); print('suspicious days'); 
for d in r[r.abs()>.0751].index: i=c.index.get_loc(d); print('  ',[(str(x.date()),round(y)) for x,y in c.iloc[i-2:i+3].items()])
g=pd.Series(c.index[1:]-c.index[:-1],index=c.index[1:]); print('gaps',[(str(d.date()),x.days) for d,x in g[g>pd.Timedelta(days=8)].items()])
bad=[d for d in r[r.abs()>.0751].index if abs(c.iloc[min(len(c)-1,c.index.get_loc(d)+1)]/c.iloc[c.index.get_loc(d)-1]-1)<.05]; c=c.drop(bad); print('dropped',[str(d.date()) for d in bad])
raw=pd.read_pickle(sys.argv[1])['3m'].dropna()/100; tb=raw.reindex(c.index).ffill(); r=c.pct_change()
bill=(1+tb.fillna(0)/365).pow(pd.Series(c.index,index=c.index).diff().dt.days.fillna(0)).cumprod()
def ph(lb=124,th=.005,ma=200,t=tb): m=c.rolling(ma).mean(); d=(t-t.shift(lb)).round(8); return (c<m)&m.notna(), d>=th, d<=-th, d.notna()&m.notna()
def fw(n): return c.shift(-n)/c-1
def cases(m,n):
    i=-10**9;o=[]
    for j,b in enumerate(m.to_numpy()):
        if b and j-i>=n: o.append(j);i=j
    return o
dn,up,fa,ok=ph(); six=fw(124)
print('\nepisodes: under the 200-day AND yields up 0.5+ (one entry per 6 months)')
for j in cases(dn&up&ok,124): x=six.iloc[j]; print('  ',c.index[j].date(),f'yield {tb.iloc[j]*100:.1f}% ({(tb.iloc[j]-tb.iloc[j-124])*100:+.1f})  index after 6 months {x:+.1%}, T-bills {bill.iloc[min(len(c)-1,j+124)]/bill.iloc[j]-1:+.1%}' if x==x else f'yield {tb.iloc[j]*100:.1f}% running, so far {c.iloc[-1]/c.iloc[j]-1:+.1%}')
print('episodes: yields down 0.5+ (any trend)')
for j in cases(fa&ok,124): x=six.iloc[j]; print('  ',c.index[j].date(),'under' if dn.iloc[j] else 'over',f'{x:+.1%}' if x==x else 'running')
print('\nother settings: 6-month result, middle and share up: bad phase | yields falling | all other days')
for lb,th,ma in ((62,.005,200),(124,.0025,200),(124,.005,200),(124,.01,200),(248,.005,200),(124,.005,150),(124,.005,250)):
    a,u,f_,k=ph(lb,th,ma); o=[]
    for m in (a&u&k,f_&k,k&~(a&u)&~f_): x=six[m].dropna(); o.append(f'{x.median():+6.1%} {(x>0).mean():4.0%} n{len(cases(m&six.notna(),124)):2d}')
    print(f'  yields over {lb//21} months, {th*100:.2f} points, {ma}-day: ',' | '.join(o))
print('halves (6 months)'); 
for a,b in (('2006','2015'),('2016','2026')):
    s=pd.Series(c.index,index=c.index).between(a,b+'-12-31'); print('  ',a,b,' | '.join(f'{n}: {six[m&s].median():+.1%} up {(six[m&s].dropna()>0).mean():.0%} n{len(cases(m&s&six.notna(),124))}' for n,m in (('bad phase',dn&up&ok),('falling',fa&ok),('other',ok&~(dn&up)&~fa))))
Z=ok&(c.index>='2006-07-15')
def money(out,cost=.005):   # signal at the close, traded at the next close; cost per switch of the whole amount
    w=(~out).shift(2).fillna(True); x=pd.Series(np.where(w,r,bill.pct_change()),index=c.index)-(w!=w.shift())*cost; return x,int((w!=w.shift())[Z].sum()),w
def st(x): x=(1+x[Z].fillna(0)).cumprod(); y=(x.index[-1]-x.index[0]).days/365.25; return f'{x.iloc[-1]**(1/y)-1:6.1%} a year, worst fall {(x/x.cummax()-1).min():.0%}'
print('\nas a rule, 0.5% cost a switch'); print('  hold the index always          ',st(r)); print('  T-bills always                 ',st(bill.pct_change()))
for n,o in (('out while under the 200-day',dn),('out while yields are up 0.5',up),('OUT ONLY WHEN BOTH',dn&up)): x,k,w=money(o); print(f'  {n:31s}',st(x),'switches',k,f'in shares {w[Z].mean():.0%}')
def monthly(out):   # looked at on the last session of each month only
    q=out.groupby(out.index.to_period('M')).last(); return pd.Series(q.reindex(out.index.to_period('M')).to_numpy(),index=out.index).where(pd.Series(out.index.to_period('M'),index=out.index)!=pd.Series(out.index.to_period('M'),index=out.index).shift(-1)).ffill().fillna(False).astype(bool)
Mo=monthly(dn&up); x,k,w=money(Mo); print('  both, checked once a month     ',st(x),'switches',k,f'in shares {w[Z].mean():.0%}')
for a,b in (('2006','2012'),('2013','2019'),('2020','2026')):
    f=lambda q:(1+q[Z][a:b]).prod()**(1/((min(c.index[-1],pd.Timestamp(b+'-12-31'))-max(pd.Timestamp('2006-07-15'),pd.Timestamp(a+'-01-01'))).days/365.25))-1; print('    ',a,b,f'index {f(r):.1%} | monthly rule {f(x):.1%} | T-bills {f(bill.pct_change()):.1%}')
for lb,th,ma in ((62,.005,200),(124,.0025,200),(124,.01,200),(248,.005,200),(124,.005,150),(124,.005,250)): a,u,_,_=ph(lb,th,ma); x2,k2,_=money(monthly(a&u)); print(f'      monthly, {lb//21} months, {th*100:.2f}, {ma}-day:',st(x2),'switches',k2)
rng=np.random.default_rng(7); base=six[dn&up&ok].median(); fb=six[fa&ok].median(); xs=(1+x[Z].fillna(0)).prod(); A=[];B_=[];M=[]; t0=tb.dropna()
for s in rng.integers(300,len(t0)-300,400):
    t=pd.Series(np.roll(t0.to_numpy(),s),index=t0.index).reindex(c.index); a,u,f2,k_=ph(t=t); A.append(six[a&u&k_].median()); B_.append(six[f2&k_].median()); M.append((1+money(monthly(a&u))[0][Z].fillna(0)).prod())
print(f'\nplacebo (yields moved in time, 400 tries): bad phase as weak as {base:+.1%} in {np.mean(np.array(A)<=base):.1%}, falling as strong as {fb:+.1%} in {np.mean(np.array(B_)>=fb):.1%}, rule as good in {np.mean(np.array(M)>=xs):.1%}')
d=(tb-tb.shift(124)).round(8); print('today',c.index[-1].date(),'under 200-day',bool(dn.iloc[-1]),'yield now',round(tb.iloc[-1]*100,2),'six months ago',round(tb.iloc[-125]*100,2),'phase since',c.index[-1] if not (dn&up).iloc[-1] else [str(q.date()) for q,z in (dn&up).tail(120).items() if z][:1],'days in it of last 60',int((dn&up).tail(60).sum()))
