"""The live growth engine as the 'fast grower' part of the dividend plan, its list reviewed every 3, 6 or 12 months (all start offsets averaged).
Income rule = review_points.run(cap .15, trim). Quarter-end values 2015-2026, mix reset once a year. Growth scores are walk-forward."""
s=open('research/dividend20/review_often.py').read(); s=s[:s.index("for k in (1,3,6,12):")]; __file__='x'; exec(compile(s,'ro','exec'))
import importlib,numpy as np,pandas as pd,sys; run_g,hold_g,G_=run,hold,dict(G0)
sys.path[:0]=['.','research/dividend20']; import growers as GR; ix,TB,K,C=GR.ix,GR.TB,GR.K,GR.C
S=pd.read_pickle('/tmp/claude-0/s/835112288022/scratchpad/series.pkl'); T=S['TR'] if isinstance(S,dict) else S; gold=(T['GOLD'] if 'GOLD' in getattr(T,'columns',[]) else S['GOLD']).reindex(GR.dd,method='ffill').reindex(ix).ffill()
def eng(k,o,cap=.12,drop=()):
    global GW
    W=hold_g(G_,k,o); W={m:{a:b for a,b in w.items() if a not in drop} for m,w in W.items()}; W={m:{a:1/len(w) for a in w} for m,w in W.items()}; GW=W; x,_,n=run_g({m:{} for m in ms},eq=2.0,capx=cap)
    nm=[set(W[m]) for m in ms]; v=(1+x.fillna(0)).cumprod(); v.index=pd.PeriodIndex(v.index,freq='M').to_timestamp('M')
    return v.reindex(ix,method='ffill').fillna(1.0),np.mean([len(b-a) for a,b in zip(nm,nm[1:])])*12,n
base=GR.RV.run(cap=.15,trim=True).v.reindex(ix)
def mix(gv,w):
    R=pd.DataFrame({'i':base,'g':gv,'t':TB[ix],'o':gold}).pct_change().fillna(0); h=np.array(w,float); out=[]
    for j,r in enumerate(R.values):
        h=h*(1+r)
        if j%4==0: h=h.sum()*np.array(w)
        out.append(h.sum())
    return pd.Series(out,index=ix)
GR.line('income rule alone',base); GR.line('KSE-100',K[ix]); E={}
for k in (3,6,12):
    L=[eng(k,o) for o in range(0,k,1 if k<6 else 2 if k<12 else 3)]; E[k]=[l[0] for l in L]
    a=[GR.ann(l[0]) for l in L]; GR.line(f'growth engine, every {k} months (mean path)',pd.concat(E[k],axis=1).mean(axis=1),f"range {min(a):.0%}-{max(a):.0%} new/yr {np.mean([l[1] for l in L]):.0f} held {np.mean([l[2] for l in L]):.0f}")
for w in ((.75,0,.15,.10),(.60,.15,.15,.10),(.50,.25,.15,.10),(.40,.35,.15,.10),(.50,.30,.10,.10)):
    for k in (6,12):
        if w[1]==0 and k==12: continue
        X_=[mix(e,w) for e in E[k]]; GR.line(f"mix {'/'.join(f'{x*100:.0f}' for x in w)} engine {k}m",pd.concat(X_,axis=1).mean(axis=1),f"range {min(GR.ann(x) for x in X_):.1%}-{max(GR.ann(x) for x in X_):.1%}")
g=pd.concat(E[6],axis=1).mean(axis=1); print('by year',{y:(f"inc {a:+.0%}",f"eng {b:+.0%}") for y,a,b in [(d.year,base[d]/base[p]-1,g[d]/g[p]-1) for p,d in zip(ix[::4],ix[4::4])]})
print('correlation of quarterly moves',round(base.pct_change().corr(g.pct_change()),2)); print('latest list',{m:sorted(G_[m]) for m in ms[-3:]})
