import pickle,pandas as pd,numpy as np
D='/tmp/claude-0/s/835112288022/scratchpad/div/'; o,L,cand=pickle.load(open(D+'s1.pkl','rb'))
r=pd.read_csv('data/results.csv.gz',parse_dates=['date']); r=r.drop_duplicates(['sym','date','label'])
def fye(s):
    x=r[(r.sym==s)&r.kind.isin(['CY','FY'])&(r.date>='2017')]; k=(x.kind=='CY').sum(); return 'CY' if k>len(x)/2 else 'FY'
def ann(s):
    x=r[(r.sym==s)&(r['div'].fillna(0)>0)]; return x.groupby('yy')['div'].sum().to_dict()
if __name__=='__main__':
    x=r[(r.date>='2016-07-01')&(r['div'].fillna(0)>0)]; y=x.groupby('sym').yy.nunique()
    print('near misses', [(s,int(y.get(s,0)),round(L[s]/1e6,1)) for s in L.index if L[s]>=5e6 and s not in cand and y.get(s,0)>=6])
    for s in cand:
        k={d['year']:d['cash_pct'] or 0 for d in o[s]}; a=ann(s); f=fye(s); Y=range(2016,2026) if f=='CY' else range(2017,2027)
        bad=[]; both0=[]
        for q in Y:
            u,v=k.get(q),a.get(q-2000.0,0)
            if not u and not v: both0.append(q)
            elif abs((u or 0)-v)>.6: bad.append((q,u,round(v,1)))
        if len(both0)<=0: print('PASS',s,f,'conflicts',bad)
        elif len(both0)<=2: print('  no ',s,f,'none in both',both0)
