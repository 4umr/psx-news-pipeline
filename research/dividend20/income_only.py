"""His idea: no growth shares, only dividend payers. Yield floor, review frequency, and mixes with gold / T-bills, 2015-2026."""
src=open('research/plan40/plan.py').read().split('L_, live, _n')[0]; __file__='/home/user/psx-news-pipeline/research/plan40/plan.py'
exec(compile(src,__file__,'exec'))
G0=GW; ms=[m for m in sorted(G0) if m>='2015-01']; NOG={m:{} for m in G0}
def rn(mask,k=1,cap=.2):
    global GW; I=incw(mask); GW=NOG; X=[];n_=[];s_=[]
    for o in range(k):
        out,last={},None
        for i,m in enumerate(ms):
            if last is None or (i-o)%k==0: last=I.get(m,{})
            out[m]=last
        x,s,n=run(out,eq=2.0,capx=cap); X.append(x.fillna(0)); s_.append(s); n_.append(n)
    GW=G0; return X,np.mean(s_),np.mean(n_)
def say(nm,X,s,n):
    f=[(1+x).rolling(60).apply(np.prod,raw=True).dropna()*40 for x in X]; t=pd.concat(f); print(f"{nm:34s} {np.mean([c(x) for x in X]):5.1f}%/yr fall {np.mean([dd(x) for x in X]):4.0f}% | 15-20 {np.mean([c(x[x.index<'2021']) for x in X]):5.1f} 21-26 {np.mean([c(x[x.index>='2021']) for x in X]):5.1f} | 5y 40-> worst {t.min():.0f} 1in10 {t.quantile(.1):.0f} mid {t.median():.0f} | invested {s:.0%} names {n:.1f}")
b=(q0.egx>=0)&q0.lq; print(q0.columns.tolist())
say('income rule, monthly',*rn(q0.v2&b)); say('income rule, every 3 months',*rn(q0.v2&b,3)); say('income rule, every 6 months',*rn(q0.v2&b,6)); say('income rule, yearly',*rn(q0.v2&b,12)); say('income rule cap 25%',*rn(q0.v2&b,3,.25))
GG=GW; x,s,n=run(incw(q0.v2&b),eq=1.0,capx=.12); say('both halves (old plan shares)',[x.fillna(0)],s,n)
pd.to_pickle(rn(q0.v2&b,3)[0],'/tmp/claude-0/s/835112288022/scratchpad/div/inc3.pkl')
