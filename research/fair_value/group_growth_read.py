"""Reads data/group_growth.json (group_growth.py): for every result of the last ten, is this year's figure the group's and
last year's the parent company's (or the other way round)?"""
import json
from collections import Counter

Q = {"1Q": 1, "HY": 2, "3Q": 3, "FY": 4, "CY": 4}
D = json.load(open("data/group_growth.json"))


def near(a, b, t=.06):
    return abs(a - b) <= max(t * abs(b), .06)


def rows():
    for s, v in D.items():
        g = (v or {}).get("group") or {}
        n = len((v or {}).get("rows") or [])
        for i, r in enumerate((v or {}).get("rows") or []):
            q = Q.get(r["kind"])
            if not q or r["eps_q"] is None or r["eps_q_ly"] is None:
                continue
            y = 2000 + int(r["label"][-2:])
            a, b = g.get(f"{y} Q{q}"), g.get(f"{y-1} Q{q}")
            if a is None or b is None:
                yield s, r, i == n - 1, "no second figure", None, None
                continue
            na, nb = near(r["eps_q"], a), near(r["eps_q_ly"], b)
            yield s, r, i == n - 1, "both group" if na and nb else "MIXED now=group" if na else "MIXED ly=group" if nb else "neither", a, b


if __name__ == "__main__":
    R = list(rows())
    print("latest", Counter(x[3] for x in R if x[2]), "| all", Counter(x[3] for x in R))
    for kind in ("MIXED now=group", "MIXED ly=group", "neither"):
        print("==", kind)
        for s, r, last, k, a, b in R:
            if last and k == kind:
                g1 = f"{r['yoy_q']:+.0%}" if r["yoy_q"] is not None else "-"
                g2 = f"{a/b-1:+.0%}" if b > 0 else "-"
                print(f"{s:7}{r['label']:6}{r['date']} ours {r['eps_q']:.2f} vs {r['eps_q_ly']:.2f} {g1:>7} | group {a:.2f} vs {b:.2f} {g2:>7} {'restated' if r['restated'] else ''}")
