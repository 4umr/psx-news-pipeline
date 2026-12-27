import sys,json,logging,warnings; warnings.filterwarnings('ignore'); logging.disable(50); sys.path.insert(0,'.')
import yaml; from pipeline import lab,longterm
s=sys.argv[1]; cfg=yaml.safe_load(open('config.yaml')); d=lab.note_analysis(s,cfg); f=d.get('fv') or {}; su=d.get('setup') or {}; c=d.get('chart') or {}
o={'keys':list(d.keys()),'fv':{k:(round(v,3) if isinstance(v,float) else v) for k,v in f.items() if not isinstance(v,(dict,list))},'setup':{k:v for k,v in su.items() if k in('label','zone','risk','r1','r2','s1','s2','now','votes','score','in_zone_close','atr_pct')},'chart':{k:(round(v,3) if isinstance(v,float) else v) for k,v in c.items() if not isinstance(v,(dict,list))}}
print('{'+s, json.dumps(o,default=str)[1:])
print('LINES',json.dumps([str(x) for x in (d.get('lines') or [])][:1]))
i=(d.get('text') or ''); import re
print('TXT',i[:200].replace('\n',' | ')); [print('  T',x[:260]) for x in i.split('\n') if re.search(r'ROE|Debt|debt|liabilit|current ratio|P/B|Dividend yield|similar past|fair value|returns fade|returns stay|beta',x)][:14]
