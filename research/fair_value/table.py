"""Today's stored value, right price and accumulation zone for the largest traded companies -> out/fair_table.json (not in git)."""
import sys,json,logging; sys.path.insert(0,'.'); logging.disable(50)
from concurrent.futures import ThreadPoolExecutor
from pipeline import rightprice as R
from pipeline.sources import psx
syms=sys.argv[1].split(','); 
def one(s):
    try: v,n,notes=R.lookup(s); return s,{**(v or {'why':'no answer'}),'name':n,'notes':notes}
    except Exception as e: return s,{'why':type(e).__name__,'name':s}
with ThreadPoolExecutor(4) as ex: out=dict(ex.map(one,syms))
json.dump(out,open(sys.argv[2],'w'),default=str,indent=1); print(len(out),'done;',sum(1 for v in out.values() if v.get('fair')),'with a value')
