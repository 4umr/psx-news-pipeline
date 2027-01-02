"""Daily prices of the 130 most traded PSX shares, the KSE-100 and Brent, May 2025 to now (data/iran_war.pkl, not in git)."""
import logging
import sys
import warnings
from datetime import datetime

warnings.filterwarnings("ignore")
sys.path.insert(0, ".")
import pandas as pd  # noqa: E402

logging.disable(50)
from pipeline import prices  # noqa: E402
from pipeline.common import http  # noqa: E402
from pipeline.pf.data import index_series  # noqa: E402

base = pd.read_json("data/group_growth.json", typ="series").index.tolist()      # the 300 most traded, in order (group_growth.py)
syms = list(dict.fromkeys(base[:125] + ["CNERGY", "PRL", "NRL", "ATRL", "PSO", "APL", "SHEL", "SSGC", "SNGP", "PNSC", "PIBTL", "PICT"]))
df = prices.adjust(prices.fetch(syms, datetime(2025, 4, 1), datetime.now(), workers=6))
_, sec = prices.universe()
idx = index_series(datetime.now())
r = http().get("https://query1.finance.yahoo.com/v8/finance/chart/BZ=F?period1=1743465600&period2=1799000000&interval=1d", timeout=30).json()["chart"]["result"][0]
br = pd.Series(r["indicators"]["quote"][0]["close"], index=pd.to_datetime(r["timestamp"], unit="s").normalize()).dropna()
pd.to_pickle({"df": df, "sec": sec, "idx": idx, "brent": br}, "data/iran_war.pkl")
print(df.shape, df.date.max(), df.columns.tolist(), idx.tail(2).to_dict(), br.tail(6).round(2).to_dict())
