import pickle,json,math,sys; D='/tmp/claude-0/s/835112288022/scratchpad/div/'; O='/home/user/psx-news-pipeline/out/dividend20/'
import numpy as np
from openpyxl import Workbook; from openpyxl.styles import Font,PatternFill,Alignment; from openpyxl.utils import get_column_letter as CL
X=pickle.load(open(D+'out.pkl','rb')); V=pickle.load(open(D+'ver.pkl','rb')); V['HINOON'][2021]=V['HINOON'][2022]='V'
SEC=dict(MEBL='Bank',HMB='Bank',ABL='Bank',UBL='Bank',MCB='Bank',SYS='Technology',HINOON='Pharma',POL='Oil and gas',MARI='Oil and gas',OGDC='Oil and gas',COLG='Consumer',PAKT='Tobacco',PNSC='Shipping',DCR='REIT',FFC='Fertilizer',EFERT='Fertilizer',SINDM='Modaraba',NICL='Chemicals',NATF='Food',BWCL='Cement')
NM=dict(MEBL='Meezan Bank',HMB='Habib Metropolitan Bank',ABL='Allied Bank',UBL='United Bank',MCB='MCB Bank',SYS='Systems Limited',HINOON='Highnoon Laboratories',POL='Pakistan Oilfields',MARI='Mari Energies',OGDC='Oil and Gas Development',COLG='Colgate-Palmolive Pakistan',PAKT='Pakistan Tobacco',PNSC='Pakistan National Shipping',DCR='Dolmen City REIT',FFC='Fauji Fertilizer',EFERT='Engro Fertilizers',SINDM='Sindh Modaraba',NICL='Nimir Industrial Chemicals',NATF='National Foods',BWCL='Bestway Cement')
N=dict(
MEBL=("Dividend never cut in 10 years and up 16 times. Capital ratio 19.2%, bad loans 1.7%, covered 146% (Dec 2025).","Growth has stopped: Rs 28 in both 2024 and 2025. The price already assumes more.","A long fall in interest rates, or higher bank tax."),
HMB=("Only 57 to 66% of profit is paid out, and it already gives 10% after tax on the last 12 months.","Profit is slipping: Rs 23.55 a share in 2024, 18.17 in the last 12 months. Capital ratio fell from 19.3% to 17.0%.","Another year of falling profit, or capital getting tighter."),
SYS=("Pays out only about a quarter of profit, and the dividend has risen more than 10 times.","It is a growth share, not an income share: 1.5% after tax.","Weak exports of IT services or a stronger rupee. Data before 2018 is incomplete."),
HINOON=("Dividend never cut, up every year, now Rs 50.","Free cash covered only 95% of dividends over 5 years.","Drug price controls or a costly factory expansion."),
POL=("The only share at its buy price. No borrowing, large cash balance, 12.1% after tax.","Ageing fields: Arif Habib puts reserve life near 10 years. Free cash covered 91% of dividends over 5 years.","Cheaper oil. In 2025 profit fell 38% and the dividend was cut 21%."),
ABL=("Strongest capital ratio here (27.7%), bad loans about 1.4%, and only 57% of profit paid out.","Profit is falling: Rs 37.65 in 2024, 28.25 in the last 12 months. Thinly traded.","Lower interest rates squeezing margins further."),
COLG=("Dividend never cut in 10 years, no borrowing.","Pays out 82% of profit at a price of 17 times earnings: only 4.2% after tax.","Higher raw material costs. A 30% fall in profit would leave the dividend uncovered."),
MARI=("Only 35% of profit is paid out, with little debt.","Early growth is misleading: before 2021 a government agreement kept the dividend very low.","Late payments from gas buyers, or heavy spending on new fields and other businesses."),
PAKT=("Free of debt, with an 8.4% yield after tax.","Paid Rs 155 in 12 months from profit of Rs 139. That cannot go on. Few shares trade.","A tobacco tax increase, or illegal cigarettes taking share. It cut 75% in 2022 even though profit rose."),
PNSC=("Pays out only 11% of group profit.","The dividend was cut 39% in 2026 while profit rose, and control may pass to NLC.","New owners choosing ships over dividends, or lower freight rates. Mixed company and group figures."),
OGDC=("Only 30% of profit is paid out, with almost no debt.","Much profit is not collected in cash: free cash covered 57% of dividends over 5 years.","Circular debt growing again, or cheaper oil."),
DCR=("Steady rent from a Karachi mall and offices, no debt, dividend up in 8 of 9 years.","One site in one city. Yield is 5.8% after tax.","Falling rents or occupancy, or a change in REIT tax."),
UBL=("Dividend up 4.5 times in 10 years and only 55% of profit paid out.","Exposed to the reported US investigation. Profit depends on government bonds.","US penalties, or lower interest rates. Capital ratio 21.0% (Dec 2025), about 18.5% by September per a secondary source."),
FFC=("Dividend up 4.7 times in 10 years, strong market position.","Free cash covered only 26% of dividends in 2025, after large investments.","Gas price increases, or more money going into new businesses such as PIA."),
SINDM=("Pays out only 35% of profit.","Very small, little information, and only 2.2% after tax.","A few large customers not paying."),
MCB=("Never skipped, only one small cut. Capital ratio 19.5%.","Pays out 78% of profit, and profit has been flat since 2023. Bad loans were 6.8% (Dec 2025).","Lower interest rates. A 30% fall in profit would leave the dividend uncovered."),
NICL=("Pays out only 22% of profit.","Runs on borrowing: free cash was negative over 5 years.","Higher interest rates or lower chemical margins."),
NATF=("Regular dividend rising. Split 5 for 1 in December 2026.","The Rs 18 paid in 2025 included about Rs 15 one-time from selling a business.","Higher food input costs. Do not count the special payment as income."),
BWCL=("Never skipped, and Rs 40 now against Rs 12 ten years ago.","Pays out 88% of profit while free cash covered only 28% of dividends over 5 years.","A cement price war. In 2020 profit almost vanished and the dividend was cut 73%."),
EFERT=("Never skipped, strong brand.","Low score: the dividend was cut 30% in 2025 and is lower than in 2021. Free cash covered 73%.","Costlier gas or weak farm demand."))
CONF={s:'High' for s in N}; CONF.update(dict(MEBL='Medium',HINOON='Medium',PAKT='Medium',MARI='Medium',DCR='Medium',NATF='Medium',SYS='Low',PNSC='Low',SINDM='Low'))
AUD=dict(MEBL='Not readable',DCR='Not readable',MARI='Not readable')
def z(v,f='{:.1f}'): return 'n/a' if v is None or v!=v else f.format(v)
# ---------- excel
W=Workbook(); I=W.active; I.title='Inputs'; hd=PatternFill('solid',fgColor='0C3B2E'); wf=Font(bold=True,color='FFFFFF'); blue=Font(color='0000FF')
I['A1']='Change the blue numbers: every buy price updates'; I['A1'].font=Font(bold=True,size=13)
for i,(a,b,c) in enumerate((('Target net yield',.10,'Your target'),('Risk-free rate (10-year)',.1281,'PKRV, 24 Dec 2026, Karachi Stocks'),('Equity risk premium',.05,'Our assumption'),('Growth cap = 10-year inflation',.1129,'World Bank CPI to 2025, then 9.7% for 2026 (PBS)'),('Safety margin on DDM',.75,'From the brief'),('Lowest beta allowed',.5,'Thin trading makes some betas unrealistically low')),3):
    I.cell(i,1,a); q=I.cell(i,2,b); q.font=blue; q.number_format='0.0%' if b<1 and i!=8 else '0.00'; I.cell(i,3,c)
