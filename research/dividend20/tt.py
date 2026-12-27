import sys; sys.path.insert(0,'/tmp/claude-0/s/835112288022/scratchpad/div'); from calc import *
S='MEBL HINOON COLG MARI NATF PNSC SYS PAKT FFC UBL HMB BWCL SINDM NICL POL OGDC DCR MCB ABL EFERT EPQL SPWL KAPCO'.split(); T={}
for s in S:
    x=r[r.sym==s].sort_values('date',ascending=False); a=x[x.eps_cum.notna()]; 
    if not len(a): print(s,'none'); continue
    q=a.iloc[0]; k={'1Q':1,'HY':2,'3Q':3,'9M':3,'FY':4,'CY':4}.get(q.kind,0)
    if k==4: t=q.eps_cum; how=q.label
    else:
        fy=a[a.kind.isin(['FY','CY'])&(a.yy==q.yy-1)]; ly=a[(a.kind==q.kind)&(a.yy==q.yy-1)]
        t=(q.eps_cum+fy.eps_cum.iloc[0]-ly.eps_cum.iloc[0]) if len(fy) and len(ly) else np.nan; how=f"{q.label} {q.eps_cum}+{fy.eps_cum.iloc[0] if len(fy) else '?'}-{ly.eps_cum.iloc[0] if len(ly) else '?'}"
    T[s]=(t,how); d=calc(s); print(s,how,'TTM EPS',None if t!=t else round(float(t),2),'| annual adj',round(float(d['eps'][-1]),2),'| ttm div',round(float(d['ttm']),2))
pickle.dump(T,open(D+'ttm.pkl','wb'))
