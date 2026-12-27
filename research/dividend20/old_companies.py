import sys; sys.path.insert(0,'research/dividend20'); import all_phases as AP; from all_phases import *
W={2009:88.5,2010:100,2011:111.9,2012:122.8,2013:132.2,2014:141.7,2015:145.3,2016:150.8,2017:156.9,2018:164.9,2019:182.3,2020:200.1,2021:219.1,2022:262.6,2023:343.4,2024:386.8,2025:400.5}
c=pd.Series({pd.Timestamp(y,6,30):np.log(v) for y,v in W.items()}); c[pd.Timestamp('2025-11-30')]=np.log(400.5)+.021; c[pd.Timestamp('2026-12-31')]=c[pd.Timestamp('2025-11-30')]+np.log(1.097)+.006; C=np.exp(c.sort_index().resample('D').interpolate().reindex(dd))
if __name__=='__main__':
    L='POL APL INDU BAFL FFC MCB HBL UBL ABL OGDC PPL PSO LUCK HUBC ENGROH NML PAKT MTL MEBL DGKC SNGP PTC NESTLE COLG ATRL'.split(); out=[]
    with Pool(4) as p: Q=[q for q in p.map(one,L) if q]
    for s,n,b in Q:
        x=(n.shift(-1826)/n)[::21]; y=(C.shift(-1826)/C)[::21]; z=(x/y).dropna(); out.append((s,(z>1).mean(),x.dropna().min()*1,z.min()-1,b,len(z),x.dropna().iloc[-1]))
    for o in sorted(out,key=lambda o:-o[1]): print(f"{o[0]:7} 5y beat CPI {o[1]:4.0%} worst 5y Rs 1 -> {o[2]:.2f} ({o[3]:+.0%} vs CPI) bad {o[4]} n {o[5]}")
    B=dict((s,n) for s,n,b in Q if b<=2); m=pd.concat(B,axis=1); pr=pd.concat([(m[s].shift(-1826)/m[s]) for s in m],axis=1).mean(axis=1)[::21].dropna(); y=(C.shift(-1826)/C)[::21].reindex(pr.index); print('all equal basket of',len(B),'beat CPI',round((pr>y).mean(),2),'worst',round(pr.min(),2),'vs CPI',round((pr/y).min()-1,2),'median',round(pr.median(),2))
    F=['POL','APL','INDU','BAFL']; pr=pd.concat([(m[s].shift(-1826)/m[s]) for s in F],axis=1).mean(axis=1)[::21].dropna(); y=y.reindex(pr.index); print('the four',round((pr>y).mean(),2),'worst',round(pr.min(),2),'median',round(pr.median(),2))
