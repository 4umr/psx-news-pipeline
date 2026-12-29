"""Yearly statements (book value per share, EPS, dividend) for every company in the test panel: Karachi Stocks, one page each, saved to data/khi_fin."""
import sys,json,time,pickle,logging,os; logging.disable(50); sys.path[:0]=['.']
from concurrent.futures import ThreadPoolExecutor as T
from pipeline.sources import khi
S=sorted(pickle.load(open('data/model2_v2.pkl','rb'))['A'].sym.unique()); KEEP=('years','EPS','Earning Per Share','Shareholder Equity','Number of Shares','Book Value Per Share','Book Value per Share','Annual Dividend per Share','Surplus On Revaluation of Assets','Surplus On Revaluation','bad_years','Operating Cash Flow','Captial Expenditure','PAT')
def one(s):
    p=f'data/khi_fin/{s}.json'
    if os.path.exists(p): return 1
    try: f=khi.financials(s)
    except Exception: return 0
    if f: json.dump({k:f[k] for k in KEEP if k in f},open(p,'w'))
    time.sleep(.5); return bool(f)
if __name__=='__main__': print(sum(T(3).map(one,S)),'of',len(S))
