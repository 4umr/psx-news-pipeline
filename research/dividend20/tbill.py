"""Which T-bill maturity paid more? Rolling 1M / 3M / 6M against 12M and a 3 / 5-year bond, from the daily government yield curve (PKRV)."""
import sys,warnings,logging; warnings.filterwarnings('ignore'); logging.disable(50); sys.path[:0]=['.']; import pandas as pd,numpy as np
from pipeline.sources import khi; from pipeline.pf import data; from concurrent.futures import ThreadPoolExecutor
def yr(y):
    for _ in range(3):
        try: return khi.pkrv(f'{y}-01-01',f'{y}-12-31')
        except Exception: pass
    return []
R=[x for y in range(2006,2027) for x in yr(y)]; d=pd.DataFrame(R); d['date']=pd.to_datetime(d.date); d=d.set_index('date').sort_index(); d=d[~d.index.duplicated()].astype(float); d.to_pickle('/tmp/claude-0/s/835112288022/scratchpad/div/pkrv.pkl'); print(len(d),d.index[0],d.columns.tolist(),d.index.year.value_counts().sort_index().to_dict()); print(d.tail(2).T.to_string())
