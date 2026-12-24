"""Archive index of the brokers' notes on Karachi Stocks (local data/brokers, not committed)."""
import sys,json,time; sys.path.insert(0,'.')
from datetime import date,timedelta
from pathlib import Path
from pipeline.sources import khi
out=Path('data/brokers/khi_index.json')
got=json.loads(out.read_text()) if out.exists() else {}
d=date(2026,12,24); fails=0
while d>=date(2022,1,1):
    k=str(d)
    if d.weekday()<6 and k not in got:
        if khi.BREAKER.paused(khi.KEY):
            print('paused at',k,flush=True); break
        try: got[k]=[{**r,'date':str(r['date'])[:10]} for r in khi.research_day(k)]
        except Exception as e: print(k,repr(e),flush=True); fails+=1
        if len(got)%50==0: out.write_text(json.dumps(got)); print(k,len(got),sum(map(len,got.values())),flush=True)
    d-=timedelta(days=1)
out.write_text(json.dumps(got)); print('done',len(got),sum(map(len,got.values())))