I.column_dimensions['A'].width=34; I.column_dimensions['C'].width=60
A=W.create_sheet('Ranking',0); H=['Rank','Company','Ticker','Sector','Tier','Years paid','DPS growth 5y','DPS growth 10y','Payout (12m)','Free cash cover (5y)','Price 24 Dec 2026','Dividend 12m','Net yield','Max buy price','Gap','Score','Verdict','Stress: profit -30%','Confidence','Traded a day (Rs m)']
B=W.create_sheet('Buy price'); HB=['Ticker','Price','Tax','a) Last 12m DPS','b) 3-yr avg DPS','c) 5-yr avg EPS x median payout','Normalised DPS','Beta','Growth g','Cost of equity','Yield price','DDM value','Max buy price','Net yield now','Price for 8%','Price for 10%','Price for 12%','Price for 15%','Price for target, last 12m DPS']
for sh,h in((A,H),(B,HB)):
    for j,t in enumerate(h,1): q=sh.cell(1,j,t); q.fill=hd; q.font=wf; q.alignment=Alignment(wrap_text=True,vertical='center')
    sh.freeze_panes='D2' if sh is A else 'B2'
for i,d in enumerate(X,2):
    s=d['s']; a,b,c=map(float,d['abc']); g=float(d['g']) if d['g']==d['g'] else 0
    row=[s,d['px'],d['tax'],round(a,3),round(b,3),round(c,3),f'=MIN(D{i}:F{i})',d['beta'],round(g,4),f'=Inputs!$B$4+MAX(H{i},Inputs!$B$8)*Inputs!$B$5',f'=G{i}*(1-C{i})/Inputs!$B$3',f'=IF(J{i}-MIN(I{i},Inputs!$B$6)<0.04,"unreliable",G{i}*(1+MIN(I{i},Inputs!$B$6))/(J{i}-MIN(I{i},Inputs!$B$6)))',f'=IF(ISNUMBER(L{i}),MIN(K{i},L{i}*Inputs!$B$7),K{i})',f'=D{i}*(1-C{i})/B{i}']+[f'=G{i}*(1-C{i})/{q}' for q in(.08,.10,.12,.15)]+[f'=D{i}*(1-C{i})/Inputs!$B$3']
    for j,v in enumerate(row,1):
        q=B.cell(i,j,v); q.number_format={3:'0.0%',9:'0.0%',10:'0.0%',14:'0.0%'}.get(j,'#,##0.00')
    row=[i-1,NM[s],s,SEC[s],d['tier'],'10 of 10',d['c5'],d['c9'],d['cp'],None if d['cov5']!=d['cov5'] or s in('SYS',) else d['cov5'],f"='Buy price'!B{i}",f"='Buy price'!D{i}",f"='Buy price'!N{i}",f"='Buy price'!M{i}",f'=N{i}/K{i}-1',round(d['score']),f'=IF(K{i}<=N{i},"Below",IF(K{i}<=N{i}*1.1,"Near","Above"))',d['stv'],CONF[s],round(d['adtv'],1)]
    for j,v in enumerate(row,1): q=A.cell(i,j,v if v is not None else 'n/a'); q.number_format={7:'0%',8:'0%',9:'0%',10:'0.00',11:'#,##0.00',12:'#,##0.00',13:'0.0%',14:'#,##0.0',15:'0%'}.get(j,'General')
