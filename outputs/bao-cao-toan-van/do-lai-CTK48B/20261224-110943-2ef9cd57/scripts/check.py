from pathlib import Path
import csv,json,statistics as st,os,itertools
D=Path(os.environ['D'])
for src,keys,value in [('gin/results.csv',['term','gin'],'execution_ms'),('stats/abc.csv',['active','method'],'ms'),('stats/integrated.csv',['active_documents'],'duration_ms')]:
 g={}
 for r in csv.DictReader(open(D/src)):
  if int(r['run'])<1:continue
  k=tuple(r[x] for x in keys);g.setdefault(k,[]).append(float(r[value]))
  if src.startswith('gin') and r['run']=='1':print(k,r['matches'],r['plan'])
 for k,v in g.items():print(k,len(v),min(v),st.median(v),max(v))
for dr in ['','verified/']:
 m=json.load(open(D/('retrieval/'+dr+'hybrid_benchmark.json')))['methods']
 for name,met in m.items():
  rows=met['queries']
  print(dr,name,[(s,sum(bool(set(q['gold']) & set(q['top_ids'])) for q in rows if q['split']==s and q['type']=='answerable')) for s in ['calibration','evaluation']],sum(q.get('fallback')==True for q in rows),sum(q['leaked_any'] for q in rows),sum(q['false_positive'] for q in rows))
