"""Which companies' quarterly profit growth compares group profit with parent-company profit?
First source (scstrade rows, as the bot reads them) against the whole group's profit (sources/groupeps.py)."""
import json
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, ".")
import pandas as pd  # noqa: E402

from pipeline import earnings as E  # noqa: E402
from pipeline.common import http  # noqa: E402
from pipeline.sources import groupeps as G  # noqa: E402

OUT = Path("data/group_growth.json")


def one(s):
    try:
        c = E.company(s)
        if c is None or not len(c):
            return s, None
        rows = [{k: (str(r[k])[:10] if k == "date" else None if pd.isna(r[k]) else r[k]) for k in
                 ("date", "label", "kind", "eps_q", "eps_q_ly", "yoy_q", "eps_cum", "eps_cum_ly", "restated")}
                for _, r in c.tail(10).iterrows()]
        g = G.quarters(s)
        time.sleep(.4)
        return s, {"rows": rows, "group": g}
    except Exception as e:  # noqa: BLE001
        return s, {"err": repr(e)[:90]}


if __name__ == "__main__":
    t = http().get("https://dps.psx.com.pk/screener", timeout=40).text
    cap = {}
    for m in re.finditer(r'<tr><td data-order="([A-Z]{2,7})">(.*?)</tr>', t, flags=re.S):
        n = re.findall(r'data-order="(-?[0-9.eE+-]+)"', m[2])
        if len(n) >= 8:
            cap[m[1]] = float(n[1]) * float(n[7])     # price x 30-day volume
    syms = sorted(cap, key=cap.get, reverse=True)[:300]
    with ThreadPoolExecutor(4) as ex:
        out = dict(ex.map(one, syms))
    OUT.write_text(json.dumps(out, default=str))
    print(len(out), "with group figures", sum(bool((v or {}).get("group")) for v in out.values()))
