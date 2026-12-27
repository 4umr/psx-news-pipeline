import sys; sys.path.insert(0,'/tmp/claude-0/s/835112288022/scratchpad/div'); from calc import *
S='MEBL HINOON COLG MARI NATF PNSC SYS PAKT FFC UBL HMB BWCL SINDM NICL POL OGDC DCR MCB ABL EFERT EPQL'.split(); V=pickle.load(open(D+'ver.pkl','rb'))
for y in (2021,2022): V['HINOON'][y]='V'
C=lambda x,a,b:float(np.clip((x-a)/(b-a),0,1)) if x==x else 0.
def score(d):
    s=d['s']; con=25 if d['tier']=='A' else {1:19,2:15}.get(d['cuts'],8)
    gr=12*C(d['c9'],0,.20)+8*C(d['c5'],0,.20)
    po=np.nanmean(d['po'][-3:])
    if s in BANK+INS or s in('SINDM','SYS'): cash=20*C(1-po,.05,.60)
    else: cash=12*C(d['cov5'],.4,1.4)+8*C(1-po,.05,.60)
    bal=11 if s in BANK else 9 if s in INS+['SINDM'] else 12 if s=='SYS' else 9*C(-d['nd'],-3,0)+6*C(d['ic'],1.5,12)
    val=15*C(d['gap'],-.80,0); gov={'PNSC':2,'SINDM':3,'EPQL':3,'OGDC':3,'MARI':4,'NICL':4,'PAKT':4}.get(s,4 if s in BANK else 4)
    return [con,gr,cash,bal,val,gov]
X=[calc(s) for s in S]
for d in X: d['sc']=score(d); d['score']=sum(d['sc']); d['ver']=sum(V[d['s']][y]=='V' for y in d['Y'])
X.sort(key=lambda d:-d['score']); pickle.dump(X,open(D+'final.pkl','wb'))
if __name__=='__main__':
    for i,d in enumerate(X,1):
        e=d['eps'][-1]; t=d['ttm']/(e*.7); d['st']=t
        print(i,d['s'],d['tier'],'ver',d['ver'],f"score {d['score']:.0f}",[round(q,1) for q in d['sc']],f"px {d['px']} net {d['ny']*100:.1f}% N {d['N']:.2f} yp {d['yp']:.0f} ddm {d['ddm'] and round(d['ddm']*.75)} max {d['max']:.1f} gap {d['gap']*100:.0f}% | 8/10/12/15: {[round(d['N']*(1-d['tax'])/q) for q in (.08,.10,.12,.15)]} | ttm-only 10%: {d['ttm']*(1-d['tax'])/.10:.0f} | stress payout {t*100:.0f}% (now {d['ttm']/e*100:.0f}%)")
    print('ERP sens');
    import calc as Q
    for erp in (.05,.06,.07):
        Q.ERP=erp; print(erp,[(s,round(Q.calc(s)['max'],0)) for s in('POL','PAKT','UBL','MCB','EFERT','BWCL','NATF','HMB')])
