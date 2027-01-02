"""The plan against KSE-100, KSE-30, KMI-30, PSX Dividend 20, ETFs and equity funds on the same dates.
Dividend 20: no public history, only base 10,000 on 29 Oct 2020 and today's level, so it is rebuilt from the PSX rulebook (top 100 by six-month traded value, dividend in the last year and the year before,
top 20 by trailing yield, weighted by yield, 12% cap, changed 1 June and 1 December) and checked against the real level."""
import json,pickle,io,contextlib,sys; S='/tmp/claude-0/s/835112288022/scratchpad/'
with contextlib.redirect_stdout(io.StringIO()): exec(open(S+'winners.py').read(),globals())
sys.path[:0]=['.','research/dividend20']; t=pd.Timestamp; S='/tmp/claude-0/s/835112288022/scratchpad/'
N_,R,K,TB,C,gold=pickle.load(open(S+'div/etf_cmp.pkl','rb')); six=pd.read_pickle(S+'series.pkl')['TR']
H={k:pd.Series(dict((t(d),c) for d,c in v)).sort_index() for k,v in json.load(open(S+'idx/hist.json')).items()}
# is each index total return? drift against the KSE-100 (known total return), and the reaction on days with heavy ex-dividends in big shares
for n in ('KSE 30','KMI 30'):
    z=pd.concat([H[n].pct_change(),H['KSE 100'].pct_change()],axis=1).dropna(); z.columns=['x','k']; x=(1-h.fd).where(h.fd<1).groupby([h.date,h.sym]).first().unstack(); big=['FFC','OGDC','HUBC','PPL','MCB','UBL','HBL','LUCK','MARI','EFERT','POL','ENGRO','MEBL','BAFL','BAHL','PSO']
    load_=x.reindex(columns=[b for b in big if b in x]).fillna(0).sum(axis=1).reindex(z.index).fillna(0); q=load_>.03; e=z.x-z.k
    b=np.polyfit(load_,e,1)[0]; print(n,'gap to KSE-100 on',int(q.sum()),'heavy ex-dividend days',f"{e[q].mean():.3%}",'other days',f"{e[~q].mean():.3%}",'gap a year from ex days',f"{e[q].sum()/12:.1%}",'slope',round(b,3))
# Dividend 20 copy
def div20(after=0.):
    Y=DYP.reindex(TR.index).ffill(limit=30)
    TVs=h.pivot_table(index='date',columns='sym',values='tv').rolling(125,min_periods=100).mean().reindex(TR.index).ffill(); idx=TR.index; f1=h.fd.where(h.fd<1); d_=(-np.log(h.fd)); w={}; out=[]; v=1.; names={}
    adj=h.assign(x=(h.fd-1).abs()).pivot_table(index='date',columns='sym',values='x').reindex(idx).fillna(0); r=TR.pct_change().fillna(0)-after*adj
    reb=[(idx[idx.searchsorted(t(f'{y}-{a}'),side='right')-1],idx[idx.searchsorted(t(f'{y}-{b}'))]) for y in range(2011,2027) for a,b in (('04-30','06-01'),('10-31','12-01'))]; at_={b:a for a,b in reb}
    for d in idx[idx>=reb[0][1]]:
        if w: g={s:x*(1+r.at[d,s]) for s,x in w.items()}; v*=sum(g.values()); k=sum(g.values()); w={s:x/k for s,x in g.items()}
        if d in at_:
            a=at_[d]; p1=Y.loc[a]; pv=Y.loc[idx[max(0,idx.searchsorted(a-pd.DateOffset(years=1)))]]; pv2=Y.loc[idx[max(0,idx.searchsorted(a-pd.DateOffset(years=2)))]]
            liq=TVs.loc[a].nlargest(100).index; c_=[s for s in liq if p1.get(s,0)>.005 and (pv.get(s,0)>.005 or pv2.get(s,0)>.005)]; y=p1[c_].nlargest(20); q=y/y.sum()
            for _ in range(30): over=q>.12; ex=(q[over]-.12).sum(); q[over]=.12; q[~over]+=ex*q[~over]/q[~over].sum()
            w=q.to_dict(); names[d]=sorted(w)
        out.append((d,v))
    return pd.Series(dict(out)),names
