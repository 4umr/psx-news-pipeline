"""Our own health score, 10 plain checks from ~10 years of yearly statements (Karachi Stocks). Checks that do not suit a lender are left out for banks and leasing."""
import pickle,sys
F=pickle.load(open('/tmp/claude-0/s/835112288022/scratchpad/khi5.pkl','rb')); LEND=('BAFL','OLPL')
def col(f,k,n=10): return [v for v in (f.get(k) or [])[:n]]
for s,f in F.items():
    n=min(10,len(f['years'])); pat=col(f,'PAT',n); eq=col(f,'Shareholder Equity',n); dps=col(f,'Annual Dividend per Share',n); bvps=col(f,'Book Value per Share',n) or col(f,'Book Value Per Share',n); roe=[a/b for a,b in zip(pat,eq) if a is not None and b]
    c={}; c['ROE 15%+ (5y avg)']=(sum(roe[:5])/len(roe[:5])>=.15, f"{sum(roe[:5])/len(roe[:5]):.0%}")
    c['profit every year']=(all(p and p>0 for p in pat), f"{sum(bool(p and p>0) for p in pat)}/{n}")
    c['dividend every year']=(bool(dps) and all(d and d>0 for d in dps), str([None if d is None else round(d,2) for d in dps]))
    c['equity up 5y']=(eq[0]>eq[min(5,n-1)]*1.4, f"{eq[0]/eq[min(5,n-1)]-1:+.0%}")
    c['profit up 5y vs inflation']=(sum(pat[:2])/2>sum(pat[4:6])/2*1.5, f"{sum(pat[:2])/max(1,sum(pat[4:6]))-1:+.0%}")
    if s not in LEND:
        o=col(f,'Operating Cash Flow',5); c['cash 80%+ of profit (5y)']=(sum(o)/sum(pat[:5])>=.8, f"{sum(o)/sum(pat[:5]):.0%}")
        d=(f['Interest Bearing Long Term Liability'][0] or 0)+(f['Interest Bearing Short Term Liability'][0] or 0); c['debt under 50% of equity']=(d/eq[0]<.5,f"{d/eq[0]:.0%}")
        e=f['EBIT'][0]; i=abs(f['Financial Charges'][0] or 1); c['profit 5x interest']=(e/i>=5,f"{e/i:.1f}x"); cr=f['Current Ratio (Times)'][0]; c['current ratio 1+']=(cr>=1,f"{cr:.2f}")
    print('\n',s,f['years'][0],'to',f['years'][n-1],'passes',sum(v[0] for v in c.values()),'of',len(c),'bad',f.get('bad_years')); [print('   ','ok ' if v[0] else 'NO ',k,v[1]) for k,v in c.items()]
