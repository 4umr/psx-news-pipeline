"""How many shares are enough on PSX? Random equal portfolios from the KSE-100 members of that day, bought at each quarter start 2012-2025 and held one year, total return.
Also: five shares of one sector against five shares of five different sectors. Missing prices at the end (suspended) count at the last price."""
import io,contextlib,numpy as np,pandas as pd
with contextlib.redirect_stdout(io.StringIO()): exec(open('/tmp/claude-0/s/835112288022/scratchpad/winners.py').read(),globals())
F=pd.read_pickle('data/fair_panel.pkl')[['sym','m','sector']]; F['m']=F.m.astype(str); rng=np.random.default_rng(7); T=TR.ffill()
days=[d for d in pd.date_range('2011-12-31','2025-12-31',freq='QE')]; B=[]
for d in days:
    a=TR.index[TR.index.searchsorted(d,side='right')-1]; e=TR.index[min(len(TR)-1,TR.index.searchsorted(a+pd.DateOffset(years=1)))]
    m=F[F.m==a.strftime('%Y-%m')].drop_duplicates('sym').set_index('sym').sector; s=[x for x in m.index if x in TR and TR.at[a,x]==TR.at[a,x]]
    if len(s)<40: continue
    path=(T.loc[a:e,s]/T.loc[a,s]).values; B.append((a,path,m[s].values))
print('start dates',len(B),B[0][0].date(),B[-1][0].date(),'members',np.mean([len(x[2]) for x in B]).round())
def stat(R,W): R=np.array(R);W=np.array(W); return f"average {R.mean()-1:+.0%} middle {np.median(R)-1:+.0%} | 1 in 10 worst {np.quantile(R,.1)-1:+.0%} 1 in 10 best {np.quantile(R,.9)-1:+.0%} | lost 30%+ {(R<=.7).mean():.1%} | lost money {(R<1).mean():.0%} | was 30%+ down at some point {(W<=.7).mean():.0%}"
for n in (1,2,3,5,8,10,15,20,30):
    R=[];W=[]
    for a,p,s in B:
        for _ in range(60): q=p[:,rng.choice(p.shape[1],n,replace=False)].mean(1); R.append(q[-1]); W.append(q.min())
    print(f'{n:2d} shares',stat(R,W))
g=lambda s:'BANK' if 'BANK' in s.upper() else s
for nm,f in (('5 shares, ONE sector','one'),('5 banks','bank'),('5 shares, FIVE sectors','five')):
    R=[];W=[]
    for a,p,s in B:
        u=pd.Series(s); c=u.value_counts(); ok=[k for k in c.index if c[k]>=5 and (f!='bank' or 'BANK' in str(k).upper())]
        for _ in range(60):
            if f=='five': ks=rng.choice(c.index.values,5,replace=False); i=[rng.choice(np.where(s==k)[0]) for k in ks]
            else:
                if not ok: break
                k=rng.choice(ok); i=rng.choice(np.where(s==k)[0],5,replace=False)
            q=p[:,i].mean(1); R.append(q[-1]); W.append(q.min())
    print(nm,len(R),stat(R,W))
print('\nby sector, every member held equally or five at random:')
for key in ('CEMENT','BANK','FERTILIZER','TEXTILE COMPOSITE','OIL & GAS EXPLORATION','OIL & GAS MARKETING','POWER','TECHNOLOGY','PHARMA'):
    R=[];W=[]
    for a,p,s in B:
        i0=np.where(pd.Series(s).astype(str).str.upper().str.contains(key,regex=False))[0]
        if len(i0)<5: continue
        for _ in range(60): q=p[:,rng.choice(i0,5,replace=False)].mean(1); R.append(q[-1]); W.append(q.min())
    if R: print(f'5 {key}',len(R)//60,'starts',stat(R,W))
print('\nrepeat with other random draws (30%+ down at some point):')
for seed in (11,23,37):
    rng=np.random.default_rng(seed); print(seed,{n:f"{np.mean([p[:,rng.choice(p.shape[1],n,replace=False)].mean(1).min()<=.7 for a,p,s in B for _ in range(150)]):.1%}" for n in (1,2,5,10,20)})
