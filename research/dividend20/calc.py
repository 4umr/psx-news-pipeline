import sys,pickle,gzip,csv,json; sys.path.insert(0,'.'); D='/tmp/claude-0/s/835112288022/scratchpad/div/'; sys.path.insert(0,D)
import pandas as pd,numpy as np
from s2 import o,L,r,fye
R=pickle.load(open(D+'s3.pkl','rb')); PX={x['sym']:(float(x['c']),x['name']) for x in csv.DictReader(gzip.open(D+'px.gz','rt'))}
FACE=dict(NATF=1,LCI=2,UBL=5,SYS=2,SRVI=1,MTL=5,SPEL=5,THALL=5)
OV={'APL':{2021:270,2022:450,2023:275},'BWCL':{2020:30},'BIFO':{2020:40},'INDU':{2026:1950},'NATF':{2026:600},'NPL':{2021:15},'SPEL':{2023:15},'SPWL':{2024:12.5},'FATIMA':{2019:20},'EPQL':{2019:30},'SNGP':{2018:70.5,2023:45,2024:75,2025:30}}
BANK='ABL BAHL HBL HMB MCB MEBL SNBL UBL'.split(); INS=['AICL']; IPP=['EPQL','NPL','SPWL','KAPCO']
RF=.1281; ERP=.05; CPI10=(400.52*1.097/150.75)**.1-1
SPLIT_YR={'NATF':2099,'LCI':2026,'UBL':2026,'SYS':2026,'SRVI':2099,'MTL':2099}
def bon(s): # (date, b)
    x=r[(r.sym==s)&(r.bonus.fillna(0)>0)]; return [(d,b/100) for d,b in zip(x.date,x.bonus)]
def F(s,d): 
    p=1
    for t,b in bon(s):
        if t>=d: p*=1+b
    return p
def dps(s):
    f=FACE.get(s,10); k={d['year']:d['cash_pct'] or 0 for d in o[s]}; k.update(OV.get(s,{})); cy=fye(s)=='CY'; Y=list(range(2016,2026)) if cy else list(range(2017,2027)); out={}
    for y in Y+[Y[0]-1]:
        if y not in k: continue
        a=r[(r.sym==s)&(r['div'].fillna(0)>0)&(r.yy==y-2000)]
        if len(a) and abs(a['div'].sum()-k[y])<.6 and s not in('APL','ATLH'): v=sum(p*f/100/F(s,d) for p,d in zip(a['div'],a.date))
        else: v=k[y]*f/100/F(s,pd.Timestamp(y+(1 if cy else 0),3 if cy else 8,1))
        out[y]=v
    return Y,out
def ttm(s):
    f=FACE.get(s,10); a=r[(r.sym==s)&(r['div'].fillna(0)>0)&(r.date>'2025-12-27')]; return sum(p*f/100/F(s,d) for p,d in zip(a['div'],a.date))
