"""Luck check for model.py: give every company another company's value/price history (same months) and count how often a method still passes."""
import os,sys; sys.path[:0]=['.','research/fair_value']
import numpy as np,pandas as pd
from concurrent.futures import ProcessPoolExecutor as P
import model as M
A,G,V=M.A,M.G,list(M.V); mi=pd.factorize(A.m,sort=True)[0]; si,S=pd.factorize(A.sym); sec=A.sector.values; r=A.r12.values; early=(A.m<'2019').values
pos=np.full((mi.max()+1,len(S)),-1); pos[mi,si]=np.arange(len(A)); X=A[V].values
def rk(a): return pd.Series(a).rank().values
def passes(x,rr,e,co):
    n=0
    for h in (e,~e):
        a,b=x[h],rr[h]; c,d=a>1/.85,a<1/1.15
        if len(a)<60 or c.sum()<20 or d.sum()<20 or (b[c]>0).mean()<=(b[d]>0).mean() or np.corrcoef(rk(a),rk(b))[0,1]<=.05: return False
    return len(set(co[x>1/.85]))>=3
def one(seed):
    g=np.random.default_rng(max(seed,0)); out=[]
    for nm,ss in G.items():
        rows=np.where(np.isin(sec,ss)&~np.isnan(r))[0]; names=np.unique(si[rows]); full=np.bincount(si,minlength=len(S)); pool=np.where(full>=60)[0]
        mp=np.arange(len(S)); 
        if seed>=0: mp[names]=g.choice(pool,len(names),replace=False)
        src=pos[mi[rows],mp[si[rows]]]; ok=src>=0
        for j,k in enumerate(V):
            x=np.where(ok,X[src,j],np.nan); u=~np.isnan(x); out.append((nm,k,passes(x[u],r[rows][u],early[rows][u],si[rows][u])))
    return out
if __name__=='__main__':
    real=pd.DataFrame(one(-1),columns=['g','k','p']); print('real passes',int(real.p.sum()),'of',len(real))
    with P(4) as ex: L=pd.concat([pd.DataFrame(o,columns=['g','k','p']) for o in ex.map(one,range(240),chunksize=10)])
    print('random: passes per run',round(L.p.sum()/240,1),'| chance that one method passes in one sector'); t=L.groupby(['g','k']).p.mean().unstack(0); print(t.map(lambda v:f'{v:.0%}').to_string())
    any_=L.assign(run=np.repeat(range(240),len(real))).groupby(['g','run']).p.any().groupby('g').mean(); print('chance that ANY of the 14 passes by luck:',any_.round(2).to_dict())
