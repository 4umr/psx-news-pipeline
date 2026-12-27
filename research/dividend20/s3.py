import sys,pickle,zipfile,io,subprocess,gzip; sys.path.insert(0,'.'); D='/tmp/claude-0/s/835112288022/scratchpad/div/'; sys.path.insert(0,D)
import pandas as pd; from concurrent.futures import ThreadPoolExecutor; from pipeline.sources import khi
P='ABL ACPL AICL APL ATLH BAHL BIFO BWCL COLG CPPL DCR EFERT EPQL FATIMA FFC GHGL HBL HINOON HMB INDU KAPCO LCI MARI MCB MEBL MTL NATF NICL NML NPL OGDC PAKT PNSC POL PPL SINDM SNBL SNGP SPEL SPWL SRVI SYS THALL UBL WAHN'.split()
def one(s):
    f=b=None
    for _ in range(2):
        try: f=f or khi.financials(s)
        except Exception as e: err=e
        try: b=b if b is not None else khi.beta(s)
        except Exception: pass
    return s,f,b
with ThreadPoolExecutor(3) as ex: R={s:(f,b) for s,f,b in ex.map(one,P)}
pickle.dump(R,open(D+'s3.pkl','wb')); print('no statements',[s for s in P if not R[s][0]],'no beta',[s for s in P if R[s][1] is None])
for s in P:
    f,b=R[s]
    if f: print(s,'yrs',f['years'][0],f['years'][-1],'face',f.get('Paid Up Value',[None])[:11],'beta',b,'bad',f.get('bad_years'))