D0,nm=div20(); D1,_=div20(.15); a=D0.index[D0.index.searchsorted(t('2020-10-29'))]; e=D0.index[-1]; y=(e-a).days/365.25
print('REAL Dividend 20 77,913 / 10,000 = x7.79 a year',round((7.7913)**(1/((t('2026-12-30')-t('2020-10-29')).days/365.25))-1,3),'| copy x',round(D0[e]/D0[a],2),round((D0[e]/D0[a])**(1/y)-1,3),'after 15% dividend tax',round((D1[e]/D1[a])**(1/y)-1,3)); print('copy members now',nm[max(nm)])
E=t('2026-12-24'); I=pd.date_range('2012-03-31',E); fl=lambda s:s[~s.index.duplicated()].sort_index().reindex(s.index.union(I)).ffill().reindex(I)
def mix(parts,wts):
    z=pd.concat([fl(p).pct_change().fillna(0) for p in parts],axis=1).values; g=np.array(wts,float); o=[]
    for j,rw in enumerate(z):
        g=g*(1+rw)
        if j and j%365==0: g=g.sum()*np.array(wts)
        o.append(g.sum())
    return pd.Series(o,index=I)
W=dict(POL=6,BAFL=6,HUBC=6,APL=5,OLPL=3,FFC=4)
L={'PLAN: rules 75 / T-bills 15 / gold 10':mix([R,TB,gold],[.75,.15,.10]),'rules, shares only':fl(R),'today\'s six 75/15/10 (hindsight)':mix([six[s] for s in W]+[TB,gold],[w/40 for w in W.values()]+[.15,.10]),
 'PSX Dividend 20 copy, no tax':fl(D0),'PSX Dividend 20 copy, dividend tax':fl(D1),'KSE-100':fl(K),'KSE-30 as published':fl(H['KSE 30']),'KMI-30':fl(H['KMI 30']),'NIT ETF':fl(N_['NITGETF']),'UBL ETF':fl(N_['UBLPETF']),'Meezan ETF':fl(N_['MZNPETF']),'NBP ETF':fl(N_['NBPGETF']),'T-bills':fl(TB),'inflation':fl(C)}
P_=(('10y','2016-12-24'),('5y','2021-12-24'),('3y','2023-12-24'),('2y','2024-12-24'),('1y','2025-12-24'),('since Oct20','2020-10-29'),('2012-26','2012-03-31'))
print(f"\n{'a year':38s}"+''.join(f'{n:>12s}' for n,_ in P_)+'   worst fall 10y  beat CPI 5y  worst 5y  mid 5y')
for n,s in L.items():
    c=''
    for _,b in P_:
        b=t(b); y=(E-b).days/365.25; c+=f"{(s[E]/s[b])**(1/y)-1:12.1%}" if s[b]==s[b] else f"{'-':>12s}"
    z=s[t('2016-12-24'):]; m=[(s[x+pd.DateOffset(years=5)]/s[x],L['inflation'][x+pd.DateOffset(years=5)]/L['inflation'][x]) for x in pd.date_range('2012-04-01','2021-12-01',freq='MS') if s[x]==s[x]]
    print(f"{n:38s}{c}   {(z/z.cummax()-1).min():8.0%}"+(f"   {np.mean([p>q for p,q in m]):8.0%} {min(p for p,_ in m)**.2-1:8.1%} {np.median([p for p,_ in m])**.2-1:8.1%} n{len(m)}" if len(m)>60 else ''))
for nme,b,e_ in (('2015-19','2014-12-31','2019-12-31'),('2020-22','2019-12-31','2022-12-31'),('2023-26','2022-12-31','2026-12-24'),('fall 2017-19','2017-05-24','2019-08-16'),('fall 2021-23','2021-06-14','2023-01-17'),('fall 2026','2026-01-23','2026-12-24')):
    print(nme,{n[:22]:f"{L[n][t(e_)]/L[n][t(b)]-1:+.0%}" for n in L if L[n][t(b)]==L[n][t(b)]})
# equity funds, their own published 1/2/3-year returns to 11 Dec 2026 (after fees, before the investor's tax)
F=pd.DataFrame(json.load(open(S+'funds.json'))); q=F[F.category.str.contains('Equity|Index Tracker')&~F.category.str.contains('VPS')&~F.fund.str.contains('Fixed|Munafa|Stable|Income Growth|HBL Growth|HBL Investment')]
for col,yr in (('y2',2),('y3',3)):
    z=q[q[col]!=0].set_index('fund')[col].sort_values(ascending=False); b=t('2026-12-11')-pd.DateOffset(years=yr); g=lambda s:(s[t('2026-12-11')]/s[b]-1)*100
    print(f"\nFUNDS {yr}y to 11 Dec: n {len(z)} median {z.median():.0f}% best {z.index[0]} {z.iloc[0]:.0f}% 2nd {z.index[1]} {z.iloc[1]:.0f}% worst {z.iloc[-1]:.0f}%"); print({n[:30]:(round(g(s)),f"ahead of {int((z<g(s)).sum())}/{len(z)}") for n,s in L.items() if s[b]==s[b]})
