import sys, logging
from datetime import datetime
sys.path.insert(0, "/home/user/psx-news-pipeline")
from pipeline import prices
from pipeline.common import log
logging.basicConfig(level=logging.INFO)
out = sys.argv[1]
syms, sectors = prices.universe()
print("symbols", len(syms), flush=True)
df = prices.fetch(syms, datetime(2009, 1, 1), datetime(2026, 12, 8), workers=4)
df = df[df["date"] < "2026-12-08"]
prices.save(df, __import__("pathlib").Path(out))
import json; json.dump(sectors, open(out + ".sectors.json", "w"))
print("done", len(df), df["sym"].nunique(), flush=True)
