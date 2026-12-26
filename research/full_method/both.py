"""Step 8: calls that pass the live rule AND the full method, against live calls that fail it; and selling in two halves (nearest old high, then +15%)."""
import sys; sys.path.insert(0, "research/full_method"); from final import *
def halves(sig, st):
    a = public(sig, NEAR, st); b2 = public(sig, FLAT, st); t = b2[0].merge(a[0][["d", "s", "r", "k"]], on=["d", "s"], suffixes=("", "n")); t["r"] = (t.r + t.rn) / 2; return t
for nm, sig in (("live rule, all", BASE), ("live AND full (POL, APL, BAFL now)", BASE & FULL), ("live, NOT full", BASE & ~FULL), ("live AND chart 5+", BASE & (TQ >= 5)), ("live AND all 4 company checks", BASE & (FQ == 4))):
    for en, tg, st in (("+15/-15", FLAT, .15), ("near/-20", NEAR, .20)):
        t, ms, o, nv = public(sig, tg, st); print(f"{nm:36s} {en:9s} {say(t)} | 12-19 {(t.r[t.d<'2020']>0).mean():.0%} {t.r[t.d<'2020'].mean():+.1%} | 20-26 {(t.r[t.d>='2020']>0).mean():.0%} {t.r[t.d>='2020'].mean():+.1%} | acct {c_(nv):+.1%} fall {dd(nv):.0%}")
    h = halves(sig, .15); print(f"{'':36s} halves    n {len(h)} won {(h.r>0).mean():.0%} avg {h.r.mean():+.1%} 12-19 {(h.r[h.d<'2020']>0).mean():.0%} 20-26 {(h.r[h.d>='2020']>0).mean():.0%}")
