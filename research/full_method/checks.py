"""Step 1: which checks help on their own, and does passing more of them help? Exit: +10% / -10% / 60 sessions."""
from core import *
t = out(.10, .10, 60); x = X.loc[t.index]
print("member-weeks", len(t)); print("ALL      ", *[line(p) for p in split(t)], sep="\n   ")
for c in CH: a, b_ = split(t[x[c]]); print(f"{c:42s} 2012-19 {line(a)}\n{'':42s} 2020-26 {line(b_)}")
for nm, pre in (("ALL checks", ""), ("fundamental", "F"), ("sir", "S"), ("chart", "T")):
    s = x[[c for c in CH if c.startswith(pre)]].sum(axis=1); print("\nSCORE", nm)
    for v, g in t.groupby(s):
        a, b_ = split(g); print(f"  {v:2d}: {line(a)}  ||  {line(b_)}")
