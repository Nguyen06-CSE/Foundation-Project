import os,sys,pathlib,psycopg2,json,asyncio,httpx,uvicorn,hashlib,csv,time,random,socket,tempfile
from app.core import config
D=pathlib.Path(os.environ['D'])
tmp=tempfile.TemporaryDirectory()
config.ROOT_DIR=pathlib.Path(tmp.name).resolve()
assert config.settings.DATABASE_URL.endswith('/'+os.environ['PGDATABASE'])
assert config.settings.STORAGE_BACKEND=='local'
from app.main import app
from app.core.security import create_access_token
from app.services import storage_cleanup as sc
from app.services import file_service
assert sc.ROOT_DIR==file_service.ROOT_DIR==config.ROOT_DIR
con=psycopg2.connect(); con.autocommit=True
def sql(query,args=()):
 with con.cursor() as c:
  c.execute(query,args)
  return c.fetchall() if c.description else None
sql("insert into faculties(id,name,code) values (1,'A','A'),(2,'B','B')")
sql("insert into subjects(id,name,code,faculty_id) values (1,'Tin','TT',1)")
sql("insert into users(id,username,email,password_hash,role,faculty_id) select i,'sv'||i,i||'@invalid.test','-',case when i>10 then 'faculty_admin' else 'student' end,case when i=12 then 2 else 1 end from generate_series(1,12)i")
def headers(i):return {'Authorization':'Bearer '+create_access_token(dict(sub=str(i)))}
records=[]
def snapshot():
 return {'documents':sql('select id,owner_id,is_public,subject_id,source_document_id,is_deleted,file_path from documents order by 1'),'sub':sql('select id,source_document_id,published_document_id,status,reviewed_by from community_submissions order by 1')}
async def run():
 sock=socket.socket();sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
 server=uvicorn.Server(uvicorn.Config(app,log_level='error',lifespan='off'))
 t=asyncio.create_task(server.serve(sockets=[sock]))
 while not server.started:await asyncio.sleep(.1)
 url=f'http://127.0.0.1:{port}'
 async with httpx.AsyncClient(base_url=url,timeout=15) as client:
  async def req(name,id,path,method='POST',**kw):
   before=snapshot();start=time.perf_counter()
   a=await client.request(method,path,headers=headers(id),**kw)
   ms=(time.perf_counter()-start)*1000
   print(name,a.status_code, '' if a.is_success else a.text[:90],flush=True)
   records.append(dict(name=name,uid=id,path=path,code=a.status_code,before=before,after=snapshot(),ms=ms))
   (D/'library/flow.json').write_text(json.dumps(records,indent=1))
   return a
  async def upload(k,uid=1):
   data=('Học liệu số về cây nhị phân và cơ sở dữ liệu '+str(k)).encode()
   return await req('upload'+str(k),uid,'/documents/upload',data={'title':'Giáo trình '+str(k)},files={'file':('lesson.txt',data,'text/plain')})
  s=(await upload(1)).json()['id']
  await upload(1)
  await asyncio.sleep(.3)
  await req('find',1,'/search/full?q=cay',method='GET')
  key=sql('select file_path from documents where id=%s',(s,))[0][0]
  def refs(tag):
   paths=list(config.ROOT_DIR.glob('storage/[0-9]*/*.txt'))
   n=sql('select count(*) from documents where file_path=%s',(key,))[0][0]
   v=sql('select count(*) from document_versions where file_path=%s',(key,))[0][0]
   path=config.ROOT_DIR/key
   with (D/'storage/references.csv').open('a') as f:csv.writer(f).writerow([tag,n,v,path.exists(),sum(1 for p in paths if p.read_bytes()==path.read_bytes()) if path.exists() else 0])
  (D/'storage/references.csv').write_text('step,documents,versions,exists,matching_files\n')
  refs('upload')
  async def submit(x,uid=1):return await req('submit',uid,'/library/submissions/',json={'source_document_id':x,'subject_id':1})
  async def approve(i,uid=11):return await req('approve',uid,f'/library/admin/submissions/{i}/approve')
  await submit(s,2);h=(await submit(s)).json()['id'];await submit(s)
  await approve(h,12);await approve(h);await approve(h)
  public=sql("select published_document_id from community_submissions where id=%s",(h,))[0][0]
  await req('read public',2,f'/library/documents/{public}','GET')
  refs('approved')
  await req('trash',1,f'/documents/{s}','DELETE')
  refs('soft delete')
  await req('purge',1,f'/trash/{s}/purge','DELETE')
  await asyncio.sleep(.25);refs('purge')
  await req('read after purge',2,f'/library/documents/{public}','GET')
  s2=(await upload(2)).json()['id'];h2=(await submit(s2)).json()['id']
  await req('reject',11,f'/library/admin/submissions/{h2}/reject',json={'reason':'Thiếu mục lục'})
  await approve(h2)
  for i in range(3,13):
   x=(await upload(i)).json()['id'];h3=(await submit(x)).json()['id']
   await asyncio.gather(approve(h3),approve(h3))
   assert sql('select count(*) from documents where source_document_id=%s and is_public',(x,))==[(1,)]
  s4=(await upload(13)).json()['id'];h4=(await submit(s4)).json()['id']
  await req('trash pending',1,f'/documents/{s4}','DELETE')
  await approve(h4)
  if sql('select count(*) from documents where file_path=%s',(key,))==[(1,)]:
   key='storage/1/'+'a'*32+'.txt'
   (config.ROOT_DIR/key).write_bytes(b'version only test')
   sql('insert into document_versions(document_id,version_no,file_path) values(%s,2,%s)',(s2,key))

   await sc.collect_files([key]);refs('only version - SQL')
   sql('delete from document_versions where file_path=%s',(key,))
   refs('no refs before cleanup')
   await sc.collect_files([key]);refs('no refs after cleanup')
  sql("""insert into documents(owner_id,title,file_path,checksum,content) select 1+i%%10,'Tài liệu '||i,'/sample/'||i,'sim'||i,'Cơ sở dữ liệu' from generate_series(1,500)i""")
  with (D/'http/load.csv').open('w') as f:
   w=csv.writer(f);w.writerow(['sessions','round','uid','path','status','ms'])
   for n in (1,5,10):
    async def session(u,r):
     async with httpx.AsyncClient(base_url=url,headers=headers(u),timeout=15) as cli:
      for p in ['/documents/','/search/full?q=du+lieu',f'/library/documents/{sql("select min(id) from documents where is_public")[0][0]}','/stats/me']*3:
       a=time.perf_counter();res=await cli.get(p)
       w.writerow([n,r,u,p,res.status_code,(time.perf_counter()-a)*1000])
       await asyncio.sleep(.07)
    for r in range(4):await asyncio.gather(*(session(i,r) for i in range(1,n+1)))
 server.should_exit=True;await t
asyncio.run(run())
