"""What entry rule works for ANY dividend payer (point-in-time KSE-100 members, 2011+), judged on 3 and 5-year total return against inflation and T-bills."""
src=open('research/plan40/plan.py').read().split('def incw(')[0]; __file__='/home/user/psx-news-pipeline/research/plan40/plan.py'
exec(compile(src,__file__,'exec')); sys.path.insert(0,str(ROOT/'research/dividend20'))
W={2010:100,2011:111.9,2012:122.8,2013:132.2,2014:141.7,2015:145.3,2016:150.8,2017:156.9,2018:164.9,2019:182.3,2020:200.1,2021:219.1,2022:262.6,2023:343.4,2024:386.8,2025:400.5}
ci=pd.Series({pd.Period(f'{y}-06','M'):np.log(v) for y,v in W.items()}); ci[pd.Period('2026-11','M')]=np.log(400.5)+.021+np.log(1.097); ci=np.exp(ci.sort_index().resample('M').interpolate())
mr=M.mr.copy(); ms=sorted(mr.columns); L=np.log1p(mr[ms].astype(float).clip(-.95,5)); cum=L.fillna(0).cumsum(axis=1); have=mr[ms].notna().cumsum(axis=1); pos={m:i for i,m in enumerate(ms)}
rf=pd.Series({m:np.log1p(study5.rf_month(m)*.85) for m in ms}).cumsum(); pol={m:study5.rf_month(m)*12 for m in ms}
q=q0[q0.y.notna()&(q0.y>0)].copy(); q['m']=q.m.astype(str).str[:7]; q=q[q.lq&q.m.isin(ms)&q.sym.isin(mr.index)]
for n in (36,60):
    v=[]
    for s,m in zip(q.sym,q.m):
        i=pos[m]; j=i+n
        v.append(np.exp(cum.at[s,ms[j]]-cum.at[s,m]) if j<len(ms) and have.at[s,ms[j]]-have.at[s,m]>=n*.9 else np.nan)
    q[f't{n}']=v; q[f'c{n}']=[ci.get(pd.Period(m,'M')+n,np.nan)/ci.get(pd.Period(m,'M'),np.nan) for m in q.m]; q[f'b{n}']=[np.exp(rf[ms[pos[m]+n]]-rf[m]) if pos[m]+n<len(ms) else np.nan for m in q.m]
q['net']=q.y*.85; q['pay']=q.y*q.pe; q['spread']=q.net-q.m.map(pol)*.85; q['yr']=q.m.str[:4]
def show(nm,k):
    x=q[k]; o=f'{nm:44s} n {len(x):5d} names {x.sym.nunique():3d}'
    for n in (36,60):
        z=x.dropna(subset=[f't{n}',f'c{n}']); 
        if len(z)<25: o+=' | few'; continue
        ok=z[f't{n}']>z[f'c{n}']; o+=f" | {n//12}y beat CPI {ok.mean():.0%} TB {(z[f't{n}']>z[f'b{n}']).mean():.0%} med {z[f't{n}'].median()**(12/n)-1:.1%} lost money {(z[f't{n}']<1).mean():.0%} yrs>50% {(ok.groupby(z.yr).mean()>.5).sum()}/{z.yr.nunique()}"
    print(o)
R=(q.net>=.09)&q.cons.astype(bool)&(q.egx>=0)&(q.pay>0)&(q.pay<.8); q['rule']=R; al=q.y>0
def rate(k,n):
    z=q[k].dropna(subset=[f't{n}',f'c{n}']); ok=z[f't{n}']>z[f'c{n}']; return len(z),z.sym.nunique(),(round(ok.mean(),2) if len(z) else None),(round((z[f't{n}']>z[f'b{n}']).mean(),2) if len(z) else None),round((z[f't{n}']<1).mean(),2) if len(z) else None,(round(z[f't{n}'].median()**(12/n)-1,3) if len(z) else None)
six={'POL','BAFL','HUBC','APL','OLPL','FFC'}
for n in (36,60):
    print(n,'rule',rate(R,n),'all',rate(al,n)); print('  without our six',rate(R&~q.sym.isin(six),n),'all',rate(al&~q.sym.isin(six),n)); 
    for a,b in (('2011','2014'),('2015','2018'),('2019','2023')): print('  starts',a,b,'rule',rate(R&(q.yr>=a)&(q.yr<=b),n),'all',rate(al&(q.yr>=a)&(q.yr<=b),n))
    f=q[R].sort_values('m'); keep=[];last={}
    for ix,sy,m in zip(f.index,f.sym,f.m):
        p_=pos[m]
        if sy not in last or p_-last[sy]>=n: keep.append(ix); last[sy]=p_
    k=q.index.isin(keep); print('  one entry per stock per window',rate(k,n))
    print('  by year',{y:rate(R&(q.yr==y),n)[:3:2] for y in sorted(q.yr.unique())})
for t in (.08,.09,.10): 
    for p in (.7,.8,.9): k=(q.net>=t)&q.cons.astype(bool)&(q.egx>=0)&(q.pay>0)&(q.pay<p); print('net',t,'payout',p,rate(k,60)[:3],rate(k,36)[2])
q[R|q.sym.isin(six)][['sym','m','y','net','pe','pay','egx','rule','t36','c36','b36','t60','c60','b60']].to_csv('/tmp/claude-0/s/835112288022/scratchpad/div/cases.csv',index=False); print(int(R.sum()), sorted(q[R].sym.unique()))
