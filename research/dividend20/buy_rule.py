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
al=q.y>0; show('all payers',al)
for lo,hi in ((0,.04),(.04,.06),(.06,.075),(.075,.09),(.09,.12),(.12,.5)): show(f'net yield {lo:.1%}-{hi:.1%}',(q.net>=lo)&(q.net<hi))
g=q.net>=.09; c_=q.cons.astype(bool); e_=q.egx>=0; p_=q.pay.between(0,.8)
show('9%+ and paid both years',g&c_); show('9%+, both years, profit up',g&c_&e_); show('9%+, both yrs, profit up, payout<80%',g&c_&e_&p_); show('9%+ profit DOWN',g&(q.egx<0)); show('9%+ payout>100%',g&(q.pay>1)); show('9%+ both, up, <80%, not power/chem',g&c_&e_&p_&~q.sector.astype(str).str.upper().str.contains('POWER|CHEM'))
for lo,hi in ((-.2,-.06),(-.06,-.03),(-.03,0),(0,.3)): show(f'net yield minus T-bill {lo:+.0%}..{hi:+.0%}',(q.spread>=lo)&(q.spread<hi))
show('P/E<6 profit up yield 6%+',(q.pe>0)&(q.pe<6)&e_&(q.net>=.06)); show('P/E 6-10 same',(q.pe>=6)&(q.pe<10)&e_&(q.net>=.06)); show('P/B<1 yield 9%+ up',(q.pb<1)&g&e_)