def calc(s):
    f,b=R[s]; Y,A=dps(s); v=[A[y] for y in Y]; d={'s':s,'Y':Y,'dps':v,'px':PX[s][0],'name':PX[s][1],'adtv':L[s]/1e6,'ttm':ttm(s) if s!='DCR' else None}
    if s=='DCR': d['ttm']=v[-1]
    d['cuts']=sum(v[i]<v[i-1]*.985 for i in range(1,10)); d['cy']=[Y[i] for i in range(1,10) if v[i]<v[i-1]*.985]
    c=lambda n:(v[-1]/v[-1-n])**(1/n)-1; d['c3'],d['c5'],d['c9']=c(3),c(5),c(9)
    d['tier']='A' if d['cuts']==0 and v[-1]>v[0] else 'B' if d['cuts']<=2 and v[-1]>v[0] else 'C'
    G=lambda n:{int(y):x for y,x in zip(f['years'],f.get(n,[])) if x is not None and y.isdigit()} if f else {}
    pat,sh,ocf,cap,eq=G('PAT'),G('Number of Shares'),G('Operating Cash Flow'),G('Captial Expenditure'),G('Shareholder Equity'); pu=G('Paid Up Value')
    eps={}
    now=None
    for y in Y:
        if pat.get(y) is not None and sh.get(y):
            pct={**{q['year']:q['cash_pct'] or 0 for q in o[s]},**OV.get(s,{})}.get(y,0); raw=pat[y]/sh[y]; dr=pct*pu.get(y,10)/100
            eps[y]=(A[y]/dr*raw) if dr else np.nan
        else:
            q=r[(r.sym==s)&r.kind.isin(['FY','CY'])&(r.yy==y-2000)]
            if len(q) and q.eps_cum.iloc[0]==q.eps_cum.iloc[0]: eps[y]=q.eps_cum.iloc[0]; d['eps_ann']=y
    d['eps']=[eps.get(y,np.nan) for y in Y]; d['pos']=int(np.sum(np.array(d['eps'])>0)); d['po']=[a/e if e and e>0 else np.nan for a,e in zip(v,d['eps'])]
    div={y:A[y]/eps[y]*pat[y] for y in Y if pat.get(y) and eps.get(y,0)>0}
    d['fcf']={y:(ocf[y]-abs(cap.get(y,0)))/1e6 for y in Y if ocf.get(y) is not None}; d['div']={y:round(z/1e6) for y,z in div.items()}
    y5=[y for y in Y[-5:] if y in d['fcf'] and y in div]; d['cov5']=sum(d['fcf'][y] for y in y5)/sum(d['div'][y] for y in y5) if y5 else np.nan; d['cov1']=d['fcf'][y5[-1]]/d['div'][y5[-1]] if y5 else np.nan
    l=max([y for y in pat if y<=Y[-1]],default=None)
    if l and l-1 in eq: d['roe']=pat[l]/((eq[l]+eq[l-1])/2)
    debt=G('Interest Bearing Long Term Liability').get(l,0)+G('Interest Bearing Short Term Liability').get(l,0); cash=G('Cash in Hand and Bank').get(l,0); eb=G('EBITDA').get(l); fin=abs(G('Financial Charges').get(l) or 0)
    d['nd']=(debt-cash)/eb if eb else np.nan; d['ic']=G('EBIT').get(l,0)/fin if fin else 99; d['ly']=l; d['beta']=float(b or 1)
    d['tax']=.075 if s in IPP else .15; T=d['ttm']; n3=np.mean(v[-3:]); mp=np.nanmedian(d['po']); n5=np.nanmean(d['eps'][-5:])*mp; d['mp']=mp; d['abc']=(T,n3,n5); d['N']=min(T,n3,n5) if n5==n5 else min(T,n3)
    po=np.nanmean(d['po'][-3:]); g=min(d['c5'],d.get('roe',0)*max(0,1-po),CPI10); d['g']=g; ke=RF+max(d['beta'],.5)*ERP; d['ke']=ke
    d['yp']=d['N']*(1-d['tax'])/.10; d['ddm']=d['N']*(1+g)/(ke-g) if ke-g>=.04 else None; d['max']=min(d['yp'],d['ddm']*.75) if d['ddm'] else d['yp']; d['gap']=d['max']/d['px']-1; d['ny']=T*(1-d['tax'])/d['px']; d['nny']=d['N']*(1-d['tax'])/d['px']
    return d
if __name__=='__main__':
    print('CPI10',round(CPI10,4)); X=[calc(s) for s in R]; pickle.dump(X,open(D+'calc.pkl','wb')); pc=lambda q:'  na' if q is None or q!=q else f'{q*100:4.0f}'
    for d in sorted(X,key=lambda d:(d['tier'],-d['c9'])):
        print(f"{d['tier']} {d['s']:6} v{d['adtv']:5.0f} cuts{d['cuts']}{d['cy']} pos{d['pos']} c10{pc(d['c9'])} c5{pc(d['c5'])} po3{pc(np.nanmean(d['po'][-3:]))} cov5 {d['cov5']:.2f} cov1 {d['cov1']:.2f} nd {d['nd']:.1f} ic {d['ic']:.0f} roe{pc(d.get('roe'))} px {d['px']} ttm {d['ttm']:.2f} abc {[round(float(q),2) for q in d['abc']]} g{pc(d['g'])} ke{pc(d['ke'])} yp {d['yp']:.1f} max {d['max']:.1f} gap{pc(d['gap'])} ny {d['ny']*100:.1f}")
        print('      DPS',[round(float(q),2) for q in d['dps']],'EPS',[round(float(q),2) for q in d['eps']])
