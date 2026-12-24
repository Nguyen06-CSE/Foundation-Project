import sys,os,pathlib,re
sys.path.insert(0,'backend/tests/evaluation')
import run_hybrid_benchmark as bench
D=pathlib.Path(os.environ["D"])
orig=bench.baseline._prepare_database
async def add_scope(*args,**kw):
    engine=await orig(*args,**kw)
    ddl=re.search(r'CREATE FUNCTION public.owned_or_group_documents.*?\$\$;', (D/'environment/schema.sql').read_text(),re.S)[0].replace('public.','')
    async with engine.begin() as cn:
        await cn.exec_driver_sql(ddl)
    return engine
bench.baseline._prepare_database=add_scope
from app.services import embedding_gateway,evidence_search
async def cached(inputs):
    return await evidence_search.vectors(inputs)
embedding_gateway.embed_for_search=cached
bench.main()
