"""Where did the ten-year returns of FFC, MEBL, UBL, EFERT come from (profit, price paid for profit, dividends), and could a 2016 investor have picked them?"""
import sys; sys.path[:0]=['.','research/dividend20']; import growers as GR; from growers import *
a=[d for d in ds if d<=pd.Timestamp('2016-12-31')][-1]; b=ds[-1]; m=[d for d in ds if d<=pd.Timestamp('2021-12-31')][-1]; e=dd[-1]; y=(e-a).days/365.25; four=['FFC','MEBL','UBL','EFERT']; px=P  # P = per-share profit corrected for bonus shares
print('from',a.date(),'to',e.date()); q=Q[a]; z=Q[b]; r=lambda s,u,v:(N[s].get(v)/N[s].get(u))**(365.25/(v-u).days)-1
F2=pd.read_pickle('data/fair_panel.pkl'); F2['m']=F2.m.astype(str); PXA=F2.pivot_table(index='m',columns='sym',values='px')
uni=[s for s in q.index if s in N and N[s] is not None and N[s].get(e)==N[s].get(e) and N[s].get(a)==N[s].get(a)]
R=pd.Series({s:r(s,a,e) for s in uni}).sort_values(ascending=False); print('KSE-100 members of Dec 2016 with full history',len(R),'median',round(R.median(),3),'20%+',int((R>=.2).sum()),'below CPI',int((R<(C[e]/C[a])**(1/y)-1).sum()),'KSE',round((K[e]/K[a])**(1/y)-1,3),'CPI',round((C[e]/C[a])**(1/y)-1,3),'TB',round((TB[e]/TB[a])**(1/y)-1,3))
for s in four+['BAFL','POL','APL','HUBC']:
    if s not in q.index or s not in z.index: print(s,'n/a'); continue
    u,v=q.loc[s],z.loc[s]; g=(P.loc[b,s]/P.loc[a,s])**(1/((b-a).days/365.25))-1; pe=v.pe/u.pe; pr=(PXA.loc['2026-09',s]/PXA.loc['2016-12',s])**(1/((b-a).days/365.25))-1
    print(f"{s:6s} total {R.get(s,np.nan):.1%} rank {list(R.index).index(s)+1} | to Dec21 {r(s,a,m):.1%} then {r(s,m,e):.1%} | profit/share {g:.1%} price {pr:.1%} PE {u.pe:.1f}->{v.pe:.1f} | yield then {u.net:.1%} now {v.net:.1%} | grower rule then {bool(gate(q.loc[[s]]).iloc[0])} g3 {u.g3:.0%} roe {u.roe:.0%} div rule {bool(u.ok)}")
past=pd.Series({s:r(s,pd.Timestamp(ds[0]),a) for s in uni if N[s].get(ds[0])==N[s].get(ds[0])}).sort_values(ascending=False)
print('stars of 2012-2016',[(s,f'{past[s]:.0%}',f'next10 {R[s]:.0%}') for s in past.index[:8]],'four rank then',{s:list(past.index).index(s)+1 for s in four if s in past},'of',len(past)); print('their next10 mean basket',round(np.mean([(1+R[s])**y for s in past.index[:8]])**(1/y)-1,3))
big=q[q.index.isin(uni)].sort_values('mcap' if 'mcap' in q else 'adtv',ascending=False).index[:20]; print('20 most traded then',[(s,f'{R[s]:.0%}') for s in big])
bas=lambda L:np.mean([(1+R[s])**y for s in L if s in R])**(1/y)-1; print('basket four',round(bas(four),3),'plan six',round(bas(['POL','BAFL','HUBC','APL','OLPL','FFC']),3),'all',round(bas(R.index),3)); print('top 15',[(s,f'{R[s]:.0%}') for s in R.index[:15]])
