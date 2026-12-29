"""Writes pipeline/fairmodel.json: the locked rules and their test record, straight from the test (no number typed by hand)."""
import sys,json; sys.path[:0]=['.','research/fair_value']
import numpy as np,pandas as pd,pickle,zones as Q,one_model as O,model as M
Z=Q.Z.copy(); Z['pay3']=M.pay3.reindex(Z.index); old=pickle.load(open('data/model2_v2.pkl','rb'))['A'][['sym','m','eg']].drop_duplicates(['sym','m']); Z=Z.merge(old,on=['sym','m'],how='left').dropna(subset=['r12']); PLAIN={'Fertilizer':'fertilizer companies','Banks':'banks','Power':'power companies','Refineries':'refineries','Oil and gas producers':'oil and gas producers','Fuel and gas sellers':'fuel and gas sellers','Cars':'car and parts makers','Textile':'textile companies','Factories (steel, glass, paper, cables)':'steel, glass, paper and cable makers','Investment and insurance':'investment and insurance companies','Other':'companies in smaller sectors','Cement':'cement companies','Technology':'technology companies','Food':'food companies','Pharma':'pharma companies','Chemicals':'chemical companies'}
grade={}
for l in open('research/fair_value/zones.out'):
    for k in PLAIN:
        if l.startswith(k+' ') and l[41:42] in 'ABC': grade[k]=l[41]
assert len(grade)==16,grade
from pipeline import rightprice as R
n=lambda x:None if x!=x else float(x); K=100 if Z.roe5.abs().median()>1 else 1; Z['pay3']=Z.pop('pay3') if 'pay3' in Z else np.nan
def live(t,e): v=R.of(t.sector,1.0,n(t.bp),e,n(t.y) or 0,None if t.roe5!=t.roe5 else t.roe5/K,n(t.pay3)); return v.get('fair') or v.get('guide') or np.nan
Z['v']=[live(t,n(t.ep)) for t in Z.itertuples()]; Z=Z[Z.v.notna()]; Z['c']=1/Z.v; Z['usualv']=[live(t,n(t.roe5/K*t.bp)) if t.roe5==t.roe5 else np.nan for t in Z.itertuples()]
T=Z[Z.g.map(grade)!='C']; r=lambda t:dict(cases=int(len(t)),companies=int(t.sym.nunique()),won=round(float((t.r12>0).mean())*100),middle=round(float(t.r12.median())*100),lost20=round(float((t.r12<-.2).mean())*100))
bands={'any':r(T)}; bands|={n:{'all':r(t),'2012-18':r(t[t.m<'2019']),'2019-26':r(t[t.m>='2019'])} for n,t in (('deep',T[T.c<=.7]),('accumulate',T[(T.c>.7)&(T.c<=.85)]),('buy',T[T.c<=.85]),('fair',T[(T.c>.85)&(T.c<=1)]),('above',T[(T.c>1)&(T.c<=1.5)]),('far',T[T.c>1.5]))}
yr=T[T.c<=.85]; bad={y:round(float((t.r12>0).mean())*100) for y,t in yr.groupby(yr.m.str[:4]) if y in('2017','2018','2021')}
# Value Watch: 25%+ below value, then with its checks (profit up, above the 200-day average, dividend covered, cheap on a usual year)
w=T[T.c<=.75]; ok=(w.eg>0)&(w.above200.astype(float)>0)&(w.y<=w.ep)&(w.usualv>=1); watch={'all':r(w),'checked':r(w[ok])}
J={'version':'1.0','locked':'2026-12-30','note':'Rules change only with a new test and a new version. A share\'s value changes only when the company reports new profit, dividend or book value.',
 'rules':{'required_return':.16,'growth_cap':.08,'later_growth':.06,'fade_years':10,'buy':.85,'deep':.70},'record':bands,'bad_years':bad,'watch':watch,
 'sectors':{k:{'name':PLAIN[k],'psx':M.G.get(k,[]),'grade':grade[k],'method':'dividends' if k=='Fertilizer' else 'both','usual_price':round(float(t.c.median()),2),'buy':r(t[t.c<=.85]) if (t.c<=.85).sum()>=10 else None} for k,t in Z.groupby('g')}}
J['alert']=json.load(open('pipeline/fairmodel.json')).get('alert')   # written by zone_alert.py
J['yield']=json.load(open('pipeline/fairmodel.json')).get('yield')   # copied from money_test2.out
json.dump(J,open('pipeline/fairmodel.json','w'),indent=1); print(json.dumps({k:J[k] for k in ('record','bad_years','watch')})); print({k:(v['grade'],v['usual_price'],v['buy'] and (v['buy']['won'],v['buy']['cases'])) for k,v in J['sectors'].items()})
