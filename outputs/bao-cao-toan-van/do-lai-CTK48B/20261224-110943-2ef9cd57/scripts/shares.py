from pathlib import Path
exec(Path(__file__).with_name('flows.py').read_text().split('records=[]')[0])
async def run():
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app,raise_app_exceptions=False),base_url="http://test") as c:
  with (D/'tests/shares.csv').open('w') as f:
   w=csv.writer(f);w.writerow(['i','accept','withdraw','state','copies','same_path','physical'])
   for i in range(12):
    a=await c.post('/documents/upload',data={'title':'Tài liệu'+str(i)},files={'file':('test.txt',('Bài số '+str(i)).encode(),'text/plain')},headers=headers(1))
    doc=a.json()['id']
    h=sql("insert into document_shares(source_document_id,from_user_id,to_user_id,share_type,status) values(%s,1,2,'direct','pending') returning id",(doc,))[0][0]
    try:
     sql("insert into document_shares(source_document_id,from_user_id,to_user_id,share_type,status) values(%s,1,2,'direct','pending')",(doc,))
     raise ValueError('unblocked')
    except psycopg2.errors.UniqueViolation:pass
    async def one(action,uid,delay):
     await asyncio.sleep(delay)
     return (await c.post(f'/shares/{h}/{action}',headers=headers(uid))).status_code
    x,y=await asyncio.gather(one('accept',2,.1 if i==0 else 0),one('withdraw',1,.1 if i==1 else 0))
    state=sql('select status from document_shares where id=%s',(h,))[0][0]
    copies=sql('select file_path from documents where source_document_id=%s',(doc,))
    path=sql('select file_path from documents where id=%s',(doc,))[0][0]
    w.writerow([i,x,y,state,len(copies),all(v[0]==path for v in copies),(config.ROOT_DIR/path).exists()])
asyncio.run(run())
