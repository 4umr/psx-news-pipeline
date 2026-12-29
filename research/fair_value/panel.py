"""Clean point-in-time panel for the fair value tests (30 Dec 2026). The older panel (data/model2_v2.pkl) kept ONE yearly P/E and P/B for
12 months, so 'profit' moved with the share price: every fair value test before this one was built on that fault.
Here: profit = sum of the last 4 announced quarters, book value and return on equity = last announced year, all on today's share count."""
import sys,os,json,glob,pickle,warnings,logging; warnings.filterwarnings('ignore'); logging.disable(50); sys.path[:0]=['.']
import numpy as np,pandas as pd
OUT='data/fair_panel.pkl'
def build():
    r=pd.read_csv('data/results.csv.gz',parse_dates=['date']); r=r[(r.date>'2009')&r.eps_cum.notna()].copy()
    h=pickle.load(open('data/kse_cache.pkl','rb'))['h'][['sym','date','F','c','adj_c','tri','dps12','adtv','mcap']]; h['date']=pd.to_datetime(h.date); h=h.sort_values(['sym','date'])
    A=pickle.load(open('data/model2_v2.pkl','rb'))['A'][['sym','date','m','sector','y','above200']].copy(); A['date']=pd.to_datetime(A.date)
    r['q']=r.kind.map({'1Q':1,'HY':2,'1HY':2,'1H':2,'3Q':3,'FY':4,'CY':4}); r=r[r.q.notna()&r.yy.notna()].copy(); r['fy']=2000+r.yy.astype(int); H=dict(list(h.groupby('sym'))); rows=[]; books=[]
    for s,x in r.groupby('sym'):
        if s not in H: continue
        z=H[s]; d=z.date.values; F=z.F.values; f_at=lambda t:F[max(np.searchsorted(d,np.datetime64(t),'right')-1,0)]
        x=x.sort_values('date').drop_duplicates(['fy','q'],keep='last').copy(); x['f']=[f_at(t) for t in x.date]; x['cum']=x.eps_cum*x.f
        full=x.cum/(x.q/4)                                          # yearly pace, to see which share count a restated row is on
        for i in x.index[(x.restated)&(x.f!=1)]:
            nb=full[(~x.restated)&(full>0)&((x.date-x.date[i]).dt.days.abs()<800)]
            if len(nb) and x.eps_cum[i]>0:
                a,b=np.log(x.eps_cum[i]*x.f[i]/(x.q[i]/4)),np.log(x.eps_cum[i]/(x.q[i]/4)); t=np.log(nb.median())
                if abs(b-t)<abs(a-t): x.loc[i,'cum']=x.eps_cum[i]
        c={(a,b):v for a,b,v in zip(x.fy,x.q,x.cum)}; get=lambda a,b:(c.get((a,b),np.nan)-(c.get((a,b-1),np.nan) if b>1 else 0))
        for a,b,t,dt in zip(x.fy,x.q,x.cum,x.date):
            qs=[get(a if b-k>0 else a-1,(b-k-1)%4+1) for k in range(4)]; ttm=np.nansum(qs) if not np.isnan(qs).any() else np.nan
            if np.isnan(ttm):                                         # a quarter is missing: this year so far + last year - same part of last year
                ttm=t if b==4 else t+c.get((a-1,4),np.nan)-c.get((a-1,b),np.nan)
            rows.append((s,dt,a,b,ttm,x.kind.iloc[-1] in('CY',) or (x.kind=='CY').any()))
        p=f'data/khi_fin/{s}.json'
        if os.path.exists(p):
            k=json.load(open(p)); bv=k.get('Book Value per Share') or k.get('Book Value Per Share') or []; ep=k.get('EPS') or k.get('Earning Per Share') or [None]*len(bv); dec=(x.kind=='CY').any()
            for y,b,e in zip(k['years'],bv,ep):
                y=int(y)
                if not 2000<y<2030: continue
                end=pd.Timestamp(y,12,31) if dec else pd.Timestamp(y,6,30); ann=x[(x.fy==y)&(x.q==4)].date; known=ann.iloc[0] if len(ann) else end+pd.Timedelta(days=100)
                if b and end>=pd.Timestamp(z.date.iloc[0])-pd.Timedelta(days=2000): books.append((s,y,known,b*f_at(end),(e or np.nan)*f_at(end),c.get((y,4),np.nan)))
    E=pd.DataFrame(rows,columns=['sym','date','fy','q','eps','dec']).dropna(subset=['eps']).sort_values('date'); B=pd.DataFrame(books,columns=['sym','y','date','bv','eps_y','eps_res']).sort_values(['sym','y'])
    B['roe']=(B.eps_y/B.bv.where(B.bv>0)).clip(-1,1.5); B['roe5']=B.groupby('sym').roe.transform(lambda v:v.rolling(5,min_periods=3).mean()); B['basis']=B.eps_res/B.eps_y; B=B.sort_values('date')
    A=A.sort_values('date'); one=pd.Timedelta(days=1); A['k']=A.date-one
    A=pd.merge_asof(A,E.rename(columns={'date':'rd'})[['sym','rd','eps','fy','q']].sort_values('rd'),left_on='k',right_on='rd',by='sym',tolerance=pd.Timedelta(days=230))
    A=pd.merge_asof(A,B.rename(columns={'date':'bd'})[['sym','bd','y','bv','roe5','basis']].rename(columns={'y':'by'}),left_on='k',right_on='bd',by='sym',tolerance=pd.Timedelta(days=600))
    A=A.merge(h[['sym','date','c','F','adj_c','adtv','mcap']],on=['sym','date'],how='left').rename(columns={'adj_c':'px'}); A['dps']=A.y*A.px
    T=h.pivot_table(index='date',columns='sym',values='tri',aggfunc='last').sort_index().ffill(limit=30); i=T.index.searchsorted(A.date); j=T.columns.get_indexer(A.sym); M=T.values
    for n,k in (('r12',248),('r36',744)):
        q=i+k; ok=(q<len(M))&(j>=0); v=np.full(len(A),np.nan); v[ok]=M[q[ok],j[ok]]/M[i[ok],j[ok]]-1; A[n]=v
    A=A.sort_values(['sym','date']).reset_index(drop=True); A.to_pickle(OUT); return A,E,B
if __name__=='__main__':
    A,E,B=build(); print(A.shape,A.eps.notna().mean().round(2),A.bv.notna().mean().round(2),A.sym.nunique()); g=B[B.eps_res.notna()&(B.eps_y.abs()>1)]
    print('yearly profit, two sources: within 5%',((g.basis-1).abs()<.05).mean().round(2),'within 20%',((g.basis-1).abs()<.2).mean().round(2),len(g))
    for s in ('LUCK','FFC','SYS','MTL','PSO'): print(A[A.sym==s][['sym','m','px','eps','fy','q','bv','roe5','dps','basis']].iloc[-14::3].round(2).to_string())
