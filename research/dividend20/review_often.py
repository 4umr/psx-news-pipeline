"""Does the share list have to change every month? Same two-half rules, list reviewed every 1 / 3 / 6 / 12 months (all start offsets averaged)."""
src=open('research/plan40/plan.py').read().split('L_, live, _n')[0]; __file__='/home/user/psx-news-pipeline/research/plan40/plan.py'
exec(compile(src,__file__,'exec'))
I0=incw(q0.v2&(q0.egx>=0)&q0.lq); G0=GW; ms=sorted(set(I0)&set(G0)); ms=[m for m in ms if m>='2015-01']
def hold(W,k,o):
    out,last={},None
    for i,m in enumerate(ms):
        if last is None or (i-o)%k==0: last=W[m]
        out[m]=last
    return out
for k in (1,3,6,12):
    A_=[];N_=[]
    for o in range(k):
        iw=hold(I0,k,o); GW=hold(G0,k,o); x,s,n=run(iw,eq=1.0,capx=.12); A_.append(x.fillna(0))
        nm=[set(iw[m])|set(GW[m]) for m in ms]; N_.append(np.mean([len(b-a) for a,b in zip(nm,nm[1:])])*12)
    f=[((1+x).rolling(60).apply(np.prod,raw=True).dropna()) for x in A_]
    print(f"every {k:2d} months: {np.mean([c(x) for x in A_]):.1f}%/yr (range {min(c(x) for x in A_):.1f} to {max(c(x) for x in A_):.1f}) worst fall {np.mean([dd(x) for x in A_]):.0f}% | 2015-20 {np.mean([c(x[x.index<'2021']) for x in A_]):.1f} | worst 5y x{np.mean([y.min() for y in f]):.2f} median x{np.mean([y.median() for y in f]):.2f} | new names a year {np.mean(N_):.0f}, held {n:.0f}")
