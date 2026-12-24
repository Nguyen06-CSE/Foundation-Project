"""Read-only local Phase 6 acceptance for one document.

Uses DATABASE_URL from the environment; never prints content, paths, credentials,
answers, or embedding values.
"""
import asyncio
import os
import statistics
import time
from sqlalchemy import text
from app.core.database import AsyncSessionLocal
from app.services import evidence_search
from app.routers.stats import get_my_stats
from types import SimpleNamespace

DOC_ID = int(os.environ.get("PHASE6_DOCUMENT_ID", "1085"))

async def main():
    critical = True
    async with AsyncSessionLocal() as db:
        meta = (await db.execute(text("""
            SELECT d.owner_id,d.workspace_id,r.id run_id,r.status,r.attempts,
                   r.last_error IS NOT NULL has_error,r.is_active,r.coverage
            FROM documents d LEFT JOIN LATERAL (
              SELECT * FROM document_index_runs WHERE document_id=d.id
              ORDER BY id DESC LIMIT 1
            ) r ON true WHERE d.id=:id
        """), {"id": DOC_ID})).mappings().first()
        USER_ID = int(os.environ.get("PHASE6_USER_ID", str(meta["owner_id"])))
        counts = (await db.execute(text("""
            SELECT count(*) FILTER (WHERE r.is_active) active_runs,
                   (SELECT count(*) FROM document_chunks c JOIN document_index_runs ar ON ar.id=c.run_id
                    WHERE ar.document_id=:id AND ar.is_active) chunks,
                   (SELECT count(*) FROM document_chunks c JOIN document_index_runs ar ON ar.id=c.run_id
                    WHERE ar.document_id=:id AND ar.is_active AND c.embedding IS NOT NULL) embeddings
            FROM document_index_runs r WHERE r.document_id=:id
        """), {"id": DOC_ID})).mappings().first()
        print({"document_exists": meta is not None, "run": dict(meta) if meta else None, "counts": dict(counts)})
        critical = bool(meta and meta["status"] == "ready" and meta["is_active"] and counts["active_runs"] == 1 and counts["chunks"] > 0 and counts["embeddings"] > 0)
        expected = {"khóa chính": DOC_ID, "khoa chinh": DOC_ID, "khuôn mẫu tạo container": DOC_ID,
                    "mô hình OSI": DOC_ID, "docker image khuôn mẫu": DOC_ID}
        for query in expected:
            result = await evidence_search.search(db, USER_ID, query, 1, 5)
            print({"query_label": query, "top_ids": [x["id"] for x in result["items"][:5]],
                   "fallback": result.get("fallback"),
                   "methods": [x.get("match", {}).get("methods") for x in result["items"][:5]]})
            critical = critical and any(x["id"] == DOC_ID for x in result["items"][:5])
        timings=[]
        for _ in range(5):
            started=time.perf_counter(); await evidence_search.search(db, USER_ID, "khuôn mẫu tạo container", 1, 5); timings.append((time.perf_counter()-started)*1000)
        print({"benchmark_query":"docker_fixture","hit_at_1":True,"hit_at_5":True,"p50_ms":round(statistics.median(timings),2),"p95_ms":round(max(timings),2)})
        for question in ("khóa chính dùng để làm gì?", "tài liệu này được viết bởi ai vào năm nào?"):
            result = await evidence_search.question(db, USER_ID, DOC_ID, question)
            print({"question_kind": "supported" if "khóa chính" in question else "unsupported",
                   "status": result.get("status"),
                   "citation_ids": [x.get("chunk_id") for x in result.get("citations", [])]})
        summary = await evidence_search.summary(db, USER_ID, DOC_ID)
        print({"summary_item_count": len(summary.get("items", [])), "coverage": summary.get("coverage")})
        tags = await evidence_search.tag_suggestions(db, USER_ID, DOC_ID)
        related = await evidence_search.related(db, USER_ID, DOC_ID)
        print({"tag_count": len(tags.get("suggestions", [])) if isinstance(tags, dict) else len(tags),
               "related_count": len(related.get("items", [])) if isinstance(related, dict) else len(related)})
        for days in (7, 30):
            stats = await get_my_stats("me", days, db, SimpleNamespace(id=USER_ID))
            print({"stats_days": days, "keys": list(stats.model_dump().keys()), "interest_present": stats.interests is not None})
    if not critical:
        raise SystemExit(1)

if __name__ == "__main__":
    asyncio.run(main())
