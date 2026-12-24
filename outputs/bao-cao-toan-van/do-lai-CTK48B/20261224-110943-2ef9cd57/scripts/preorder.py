from pathlib import Path
from app.services import evidence_text,chunking
import json,os,hashlib
p=Path('docs/99-luu-tru/test-case/file-upload/rag-question-regression.md')
body=p.read_text()
q='Phép duyệt Preorder được thực hiện theo các bước nào?'
chunks,coverage=chunking.merge_sources(body,body,[],'page')
rows=[dict(id=i,text=ch['body'],heading=ch['heading'],source=ch['source'],location=ch['location'],chunk_id=i) for i,ch in enumerate(chunks)]
result={}
for k,v in [('chunks',rows),('whole_section',[dict(text=body.split('## Các bước duyệt cây')[1].split('##')[0])])]:
 a=evidence_text.answer(q,v)
 quote=a.get('answer') or ''
 result[k]=dict(answer=quote,state=a['status'],steps=[s in quote for s in body.splitlines()[26:29]])
print(result)
Path(os.environ['D']+'/ocr/preorder.json').write_text(json.dumps(dict(sha256=hashlib.sha256(p.read_bytes()).hexdigest(),file=str(p),q=q,answers=result),ensure_ascii=False,indent=2))