for sh,ws in((A,[6,28,9,13,6,9,9,9,9,10,10,10,8,10,8,7,9,12,11,10]),(B,[9]+[11]*18)):
    for j,w in enumerate(ws,1): sh.column_dimensions[CL(j)].width=w
Hs=W.create_sheet('Dividend history'); hh=['Ticker','Year','DPS (today\'s shares)','EPS (today\'s shares)','Payout','DPS change','Cut?','Status']; [Hs.cell(1,j,t) for j,t in enumerate(hh,1)]; n=2
for d in X:
    for j,y in enumerate(d['Y']):
        e=d['eps'][j]; Hs.append([d['s'],y,round(float(d['dps'][j]),2),None if e!=e else round(float(e),2),f'=IF(D{n}>0,C{n}/D{n},"n/a")',None if j==0 else f'=C{n}/C{n-1}-1','CUT' if y in d['cy'] else '','VERIFIED' if V[d['s']][y]=='V' else 'CONFLICT']); Hs.cell(n,5).number_format=Hs.cell(n,6).number_format='0%'; n+=1
for q in Hs[1]: q.fill=hd; q.font=wf
Hs.freeze_panes='C2'; Hs.auto_filter.ref=f'A1:H{n-1}'; [setattr(Hs.column_dimensions[c],'width',14) for c in 'ABCDEFGH']
Sc=W.create_sheet('Score'); Sc.append(['Ticker','Consistency /25','Growth /20','Cash cover /20','Balance sheet /15','Valuation /15','Governance /5','Total'])
for i,d in enumerate(X,2): Sc.append([d['s']]+[round(float(q),1) for q in d['sc']]+[f'=SUM(B{i}:G{i})'])
for q in Sc[1]: q.fill=hd; q.font=wf
W.save(O+'dividend-20-psx.xlsx')
# ---------- report
def tr(c,t='td'): return '<tr>'+''.join(f'<{t}>{x}</{t}>' for x in c)+'</tr>'
R1=''.join(tr([i,f"<b>{NM[d['s']]}</b><br><small>{d['s']} · {SEC[d['s']]}</small>",d['tier'],f"{d['c5']:.0%} / {d['c9']:.0%}",f"{d['cp']:.0%}",z(d['cov5'] if d['s']!='SYS' else None,'{:.2f}'),f"{d['px']:,.2f}",f"{d['ny']:.1%}",f"<b>{d['max']:,.0f}</b>",f"{d['gap']:+.0%}",round(d['score']),f"<b class={d['verd']}>{d['verd']}</b>",d['stv'],CONF[d['s']]]) for i,d in enumerate(X,1))
R2=''.join(tr([d['s'],f"{d['N']:.2f}"]+[f"{d['N']*(1-d['tax'])/q:,.0f}" for q in(.08,.10,.12,.15)]+[f"{d['ttm']:.2f}",f"{d['ttm']*(1-d['tax'])/.10:,.0f}"]) for d in X)
def hist(d):
    L=''.join(f"<td class={'cut' if y in d['cy'] else 'x'}>{d['dps'][j]:.2f}{'' if V[d['s']][y]=='V' else '*'}</td>" for j,y in enumerate(d['Y'])); E=''.join(f"<td>{z(float(e))}</td>" for e in d['eps']); P=''.join(f"<td>{'n/a' if p!=p else f'{p:.0%}'}</td>" for p in d['po'])
    return f"<table class=h><tr><th></th>{''.join(f'<th>{y}</th>' for y in d['Y'])}</tr><tr><th>Dividend</th>{L}</tr><tr><th>Profit a share</th>{E}</tr><tr><th>Paid out</th>{P}</tr></table>"
