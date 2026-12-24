"""Measure the migrated PostgreSQL function on an empty local database. Print CSV."""
import csv
import math
import os
import sys
from time import perf_counter
from urllib.parse import urlsplit

import psycopg2


def measure(conn, active, writer):
    with conn.cursor() as cur:
        cur.execute("SELECT EXISTS(SELECT FROM users) OR EXISTS(SELECT FROM documents)")
        if cur.fetchone()[0]:
            raise RuntimeError("Use an empty disposable database with Alembic head")
        cur.execute("""
            INSERT INTO users(id,username,email,password_hash)
            SELECT i,'u'||i,i||'@invalid','test' FROM generate_series(1,50) i
        """)
        cur.execute("""
            INSERT INTO documents(id,owner_id,title,file_path,checksum,created_at)
            SELECT i,1,'doc'||i,'/fake',i::text,now()-interval '10 days'
            FROM generate_series(1,500) i
        """)
        cur.execute("""
            INSERT INTO download_logs(document_id,user_id,action,created_at)
            SELECT i,1+(j-1)%%50,
                   (ARRAY['DOCUMENT_VIEWED','DOCUMENT_DOWNLOADED','DOCUMENT_SAVED',
                          'DOCUMENT_SHARED','DOCUMENT_CONTRIBUTED'])[1+(j-1)%%5],
                   now() - (j-1 + CASE WHEN i <= %s THEN 0 ELSE 48 END)*interval '1 hour'
            FROM generate_series(1,500) i CROSS JOIN generate_series(1,100) j
        """, (active,))
        cur.execute("SELECT count(*), sum(view_count), sum(share_count) FROM document_stats")
        assert cur.fetchone() == (500, 10000, 20000)
        for table in ("download_logs", "documents", "document_stats"):
            cur.execute(f"ANALYZE {table}")
        for run in range(10):
            cur.execute("SAVEPOINT sample")
            start = perf_counter()
            cur.execute("SELECT refresh_document_stats()")
            count = cur.fetchone()[0]
            ms = (perf_counter() - start) * 1000
            assert count == active
            cur.execute("""
                SELECT document_id,view_count,download_count,save_count,share_count,
                       unique_viewers,trending_score FROM document_stats
            """)
            for doc, views, downloads, saves, shares, viewers, score in cur.fetchall():
                assert (views, downloads, saves, shares, viewers) == (20, 20, 20, 40, 10)
                expected = 200 * 1.5 / (240 + 2)**1.5 if doc <= active else 260
                assert math.isclose(score, expected, rel_tol=1e-12)
            if run:
                writer.writerow([active, run, f"{ms:.3f}"])
            cur.execute("ROLLBACK TO SAVEPOINT sample")
            cur.execute("RELEASE SAVEPOINT sample")
    conn.rollback()


if __name__ == "__main__":
    url = os.environ["STATS_TEST_DATABASE_URL"].replace("postgresql+asyncpg://", "postgresql://")
    if urlsplit(url).hostname not in ("127.0.0.1", "localhost", "::1"):
        raise SystemExit("Local disposable PostgreSQL only")
    conn = psycopg2.connect(url)
    try:
        writer = csv.writer(sys.stdout, lineterminator="\n")
        writer.writerow(["active_documents", "run", "duration_ms"])
        for active in (10, 100, 400):
            measure(conn, active, writer)
    finally:
        conn.close()
