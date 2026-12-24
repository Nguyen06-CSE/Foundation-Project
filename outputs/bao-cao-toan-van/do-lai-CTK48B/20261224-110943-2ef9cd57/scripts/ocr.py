from pathlib import Path
from app.services.chunking import collect
import csv,time,os,mimetypes
with open(os.environ['D']+'/ocr/files.csv','w') as f:
 w=csv.writer(f);w.writerow(['file','state','nchunks','chars','ms'])
 for p in sorted(Path('backend/tests/evaluation/fixtures/files').glob('*')):
  if p.suffix.lower() not in ['.pdf','.docx','.pptx']:continue
  t=time.perf_counter()
  try:
   chunks,coverage=collect(dict(file_path=str(p.resolve()),markdown_path=None,content='',file_type=mimetypes.guess_type(p)[0]))
   w.writerow([p.name,coverage['state'],len(chunks),sum(len(x['body']) for x in chunks),1000*(time.perf_counter()-t)])
  except Exception as e:w.writerow([p.name,type(e).__name__,0,0,0])