def cuts(d):
    o=[]
    for y in d['cy']:
        j=d['Y'].index(y); a,b=d['eps'][j-1],d['eps'][j]; k=d['dps'][j]/d['dps'][j-1]-1
        if a!=a or b!=b: o.append(f"{y}: {k:+.0%} (profit data missing)")
        else: o.append(f"{y}: dividend {k:+.0%}, profit {b/a-1:+.0%}"+('' if b/a<.95 else ' (reason not confirmed)'))
    return '; '.join(o) or 'None'
CO=''.join(f"<div class=c><h3>{i}. {NM[d['s']]} ({d['s']}) <span>Tier {d['tier']} · score {round(d['score'])} · confidence {CONF[d['s']]}</span></h3>{hist(d)}<p><b>Why here:</b> {N[d['s']][0]}</p><p><b>Biggest risk:</b> {N[d['s']][1]}</p><p><b>What would break the dividend:</b> {N[d['s']][2]}</p><p class=s><b>Cuts:</b> {cuts(d)}. <b>Verified years:</b> {d['ver']} of 10. <b>Auditor's opinion:</b> {AUD.get(d['s'],'no qualification found')}.</p></div>" for i,d in enumerate(X,1))
html=f"""<meta charset=utf8><style>@page{{size:A4 landscape;margin:11mm}}body{{font:12.5px/1.42 Arial;color:#15211b;margin:0}}h1{{font-size:25px;color:#0c3b2e;margin:0}}h2{{font-size:17px;color:#0c3b2e;border-bottom:2px solid #e3b341;padding-bottom:3px;margin:16px 0 7px;break-after:avoid}}table{{border-collapse:collapse;width:100%}}th{{background:#0c3b2e;color:#fff;text-align:left;padding:5px;font-size:11.5px}}td{{border-bottom:1px solid #d9e2dd;padding:4.5px 5px;vertical-align:top}}tr{{break-inside:avoid}}small,.s{{color:#5c6b64;font-size:11px}}.Below{{color:#1a8a4a}}.Above{{color:#b23a30}}.c{{break-inside:avoid;margin:0 0 13px}}.c h3{{margin:0 0 4px;font-size:14.5px;color:#0c3b2e}}.c h3 span{{font-weight:normal;font-size:11.5px;color:#5c6b64}}.c p{{margin:3px 0}}.h th{{background:#eef3f0;color:#0c3b2e;padding:3px 5px}}.h td{{padding:3px 5px}}.cut{{color:#b23a30;font-weight:bold}}.k{{background:#eef3f0;padding:9px 13px;margin:8px 0}}li{{margin:2px 0}}</style>
<h1>20 PSX companies that never skipped a dividend</h1><small>Pakistan Investors research. Prices: PSX close, 24 December 2026. All dividends in today's shares (splits and bonus shares adjusted).</small>
<div class=k><b>Main result:</b> only <b>Pakistan Oilfields</b> is at its buy price, by about 1%. The other 19 need to fall 29% or more to give a safe 10% after tax. T-bills now pay about 11% after 15% tax, so a 10% dividend only makes sense if it keeps growing.</div>
<h2>1. Ranking</h2><table>{tr(['#','Company','Tier','Growth 5y / 10y','Paid out','Free cash cover 5y','Price','Net yield','Max buy','Gap','Score','Verdict','Profit -30%','Confidence'],'th')}{R1}</table>
<p class=s>10y growth uses 10 dividend years (9 steps). Paid out and stress test use the last 12 months. Free cash cover does not apply to banks and Sindh Modaraba, and is missing for Systems.</p>
<h2>2. Buy prices</h2><table>{tr(['Ticker','Safe dividend','Price for 8% net','10% net','12% net','15% net','Actual last 12m dividend','Price for 10% net on that'],'th')}{R2}</table>
<p class=s>Safe dividend = lowest of the last 12 months, the 3-year average, and 5-year average profit x usual payout. This is strict on fast growers such as Meezan and Highnoon, because it uses their old, smaller profits.</p>
<h2>3. Each company</h2>{CO}
<h2>4. Left out, and why</h2><ul><li><b>Skipped a year:</b> Hub Power (2019, 2020), Lucky Cement (2020 to 2022), Bank Alfalah (2016), PSO (2020), Cherat Cement (2020), GSK Pakistan (2022, 2023), Abbott (2023), Engro Holdings (2025), Honda Cars (2023).</li><li><b>Paid every year but cut 3 or more times (Tier C):</b> Atlas Honda (3 cuts, but the dividend is still 6 times higher), Bank AL Habib (3), Indus Motor (4), HBL (4), PPL (4), Lucky Core (4), Attock Petroleum (5), Millat Tractors (5).</li><li><b>Dividend traps:</b> Saif Power (21.7% net), Engro Powergen Qadirpur (11.1%), Kot Addu Power (10.7%). Their yields are high because profit has collapsed: they paid more than, or nearly all, they earned.</li></ul>
<h2>5. Method and limits</h2><ul><li><b>Sources:</b> Karachi Stocks (dividends, statements, beta, yields), exchange result announcements, PSX's own ex-date price adjustments, PSX closing file, annual reports.</li><li><b>Dividend years verified:</b> {sum(d['ver'] for d in X)} of 200. Starred years (*) had sources that differ. Most are older years where one source misses interim payments.</li><li><b>Tax:</b> 15% for filers, 30% for non-filers, 7.5% and 15% for private power producers (FBR card, Finance Act 2026).</li><li><b>Valuation inputs:</b> 10-year yield 12.81%, risk premium 5% (our assumption), beta not below 0.5, growth capped at 11.3% (10-year inflation).</li><li><b>Statements are company-only</b>, so group profit can differ, as at PNSC. Reports dated 2025 were the latest on PSX's report site for some June companies.</li><li><b>Not done:</b> StockAnalysis cross-check, Sindh Modaraba's solvency, and 15-year history. Governance points are our judgement.</li><li>Thinly traded, about Rs 3 to 8 million a day: Allied Bank, Bestway, Sindh Modaraba, Pakistan Tobacco, Highnoon, Colgate.</li></ul><p class=s>For information only, not investment advice.</p>"""
open(D+'r.html','w').write(html)
