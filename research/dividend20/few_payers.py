"""Fewer, focused payers: yield floor 10 / 9 / 8.5%, bought only with profit up, best 5 or 8 by yield, reviewed every 3 months."""
src=open('research/dividend20/income_only.py').read().split("b=(q0.egx>=0)&q0.lq")[0]; __file__='/home/user/psx-news-pipeline/research/dividend20/income_only.py'; exec(compile(src,__file__,'exec'))
b=(q0.egx>=0)&q0.lq; trap=q0.sector.astype(str).str.upper().str.contains('POWER|CHEMICAL'); ok=q0.cons.astype(bool)&b&(~trap|q0.raised.astype(bool))
for fl in (.10,.085):
    m=ok&(q0.y>=fl); print('now',fl,q0[m&(q0.m==q0.m.max())][['sym','y']].round(3).values.tolist())
    for n in (5,8,99):
        r_=q0.y.where(m).groupby(q0.m).rank(ascending=False); say(f'floor {fl:.1%} buys best {n}',*rn(m&(r_<=n),3))
