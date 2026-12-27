import sys; sys.path.insert(0,'/tmp/claude-0/s/835112288022/scratchpad/div'); import calc as Q; from calc import *; import final as FN
Q.OV['NATF']={2026:300}; TT=pickle.load(open(D+'ttm.pkl','rb')); VV=FN.V
S=[s for s in FN.S if s!='EPQL']; X=[]
for s in S:
    d=calc(s)
    if s=='SYS':
        e=[np.nan,np.nan]+[q*.2 if y<=2023 else q for y,q in zip(d['Y'][2:],d['eps'][2:])]
        for i,y in enumerate(d['Y']):
            if y<=2021 and e[i]==e[i]: e[i]/=2
        d['eps']=e; d['po']=[a/q if q==q and q>0 else np.nan for a,q in zip(d['dps'],e)]; d['pos']=8; mp=np.nanmedian(d['po']); d['mp']=mp; d['abc']=(d['ttm'],np.mean(d['dps'][-3:]),np.nanmean(e[-5:])*mp); d['N']=min(d['abc']); d['roe']=np.nan; d['g']=0; d['yp']=d['N']*.85/.1; d['ddm']=d['N']/d['ke']; d['max']=min(d['yp'],.75*d['ddm']); d['gap']=d['max']/d['px']-1
    t=float(TT[s][0]); t/=5 if s=='NATF' else 1; d['te']=t; d['cp']=d['ttm']/t; d['st']=d['cp']/.7
    d['sc']=FN.score(d); d['score']=sum(d['sc']); d['ver']=sum(VV[s][y]=='V' for y in d['Y']); X.append(d)
X.sort(key=lambda d:-d['score'])
for d in X: d['verd']='Below' if d['px']<=d['max'] else 'Near' if d['px']<=d['max']*1.1 else 'Above'; d['stv']='Survives' if d['st']<=.85 else 'Tight' if d['st']<=1 else 'Likely cut'
pickle.dump(X,open(D+'out.pkl','wb'))
if __name__=='__main__':
    for i,d in enumerate(X,1):
        why=[]
        for y in d['cy']:
            j=d['Y'].index(y); a,b=d['eps'][j-1],d['eps'][j]; why.append(f"{y}: DPS {d['dps'][j]/d['dps'][j-1]-1:+.0%}, EPS {b/a-1:+.0%}")
        print(i,d['s'],d['tier'],d['ver'],f"{d['score']:.0f}",[round(q) for q in d['sc']],f"c5 {d['c5']:.0%} c10 {d['c9']:.0%} pay {d['cp']:.0%} cov5 {d['cov5']:.2f} px {d['px']} ny {d['ny']:.1%} max {d['max']:.1f} gap {d['gap']:.0%} {d['verd']} stress {d['st']:.0%} {d['stv']} N {d['N']:.2f} abc {[round(float(q),2) for q in d['abc']]} real {(1+d['c9'])/(1+CPI10)-1:.0%}",why)
