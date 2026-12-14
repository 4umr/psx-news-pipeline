import sys, json
sys.path.insert(0,'research/dividend_swing'); sys.path.insert(0,'.')
import numpy as np, pandas as pd, study, study2
h=study.load(); ev=study.dividends(h)
# 1. liquid market monthly total return, unique dates
m=h.drop_duplicates('date')[['date','mkt']].copy(); m['m']=m.date.str[:7]
lm=m.groupby('m')['mkt'].apply(lambda s: np.prod(1+s)-1); lm=lm[(lm.index>='2012-02')&(lm.index<='2026-11')]
print(study2.stats(lm,'Liquid market, equal weight (total return)'))
for lo,hi in (('2012-02','2018-12'),('2019-01','2026-11')):
    x=lm[(lm.index>=lo)&(lm.index<=hi)]; print('  ',lo[:4],hi[:4], round(((1+x).prod()**(12/len(x))-1)*100,1))
# 2. banks: sell on the last cum day, buy back at ex+20 close, value at ex+40 vs hold (dividend taxed 15%)
sec=json.load(open('data/history_2010.sectors.json')); c=h.c.values; S=study.SIDE
pol=pd.DataFrame(study2.POLICY,columns=['d','r'])
out=[]
for e in ev.itertuples():
    r=e.row
    if study.path(h,r,-1,41) is None or not h.liq.values[r-1] or e.dy<0.01: continue
    w=study.path(h,r,1,41)
    if (w.gap<0.997).any(): continue
    rf=pol.r.values[np.searchsorted(pol.d.values,e.date,side='right')-1]/100*20/250
    hold=(c[r+40]+e.dps*0.85)/e.pc
    v5=(1-S)**2*(1+rf)*c[r+40]/c[r+20]
    out.append(dict(sym=e.sym,date=e.date,bank=sec.get(e.sym)=='COMMERCIAL BANKS',edge=v5-hold))
o=pd.DataFrame(out)
for lab,g in (('all',o),('banks',o[o.bank]),('banks <2019',o[o.bank&(o.date<'2019')]),('banks 2019+',o[o.bank&(o.date>='2019')])):
    print('sell last cum day, back in at ex+20 (cash earns T-bill), vs hold to ex+40:',lab, study.summ(g.edge))
# 3. today's list from the panel (latest month-end) + current prices
p=pd.read_csv('research/dividend_swing/panel2.csv.gz')
last=p[p.date>=p.date.max()[:7]]
print('panel month', p.date.max())
cur=last.sort_values('y',ascending=False)[['sym','date','c','dps12','y','at_high','raised','cover']]
cur['sector']=cur.sym.map(sec).str[:22]
print(cur[cur.y>=0.08].to_string(index=False))
