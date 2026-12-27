import pandas as pd,numpy as np,sys; sys.path[:0]=['.']; from pipeline.pf import data
d=pd.read_pickle('/tmp/claude-0/s/835112288022/scratchpad/div/pkrv.pkl'); d=d.where((d>3)&(d<30)); m=d.rolling(21,center=True,min_periods=5).median(); d=d.where((d/m-1).abs()<.2); E=pd.Timestamp('2026-12-24'); d=d.reindex(pd.date_range('2006-01-03',E)).ffill(limit=20)*.85/100
pol=pd.Series({pd.Timestamp(a):b for a,b in data.POLICY}).sort_index().reindex(d.index,method='ffill')
def roll(a,t,n,H):  # after-tax growth over H days rolling tenor t (n days)
    v=1.;k=0
    while k<H: s=min(n,H-k); y=d[t].get(a+pd.Timedelta(days=k)); v*=(1+y*s/365); k+=n
    return v
def bond(a,t,Y,H):
    c=d[t][a]; v=1.; 
    r=0.; 
    for h in range(1,2*Y+1): r=r*(1+d['6m'][a+pd.Timedelta(days=int(182.5*(h-1)))]/2)+c/2
    return 1+r
S=[a for a in d.index if a.day==1 and a>=pd.Timestamp('2006-02-01')]
R=[]
for a in S:
    if a+pd.Timedelta(days=364)<=E: R.append((a,roll(a,'1m',28,364),roll(a,'3m',84,364),roll(a,'6m',182,364),roll(a,'12m',364,364),d['12m'][a]-d['3m'][a],pol.get(a),pol[a+pd.Timedelta(days=364)]))
R=pd.DataFrame(R,columns='a m1 m3 m6 m12 slope p0 p1'.split()).set_index('a').dropna(subset=['m3','m12']); R['dp']=R.p1-R.p0
print('1-year after tax',len(R),(R[['m1','m3','m6','m12']].mean()-1).round(4).to_dict(),'12m beat 3m',f'{(R.m12>R.m3).mean():.0%}'); 
for n,k in (('rates cut 1+ in next year',R.dp<=-1),('about flat',R.dp.abs()<1),('raised 1+',R.dp>=1)): z=R[k]; print(n,len(z),f'12m minus 3m {(z.m12-z.m3).mean()*100:+.2f} pts, 12m won {(z.m12>z.m3).mean():.0%}')
now=(12.75-12.34)*.85/100; print('slope now after tax',round(now*100,2)); 
for lo,hi in ((-.05,0),(0,.002),(.002,.005),(.005,.05)): z=R[(R.slope>=lo)&(R.slope<hi)]; print(f'12m-3m slope {lo*100:.1f}..{hi*100:.1f}',len(z),f'12m won {(z.m12>z.m3).mean():.0%} avg {(z.m12-z.m3).mean()*100:+.2f} next-year policy {z.dp.mean():+.1f}')
B=[]
for Y,t in ((3,'3y'),(5,'5y')):
    H=364*Y; o=[]
    for a in S:
        if a+pd.Timedelta(days=int(365.25*Y))<=E and d[t].get(a)==d[t].get(a):
            try: o.append((roll(a,'3m',84,H),roll(a,'12m',364,H),bond(a,t,Y,H),pol[a]))
            except Exception: pass
    o=pd.DataFrame(o,columns='m3 m12 bond p'.split()).dropna(); print(Y,'years n',len(o),{k:f'{o[k].median()**(1/Y)-1:.1%} worst {o[k].min()**(1/Y)-1:.1%}' for k in('m3','m12','bond')},f'bond beat 12m {(o.bond>o.m12).mean():.0%}','when policy>=11',f'{(o.bond>o.m12)[o.p>=11].mean():.0%} avg {((o.bond**(1/Y)-o.m12**(1/Y))[o.p>=11]).mean()*100:+.1f} n {(o.p>=11).sum()}','policy<11',f'{(o.bond>o.m12)[o.p<11].mean():.0%}')
# next year, 100 rupees, by scenario
y3,y6,y12=.124707,.126901,.128999
f=lambda y,n:1+y*n/365
for nm,path in (('hold 12%',(0,0,0)),('cut 1 pt from July',(0,0,-.01)),('cut 2 pts from April',(-.01,-.02,-.02)),('raised to 13% by June',(.005,.01,.01)),('crisis +4',(.02,.03,.04))):
    r3=f(y3,84)*f(y3+path[0],84)*f(y3+path[1],84)*f(y3+path[2],84)*1; r6=f(y6,182)*f(y6+path[1],182); r12=f(y12,364); r1=(r3*f(y3+path[2],28)); k=364/336
    print(nm,{n:f'{(x-1)*.85*100:.2f}%' for n,x in (('3m rolled',f(y3,91)*f(y3+path[0],91)*f(y3+path[1],91)*f(y3+path[2],91)),('6m',r6),('12m',r12))})
print('Rs on 10 lakh 12m: cost for face 10L',1e6/(1+.128999*364/365),'face for 10L',1e6*(1+.128999*364/365),'net profit',1e6*.128999*364/365*.85)
print('5L 3m profit after tax',18e5*.124707*84/365*.85, 'non filer 12m',.128999*.7)
