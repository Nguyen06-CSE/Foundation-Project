import os, csv, json, pathlib, subprocess, time, statistics as st
import psycopg2
D=pathlib.Path(os.environ['D'])
def db(name):
 return psycopg2.connect(dbname=name)
def stats():
 c=db('stats'); q=c.cursor()
 q.execute("select pg_get_functiondef('refresh_document_stats(timestamptz)'::regprocedure)")
 f=q.fetchone()[0]
 B=f[f.index('WITH active AS'):f.index('GET DIAGNOSTICS')].strip()
 A=B[:B.index('SELECT DISTINCT document_id')]+ 'SELECT %(id)s::integer AS document_id\n            '+B[B.index('), totals AS'):]
 sql=dict(A=A,B=B,C="SELECT refresh_document_stats(%(at)s)")
 sql={k:v.replace('p_at','%(at)s') for k,v in sql.items()}
 for k,v in sql.items(): (D/'stats'/f'{k}.sql').write_text(v)
 template=pathlib.Path('backend/tests/evaluation/benchmark_document_stats.py').read_text()
 init=template[template.index('        cur.execute("SELECT EXISTS'):template.index('        for run in range(10)')]
 import textwrap
 with (D/'stats/abc.csv').open('w') as out:
  w=csv.writer(out);w.writerow(['active','run','method','commands','ms','checked'])
  for active in [10,100,400]:
   exec(textwrap.dedent(init),dict(cur=q,active=active))
   q.execute('select now()');at=q.fetchone()[0]
   for r in range(22):
    for k in ['ABC','BCA','CAB'][r%3]:
     q.execute('savepoint step')
     start=time.perf_counter_ns()
     if k=='A':
      q.execute("select distinct document_id from download_logs where created_at > %s - interval '48 hours'",(at,))
      ids=q.fetchall()
      for (i,) in ids:q.execute(sql[k],dict(at=at,id=i))
      count=len(ids)
     else:
      q.execute(sql[k],dict(at=at))
      count=q.rowcount if k=='B' else q.fetchone()[0]
     ms=(time.perf_counter_ns()-start)/1e6
     assert count==active
     q.execute('select document_id,view_count,download_count,save_count,share_count,unique_viewers,trending_score,last_activity_at from document_stats order by 1')
     rows=q.fetchall();assert len(rows)==500
     for i,v,d,s,g,u,score,last in rows:
      assert (v,d,s,g,u)==(20,20,20,40,10)
      assert abs(score-(300/242**1.5 if i<=active else 260))<1e-9
      assert (at-last).total_seconds()==(0 if i<=active else 48*3600)
     w.writerow([active,r,k,active+1 if k=='A' else 1,ms,500]);out.flush()
     q.execute('rollback to step');q.execute('release step')
   c.rollback()
 c.close()
def gin():
 c=db('gin_a');q=c.cursor()
 q.execute('select count(*) from documents');assert not q.fetchone()[0]
 q.execute("""insert into users(id,username,email,password_hash) values(1,'one','one@test','-'),(2,'two','two@test','-')""")
 q.execute("""insert into documents(id,owner_id,title,file_path,checksum,content,is_deleted,created_at)
 select i,case when i%7=0 then 2 else 1 end, 'Bài giảng '||i,'/test/'||i,i::text,
 repeat((array['Nhập môn mạng máy tính và thiết kế hệ thống. ','Cơ sở dữ liệu và giao dịch. ','Giáo trình lập trình và giải thuật. ','Cấu trúc dữ liệu cây nhị phân. '])[1+i%4],1+i%24)
 || case when i%499=0 then ' duyệt cây tiền thứ tự ' else '' end,
 i%19=0,now() from generate_series(1,10000) i""")
 q.execute('analyze documents');c.commit(); c.close()
 subprocess.run(['createdb','-T','gin_a','gin_b'],check=True)
 a=db('gin_a'); b=db('gin_b');qa=a.cursor();qb=b.cursor()
 qa.execute('drop index ix_documents_search_vector');a.commit()
 for id,q in [('a',qa),('b',qb)]:
  q.execute("select indexdef from pg_indexes where tablename='documents' and indexdef ilike '%%gin%%'")
  (D/'gin'/f'indexes-{id}.txt').write_text(str(q.fetchall()))
 query="""SELECT d.* FROM documents d WHERE d.is_deleted=false AND d.search_vector @@ websearch_to_tsquery('simple',unaccent(%(s)s)) AND d.workspace_id IS NULL AND d.owner_id=1 ORDER BY ts_rank(d.search_vector,websearch_to_tsquery('simple',unaccent(%(s)s))) DESC,d.id LIMIT 20"""
 (D/'gin/query.sql').write_text(query)
 with (D/'gin/results.csv').open('w') as out:
  w=csv.writer(out);w.writerow(['term','run','gin','matches','plan','planning_ms','execution_ms','hits','reads','ids'])
  for it,term in enumerate(['tiền thứ tự','tien thu tu','dữ liệu','sinh vật học']):
   ids=None
   for r in range(-2,22):
    for j in ([0,1] if r%2 else [1,0]):
     q=[qa,qb][j];par={'s':term}
     if r==-2:
      q.execute('select count(*) from documents d where '+query.split('WHERE ')[1].split(' ORDER')[0],par);n=q.fetchone()[0]
      q.execute(query,par);cur=[row[0] for row in q.fetchall()]
      if ids!=None:assert ids==cur and n==nn
      nn=n;ids=cur
     q.execute('explain (analyze,buffers,format json) '+query,par)
     plan=q.fetchone()[0][0]
     (D/'gin'/f'{it}-{r}-{j}.json').write_text(json.dumps(plan,ensure_ascii=False,indent=1))
     tree=plan['Plan']
     def nodes(p):
      return [p['Node Type']]+[n for x in p.get('Plans',[]) for n in nodes(x)]
     w.writerow([term,r,j,n,'/'.join(nodes(tree)),plan['Planning Time'],plan['Execution Time'],tree['Shared Hit Blocks'],tree['Shared Read Blocks'],ids])
if __name__=='__main__':
 import sys
 for f in sys.argv[1:]:globals()[f]()
