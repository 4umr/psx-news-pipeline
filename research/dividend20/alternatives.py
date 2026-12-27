"""The dividend plan against everything else a Pakistani saver can buy: funds, ETFs, bonds, TFCs, houses, plots. Part 1 = same windows to 23 Dec 2026.
Part 2 = Rs 100 today after 5 years under one set of assumptions, all taxes and dealing costs taken off."""
import sys,json,statistics as st,logging,warnings; warnings.filterwarnings('ignore'); logging.disable(50); sys.path[:0]=['.','research/dividend20']
import pandas as pd
def windows():
    import plan_as_run as P; from pipeline.pf import data
    E=pd.Timestamp('2026-12-23'); dd=P.dd; o,_=P.run(cap=.15); out={}
    q=o.v.reindex(dd).interpolate()                              # quarter-end values joined up
    for y in (1,2,3,5,10):
        a=E-pd.DateOffset(years=y); g=lambda s:(s.asof(E)/s.asof(a)); out[y]=dict(rules=g(q),kse=g(P.K),tbills=g(P.TB),inflation=g(P.C))
        print(y,'y',{k:f'{v-1:+.0%} ({v**(1/y)-1:.1%})' for k,v in out[y].items()})
def house(gross,growth,cost_yr,buy=.045,sell=.02,wait=0.,bld=0.,dep=.02,tax_rent=.08,cgt=.15,y=5,lost=.05,reinv=.109):
    """Rs 100 all in. gross = rent / price; cost_yr = repairs, property tax, empty months as a share of price; wait = years without rent (building);
    bld = share of the money that is building, which wears out by dep a year; rent is put in T-bills (10.9% after tax)."""
    v0=100/(1+buy); v=v0; cash=0
    for t in range(1,y+1):
        rent=v*(gross*(1-tax_rent-lost)-cost_yr)*(1 if t>wait+1 else max(0,1-max(0,wait-(t-1)))) if gross else -v*cost_yr
        cash=cash*(1+reinv)+rent; v*=1+growth-bld*dep
    return v*(1-sell)-max(0,v*(1-sell)-100)*cgt+cash
def bond(c,tax,y=5): return 100*(1+c*(1-tax))**y
def main():
    print('\nRs 100 after 5 years; three property growth rates'); rows=[]
    for nm,k in (('house bought and rented out',dict(gross=.057,cost_yr=.01)),('plot bought, built, rented',dict(gross=.06,cost_yr=.01,wait=1.,bld=.55,buy=.03)),('plot held empty',dict(gross=0,cost_yr=.003)),
                 ('house you live in (rent saved)',dict(gross=.057,cost_yr=.01,tax_rent=0,lost=0))):
        r=[house(growth=g,**k) for g in (.03,.08,.12)]; print(f"{nm:32s}",[f'{x:.0f} ({(x/100)**.2-1:.1%})' for x in r])
    for nm,c,t in (('5-year PIB 12.74%, tax 15%',.1274,.15),('10-year PIB 12.81%',.1281,.15),('bank TFC 11.98%, tax 15%',.1198,.15),('bank TFC 12.6%',.126,.15),('sukuk 12.5%, tax 10%',.125,.10),('12M T-bill 12.8%',.128,.15),('money market fund 11.0%, tax 25%',.110,.25)):
        x=bond(c,t); print(f"{nm:34s} {x:.0f} ({(x/100)**.2-1:.1%})")
    print('inflation 8%: ',round(100*1.08**5),' plan base case 14%:',round(100*1.14**5), 'equity fund: market 14% less 3% fees and 3% entry load, 15% tax on gain:',round(97*1.11**5-.15*(97*1.11**5-100)),'ETF: 14% less 0.7%:',round(100*1.133**5-.15*(100*1.133**5-100)))
if __name__=='__main__': windows(); main()
