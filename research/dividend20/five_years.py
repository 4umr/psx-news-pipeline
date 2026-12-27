"""5 years only, stay ahead of inflation, most upside: static mixes against glide paths and lock-in rules; and do old companies protect you?"""
src=open('research/dividend20/beat_inflation.py').read().split("M={'T-bills only'")[0]; exec(src)
def path(ix,sh,w,g,mode):
    """one 60-month run -> final multiple. w share weight, g gold, rest T-bills. mode: static | glide (last 18 months shares move to T-bills) | lock (once value >= 1.6x the cost-of-living path at a year end, half of the shares go to T-bills for good) | both"""
    a,b,c_=w,g,1-w-g; cp=1.; locked=False
    for n,t in enumerate(ix):
        a*=1+sh.get(t,0); b*=1+G.get(t,0); c_*=1+tb.get(t,0); cp*=1+ci.get(t,0); T=a+b+c_
        ww=w*(.5 if locked else 1.)
        if mode in('lock','both') and not locked and (n+1)%6==0 and T>=1.5*cp: locked=True; ww=w*.5; a,b,c_=T*ww,T*g,T*(1-ww-g)
        if mode in('glide','both') and n>=42: k_=max(0,(59-n)/18); ww=min(ww,w*k_); a2=min(a,T*ww); c_+=a-a2; a=a2
        elif (n+1)%12==0: a,b,c_=T*ww,T*g,T*(1-ww-g)
    return a+b+c_,cp
def test(nm,sh,w,g,mode,a0,b0):
    ix=[t for t in rk.index if pd.Timestamp(a0)<=t<=pd.Timestamp(b0)]; R=np.array([path(ix[i:i+60],sh,w,g,mode) for i in range(len(ix)-59)]); m,cp=R[:,0],R[:,1]; z=m/cp
    print(f"{nm:30s} {mode:6s} worst {40*m.min():4.0f} | 1in10 {40*np.quantile(m,.1):4.0f} | mid {40*np.median(m):4.0f} ({np.median(m)**.2-1:.0%}) | best10 {40*np.quantile(m,.9):4.0f} | beat CPI {(z>1).mean():4.0%} worst vs CPI {z.min()-1:+.0%} | crore {(40*m>=100).mean():.0%}")
for lab,sh,a0,b0 in (('KSE',rk,'2008-01-01','2026-12-31'),('rule',full,'2015-02-01','2026-11-30')):
    for w,g in ((.3,.15),(.6,.15),(.7,.15),(.7,.2),(.85,.15)):
        for mode in ('static','glide','lock','both'): test(f'{lab} {w:.0%}/{g:.0%} gold',sh,w,g,mode,a0,b0)
