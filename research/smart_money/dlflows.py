import sys, time
sys.path.insert(0, "/home/user/psx-news-pipeline")
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
import pandas as pd
from pipeline.sources import scs
from pipeline.flows import sector_key

def week(mon):
    fri = mon + timedelta(days=4)
    for k in range(3):
        try:
            rows = scs._post("FIPILIPI.aspx/loadfipisector", {"date1": mon.strftime("%m/%d/%Y"), "date2": fri.strftime("%m/%d/%Y")})
            break
        except Exception:
            time.sleep(3)
    else:
        return []
    return [{"week": fri.strftime("%Y-%m-%d"), "who": (r.get("FLTypeNew") or "").strip(), "sector": sector_key(r.get("FLSectorName") or ""),
             "net": r.get("FLNetValueUSD"), "buy": r.get("FLBuyValue"), "sell": r.get("FLSellValue")} for r in rows]

d = datetime(2018, 12, 31)
weeks = []
while d < datetime(2026, 12, 7):
    weeks.append(d); d += timedelta(days=7)
with ThreadPoolExecutor(6) as ex:
    rows = [r for part in ex.map(week, weeks) for r in part]
df = pd.DataFrame(rows)
df.to_csv("flows_all.csv.gz", index=False)
print(len(df), df.week.nunique(), df.who.unique(), df.sector.unique())
