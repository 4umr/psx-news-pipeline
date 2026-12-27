import sys; sys.path.insert(0,'/tmp/claude-0/s/835112288022/scratchpad/div'); from calc import *
h=pd.read_csv('data/history_2010.csv.gz',parse_dates=['date']); h=h[h.date>='2016-01-01'].sort_values(['sym','date'])
S='MEBL HINOON COLG MARI NATF PNSC SYS PAKT FFC UBL HMB BWCL SINDM NICL POL OGDC DCR MCB ABL EFERT EPQL'.split(); V={}
for s in S:
    x=h[h.sym==s].reset_index(drop=True); p=x.c.shift(1); drop=(p-x.ref); g=x[(drop>0.004*p)&(drop>.05)].assign(dr=drop)
    # today's-share basis: factor of later bonus + splits
    def adj(d,v):
        q=F(s,d+pd.Timedelta(days=1)); 
        return v/q
    Y,A=dps(s); cy=fye(s)=='CY'; k={q['year']:q['cash_pct'] or 0 for q in o[s]}; row=[]
    for y in Y:
        n2=r[(r.sym==s)&(r['div'].fillna(0)>0)&(r.yy==y-2000)]['div'].sum(); base=OV.get(s,{}).get(y,k.get(y,0)); two=abs(n2-k.get(y,0))<.6
        # ex-dates belonging to the year: Dec y/e Apr..Apr ; Jun y/e Oct..Nov
        a,b=(f'{y}-04-20',f'{y+1}-05-31') if cy else (f'{y-1}-10-20',f'{y}-12-05')
        fc=10 if s not in('NATF','THALL') else 5
        if (s=='UBL' and y>=2025) : fc=5
        w=g[(g.date>=a)&(g.date<=b)]; z=[round(q,2) for q in w.dr if q<.3*x.c.mean()*3]
        tgt=base*fc/100; best=min([abs(sum(z[i:j])-tgt) for i in range(len(z)) for j in range(i+1,len(z)+1)] or [9e9]); three=best<=max(.03*tgt,.06)
        row.append((y,'V' if two or three else 'X',('2' if two else '')+('p' if three else ''),round(tgt,2),z if not(two or three) else ''))
    V[s]={q[0]:q[1] for q in row}; print(s,sum(q[1]=='V' for q in row),'/10',[q for q in row if q[1]=='X'],'price-only',[q[0] for q in row if q[2]=='p'])
pickle.dump(V,open(D+'ver.pkl','wb'))
