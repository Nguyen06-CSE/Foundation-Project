# Benchmark tìm kiếm keyword / vector / RRF hybrid — Phase 2B

- Thời điểm: `2026-12-24T04:12:52+00:00`
- PostgreSQL: `18.7 (Debian 18.7-1.pgdg12+2)`; pgvector: `ok`
- Dataset: `1.0` — `5956a24d2be91e96…`
- Top-5, 30 tài liệu / 60 câu; retrieval-only latency (embedding đã cache)

## So sánh top-5

| Method | Hit@1 | Hit@3 | Hit@5 | MRR@5 | Citation@5 | p50 (ms) | p95 (ms) |
|---|---:|---:|---:|---:|---:|---:|---:|
| keyword | 0.896 | 0.896 | 0.896 | 0.896 | 0.896 | 4.61 | 5.84 |
| vector | 0.833 | 0.896 | 0.896 | 0.861 | 0.896 | 2.86 | 3.85 |
| hybrid | 0.917 | 0.917 | 0.917 | 0.917 | 0.917 | 9.57 | 11.43 |

## Rò rỉ quyền / false positive

| Method | Forbidden leak | Denied results | No-evidence FP |
|---|---:|---:|---:|
| keyword | 0/6 (0 items) | 0 | 0.0 |
| vector | 0/6 (0 items) | 0 | 1.0 |
| hybrid | 0/6 (0 items) | 0 | 0.0 |

## EXPLAIN (ANALYZE, BUFFERS)

### keyword — `CQ01`

SQL:

```sql
SELECT d.id, ts_rank(d.search_vector, websearch_to_tsquery('simple',unaccent(:q))) AS rank FROM documents d WHERE NOT d.is_deleted AND (((d.workspace_id IS NULL AND d.owner_id=:uid) OR d.workspace_id IN (11,12))) AND d.search_vector @@ websearch_to_tsquery('simple',unaccent(:q)) ORDER BY rank DESC,d.id LIMIT :size
```

Plan:

```text
Limit  (cost=15.67..15.67 rows=1 width=8) (actual time=0.159..0.160 rows=2.00 loops=1)
Buffers: shared hit=12
->  Sort  (cost=15.67..15.67 rows=1 width=8) (actual time=0.158..0.158 rows=2.00 loops=1)
Sort Key: (ts_rank(search_vector, websearch_to_tsquery('simple'::regconfig, unaccent('khóa chính xác định duy nhất'::text)))) DESC, id
Sort Method: quicksort  Memory: 25kB
Buffers: shared hit=12
->  Seq Scan on documents d  (cost=0.00..15.66 rows=1 width=8) (actual time=0.021..0.142 rows=2.00 loops=1)
Filter: ((NOT is_deleted) AND (((workspace_id IS NULL) AND (owner_id = 1)) OR (workspace_id = ANY ('{11,12}'::integer[]))) AND (search_vector @@ websearch_to_tsquery('simple'::regconfig, unaccent('khóa chính xác định duy nhất'::text))))
Rows Removed by Filter: 28
Buffers: shared hit=6
Planning:
Buffers: shared hit=214
Planning Time: 1.272 ms
Execution Time: 0.174 ms
```

### keyword — `EQ01`

SQL:

```sql
SELECT d.id, ts_rank(d.search_vector, websearch_to_tsquery('simple',unaccent(:q))) AS rank FROM documents d WHERE NOT d.is_deleted AND (((d.workspace_id IS NULL AND d.owner_id=:uid) OR d.workspace_id IN (11,12))) AND d.search_vector @@ websearch_to_tsquery('simple',unaccent(:q)) ORDER BY rank DESC,d.id LIMIT :size
```

Plan:

```text
Limit  (cost=15.67..15.67 rows=1 width=8) (actual time=0.216..0.217 rows=1.00 loops=1)
Buffers: shared hit=12
->  Sort  (cost=15.67..15.67 rows=1 width=8) (actual time=0.215..0.215 rows=1.00 loops=1)
Sort Key: (ts_rank(search_vector, websearch_to_tsquery('simple'::regconfig, unaccent('giao dịch cùng thành công hoặc cùng thất bại'::text)))) DESC, id
Sort Method: quicksort  Memory: 25kB
Buffers: shared hit=12
->  Seq Scan on documents d  (cost=0.00..15.66 rows=1 width=8) (actual time=0.095..0.202 rows=1.00 loops=1)
Filter: ((NOT is_deleted) AND (((workspace_id IS NULL) AND (owner_id = 1)) OR (workspace_id = ANY ('{11,12}'::integer[]))) AND (search_vector @@ websearch_to_tsquery('simple'::regconfig, unaccent('giao dịch cùng thành công hoặc cùng thất bại'::text))))
Rows Removed by Filter: 29
Buffers: shared hit=6
Planning:
Buffers: shared hit=214
Planning Time: 1.243 ms
Execution Time: 0.230 ms
```

### vector — `CQ01`

SQL:

```sql
WITH visible AS ( SELECT d.id, d.title, d.content, d.workspace_id, d.checksum, d.search_vector FROM owned_or_group_documents(:uid) d WHERE NOT coalesce(d.is_public,false) ), ranked AS ( SELECT DISTINCT ON (d.id) d.id, c.id AS chunk_id, c.embedding <=> CAST(:vec AS vector) AS distance FROM visible d JOIN document_index_runs r ON r.document_id=d.id AND r.checksum=d.checksum AND r.is_active AND r.model=:model JOIN document_chunks c ON c.run_id=r.id WHERE c.embedding IS NOT NULL ORDER BY d.id,distance,c.id ) SELECT id FROM ranked ORDER BY distance,id LIMIT :size
```

Plan:

```text
Limit  (cost=48.07..48.08 rows=1 width=12) (actual time=0.368..0.370 rows=5.00 loops=1)
Buffers: shared hit=246
->  Sort  (cost=48.07..48.08 rows=1 width=12) (actual time=0.368..0.369 rows=5.00 loops=1)
Sort Key: ranked.distance, ranked.id
Sort Method: top-N heapsort  Memory: 25kB
Buffers: shared hit=246
->  Subquery Scan on ranked  (cost=48.04..48.06 rows=1 width=12) (actual time=0.351..0.357 rows=22.00 loops=1)
Buffers: shared hit=243
->  Unique  (cost=48.04..48.05 rows=1 width=20) (actual time=0.350..0.355 rows=22.00 loops=1)
Buffers: shared hit=243
->  Sort  (cost=48.04..48.05 rows=1 width=20) (actual time=0.350..0.352 rows=22.00 loops=1)
Sort Key: d.id, ((c.embedding <=> '[vector-redacted]'::vector)), c.id
Sort Method: quicksort  Memory: 25kB
Buffers: shared hit=243
->  Nested Loop  (cost=4.30..48.03 rows=1 width=20) (actual time=0.056..0.344 rows=22.00 loops=1)
Buffers: shared hit=240
->  Nested Loop  (cost=0.14..38.51 rows=1 width=12) (actual time=0.017..0.087 rows=22.00 loops=1)
Buffers: shared hit=91
->  Seq Scan on document_index_runs r  (cost=0.00..14.00 rows=1 width=44) (actual time=0.006..0.012 rows=28.00 loops=1)
Filter: (is_active AND (model = 'https://generativelanguage.googleapis.com/v1beta/openai|gemini-embedding-001|3072'::text))
Buffers: shared hit=2
->  Index Scan using ix_documents_checksum on documents d  (cost=0.14..24.50 rows=1 width=520) (actual time=0.002..0.002 rows=0.79 loops=28)
Index Cond: ((checksum)::text = r.checksum)
Filter: ((NOT is_deleted) AND (NOT COALESCE(is_public, false)) AND (id = r.document_id) AND (((workspace_id IS NULL) AND (owner_id = 1)) OR EXISTS(SubPlan 3)))
Rows Removed by Filter: 0
Index Searches: 28
Buffers: shared hit=89
SubPlan 3
->  Index Scan using workspaces_pkey on workspaces w  (cost=0.14..16.34 rows=1 width=0) (actual time=0.001..0.001 rows=0.67 loops=18)
Index Cond: (id = d.workspace_id)
Filter: ((NOT is_deleted) AND ((type)::text = 'group'::text) AND ((owner_id = 1) OR (ANY (id = (hashed SubPlan 2).col1))))
Rows Removed by Filter: 0
Index Searches: 14
Buffers: shared hit=30
SubPlan 2
->  Bitmap Heap Scan on workspace_members m  (cost=4.19..12.66 rows=5 width=4) (actual time=0.003..0.004 rows=1.00 loops=1)
Recheck Cond: (user_id = 1)
Heap Blocks: exact=1
Buffers: shared hit=2
->  Bitmap Index Scan on ix_workspace_members_user_id  (cost=0.00..4.19 rows=5 width=0) (actual time=0.001..0.002 rows=1.00 loops=1)
Index Cond: (user_id = 1)
Index Searches: 1
Buffers: shared hit=1
->  Bitmap Heap Scan on document_chunks c  (cost=4.16..9.50 rows=2 width=48) (actual time=0.002..0.002 rows=1.00 loops=22)
Recheck Cond: (run_id = r.id)
Filter: (embedding IS NOT NULL)
Heap Blocks: exact=22
Buffers: shared hit=44
->  Bitmap Index Scan on document_chunks_run_id_ordinal_key  (cost=0.00..4.16 rows=2 width=0) (actual time=0.000..0.000 rows=1.00 loops=22)
Index Cond: (run_id = r.id)
Index Searches: 22
Buffers: shared hit=22
Planning:
Buffers: shared hit=499
Planning Time: 0.889 ms
Execution Time: 0.406 ms
```

### vector — `EQ01`

SQL:

```sql
WITH visible AS ( SELECT d.id, d.title, d.content, d.workspace_id, d.checksum, d.search_vector FROM owned_or_group_documents(:uid) d WHERE NOT coalesce(d.is_public,false) ), ranked AS ( SELECT DISTINCT ON (d.id) d.id, c.id AS chunk_id, c.embedding <=> CAST(:vec AS vector) AS distance FROM visible d JOIN document_index_runs r ON r.document_id=d.id AND r.checksum=d.checksum AND r.is_active AND r.model=:model JOIN document_chunks c ON c.run_id=r.id WHERE c.embedding IS NOT NULL ORDER BY d.id,distance,c.id ) SELECT id FROM ranked ORDER BY distance,id LIMIT :size
```

Plan:

```text
Limit  (cost=48.07..48.08 rows=1 width=12) (actual time=0.380..0.382 rows=5.00 loops=1)
Buffers: shared hit=246
->  Sort  (cost=48.07..48.08 rows=1 width=12) (actual time=0.379..0.381 rows=5.00 loops=1)
Sort Key: ranked.distance, ranked.id
Sort Method: top-N heapsort  Memory: 25kB
Buffers: shared hit=246
->  Subquery Scan on ranked  (cost=48.04..48.06 rows=1 width=12) (actual time=0.363..0.370 rows=22.00 loops=1)
Buffers: shared hit=243
->  Unique  (cost=48.04..48.05 rows=1 width=20) (actual time=0.363..0.367 rows=22.00 loops=1)
Buffers: shared hit=243
->  Sort  (cost=48.04..48.05 rows=1 width=20) (actual time=0.362..0.364 rows=22.00 loops=1)
Sort Key: d.id, ((c.embedding <=> '[vector-redacted]'::vector)), c.id
Sort Method: quicksort  Memory: 25kB
Buffers: shared hit=243
->  Nested Loop  (cost=4.30..48.03 rows=1 width=20) (actual time=0.054..0.356 rows=22.00 loops=1)
Buffers: shared hit=240
->  Nested Loop  (cost=0.14..38.51 rows=1 width=12) (actual time=0.019..0.088 rows=22.00 loops=1)
Buffers: shared hit=91
->  Seq Scan on document_index_runs r  (cost=0.00..14.00 rows=1 width=44) (actual time=0.005..0.011 rows=28.00 loops=1)
Filter: (is_active AND (model = 'https://generativelanguage.googleapis.com/v1beta/openai|gemini-embedding-001|3072'::text))
Buffers: shared hit=2
->  Index Scan using ix_documents_checksum on documents d  (cost=0.14..24.50 rows=1 width=520) (actual time=0.002..0.002 rows=0.79 loops=28)
Index Cond: ((checksum)::text = r.checksum)
Filter: ((NOT is_deleted) AND (NOT COALESCE(is_public, false)) AND (id = r.document_id) AND (((workspace_id IS NULL) AND (owner_id = 1)) OR EXISTS(SubPlan 3)))
Rows Removed by Filter: 0
Index Searches: 28
Buffers: shared hit=89
SubPlan 3
->  Index Scan using workspaces_pkey on workspaces w  (cost=0.14..16.34 rows=1 width=0) (actual time=0.001..0.001 rows=0.67 loops=18)
Index Cond: (id = d.workspace_id)
Filter: ((NOT is_deleted) AND ((type)::text = 'group'::text) AND ((owner_id = 1) OR (ANY (id = (hashed SubPlan 2).col1))))
Rows Removed by Filter: 0
Index Searches: 14
Buffers: shared hit=30
SubPlan 2
->  Bitmap Heap Scan on workspace_members m  (cost=4.19..12.66 rows=5 width=4) (actual time=0.003..0.003 rows=1.00 loops=1)
Recheck Cond: (user_id = 1)
Heap Blocks: exact=1
Buffers: shared hit=2
->  Bitmap Index Scan on ix_workspace_members_user_id  (cost=0.00..4.19 rows=5 width=0) (actual time=0.001..0.001 rows=1.00 loops=1)
Index Cond: (user_id = 1)
Index Searches: 1
Buffers: shared hit=1
->  Bitmap Heap Scan on document_chunks c  (cost=4.16..9.50 rows=2 width=48) (actual time=0.002..0.002 rows=1.00 loops=22)
Recheck Cond: (run_id = r.id)
Filter: (embedding IS NOT NULL)
Heap Blocks: exact=22
Buffers: shared hit=44
->  Bitmap Index Scan on document_chunks_run_id_ordinal_key  (cost=0.00..4.16 rows=2 width=0) (actual time=0.000..0.000 rows=1.00 loops=22)
Index Cond: (run_id = r.id)
Index Searches: 22
Buffers: shared hit=22
Planning:
Buffers: shared hit=499
Planning Time: 0.894 ms
Execution Time: 0.417 ms
```

### hybrid — `CQ01`

SQL:

```sql
WITH visible AS ( SELECT d.id, d.title, d.content, d.workspace_id, d.checksum, d.search_vector FROM owned_or_group_documents(:uid) d WHERE NOT coalesce(d.is_public,false) ), q AS ( SELECT websearch_to_tsquery('simple',unaccent(:q)) AS ts, regexp_replace( regexp_replace( regexp_replace(lower(unaccent(:q)), '([[:alpha:]])([[:digit:]])', '\1 \2', 'g'), '([[:digit:]])([[:alpha:]])', '\1 \2', 'g'), '[^[:alnum:]]+', ' ', 'g') AS norm ), title_hits AS ( SELECT d.id AS document_id, CASE WHEN trim(q.norm) <> '' AND (' ' || trim(regexp_replace( regexp_replace( regexp_replace(lower(unaccent(coalesce(d.title,''))), '([[:alpha:]])([[:digit:]])', '\1 \2', 'g'), '([[:digit:]])([[:alpha:]])', '\1 \2', 'g'), '[^[:alnum:]]+', ' ', 'g')) || ' ') LIKE '% ' || trim(q.norm) || ' %' THEN 1 ELSE 0 END AS phrase, row_number() OVER ( ORDER BY CASE WHEN trim(q.norm) <> '' AND (' ' || trim(regexp_replace( regexp_replace( regexp_replace(lower(unaccent(coalesce(d.title,''))), '([[:alpha:]])([[:digit:]])', '\1 \2', 'g'), '([[:digit:]])([[:alpha:]])', '\1 \2', 'g'), '[^[:alnum:]]+', ' ', 'g')) || ' ') LIKE '% ' || trim(q.norm) || ' %' THEN 1 ELSE 0 END DESC, ts_rank(to_tsvector('simple',unaccent(coalesce(d.title,''))),q.ts) DESC,d.id) AS rank FROM visible d,q WHERE :title_enabled AND (to_tsvector('simple',unaccent(coalesce(d.title,''))) @@ q.ts OR (trim(q.norm) <> '' AND (' ' || trim(regexp_replace( regexp_replace( regexp_replace(lower(unaccent(coalesce(d.title,''))), '([[:alpha:]])([[:digit:]])', '\1 \2', 'g'), '([[:digit:]])([[:alpha:]])', '\1 \2', 'g'), '[^[:alnum:]]+', ' ', 'g')) || ' ') LIKE '% ' || trim(q.norm) || ' %')) ), lexical_hits AS ( SELECT d.id AS document_id,NULL::bigint AS chunk_id, ts_rank(to_tsvector('simple',unaccent(coalesce(d.content,''))),q.ts) AS score, CASE WHEN trim(q.norm) <> '' AND (' ' || trim(regexp_replace(regexp_replace(regexp_replace(lower(unaccent(coalesce(d.content,''))), '([[:alpha:]])([[:digit:]])', '\1 \2', 'g'), '([[:digit:]])([[:alpha:]])', '\1 \2', 'g'), '[^[:alnum:]]+', ' ', 'g')) || ' ') LIKE '% ' || trim(q.norm) || ' %' THEN 1 ELSE 0 END AS phrase FROM visible d,q WHERE :content_enabled AND to_tsvector('simple',unaccent(coalesce(d.content,''))) @@ q.ts UNION ALL SELECT d.id,c.id,ts_rank(c.search_vector,q.ts), CASE WHEN trim(q.norm) <> '' AND (' ' || trim(regexp_replace(regexp_replace(regexp_replace(lower(unaccent(coalesce(c.body,''))), '([[:alpha:]])([[:digit:]])', '\1 \2', 'g'), '([[:digit:]])([[:alpha:]])', '\1 \2', 'g'), '[^[:alnum:]]+', ' ', 'g')) || ' ') LIKE '% ' || trim(q.norm) || ' %' THEN 1 ELSE 0 END FROM visible d JOIN document_index_runs r ON r.document_id=d.id AND r.is_active AND r.checksum=d.checksum JOIN document_chunks c ON c.run_id=r.id CROSS JOIN q WHERE :content_enabled AND c.search_vector @@ q.ts ), lexical AS ( SELECT document_id,chunk_id,phrase,row_number() OVER (ORDER BY phrase DESC,score DESC,document_id) AS rank FROM (SELECT DISTINCT ON(document_id) document_id, first_value(chunk_id) OVER (PARTITION BY document_id ORDER BY phrase DESC,score DESC,(chunk_id IS NULL),chunk_id) AS chunk_id, max(score) OVER (PARTITION BY document_id) score, max(phrase) OVER (PARTITION BY document_id) phrase FROM lexical_hits) best ), semantic AS (SELECT NULL::integer document_id,NULL::bigint chunk_id,NULL::bigint rank WHERE false), content_semantic AS ( SELECT coalesce(l.document_id,s.document_id) AS document_id, CASE WHEN l.document_id IS NOT NULL THEN l.chunk_id ELSE s.chunk_id END AS chunk_id, l.rank AS content_rank,s.rank AS semantic_rank, coalesce(l.phrase,0) AS content_phrase FROM lexical l FULL JOIN semantic s USING(document_id) ), fused AS ( SELECT coalesce(t.document_id,b.document_id) AS id,b.chunk_id, t.rank AS title_rank,b.content_rank,b.semantic_rank, greatest(coalesce(t.phrase,0),coalesce(b.content_phrase,0)) AS phrase, coalesce(1.0/(60+t.rank),0)+coalesce(1.0/(60+b.content_rank),0) +coalesce(1.0/(60+b.semantic_rank),0) AS score FROM title_hits t FULL JOIN content_semantic b USING(document_id) ), page AS (SELECT * FROM fused ORDER BY phrase DESC,score DESC,id LIMIT :size OFFSET :offset) SELECT totals.total, p.id, d.title, d.workspace_id, c.id AS chunk_id, d.id AS document_id, c.run_id,coalesce(c.body,d.content) AS text,c.heading,c.source,c.location, p.title_rank,p.content_rank,p.semantic_rank,p.score FROM (SELECT count(*) AS total FROM fused) totals LEFT JOIN page p ON true LEFT JOIN visible d ON d.id=p.id LEFT JOIN document_chunks c ON c.id=p.chunk_id ORDER BY p.phrase DESC,p.score DESC,p.id
```

Plan:

```text
Sort  (cost=370.52..370.53 rows=2 width=740) (actual time=2.277..2.282 rows=2.00 loops=1)
Sort Key: p.phrase DESC, p.score DESC, p.id
Sort Method: quicksort  Memory: 26kB
Buffers: shared hit=134
CTE visible
->  Seq Scan on documents d_1  (cost=0.00..337.00 rows=3 width=1104) (actual time=0.006..0.054 rows=24.00 loops=1)
Filter: ((NOT is_deleted) AND (NOT COALESCE(is_public, false)) AND (((workspace_id IS NULL) AND (owner_id = 1)) OR EXISTS(SubPlan 3)))
Rows Removed by Filter: 6
Buffers: shared hit=38
SubPlan 3
->  Index Scan using workspaces_pkey on workspaces w  (cost=0.14..16.34 rows=1 width=0) (actual time=0.001..0.001 rows=0.68 loops=19)
Index Cond: (id = d_1.workspace_id)
Filter: ((NOT is_deleted) AND ((type)::text = 'group'::text) AND ((owner_id = 1) OR (ANY (id = (hashed SubPlan 2).col1))))
Rows Removed by Filter: 0
Index Searches: 15
Buffers: shared hit=32
SubPlan 2
->  Bitmap Heap Scan on workspace_members m  (cost=4.19..12.66 rows=5 width=4) (actual time=0.006..0.006 rows=1.00 loops=1)
Recheck Cond: (user_id = 1)
Heap Blocks: exact=1
Buffers: shared hit=2
->  Bitmap Index Scan on ix_workspace_members_user_id  (cost=0.00..4.19 rows=5 width=0) (actual time=0.002..0.002 rows=1.00 loops=1)
Index Cond: (user_id = 1)
Index Searches: 1
Buffers: shared hit=1
CTE q
->  Result  (cost=0.00..0.28 rows=1 width=64) (actual time=0.687..0.687 rows=1.00 loops=1)
Buffers: shared hit=29
CTE fused
->  Hash Full Join  (cost=17.80..18.20 rows=2 width=72) (actual time=2.212..2.215 rows=2.00 loops=1)
Hash Cond: (d_2.id = (COALESCE(best.document_id, (NULL::integer))))
Buffers: shared hit=124
->  WindowAgg  (cost=1.28..1.59 rows=1 width=20) (actual time=0.179..0.179 rows=0.00 loops=1)
Window: w1 AS (ORDER BY (CASE WHEN ((TRIM(BOTH FROM q.norm) <> ''::text) AND (((' '::text || TRIM(BOTH FROM regexp_replace(regexp_replace(regexp_replace(lower(unaccent((COALESCE(d_2.title, ''::character varying))::text)), '([[:alpha:]])([[:digit:]])'::text, '\1 \2'::text, 'g'::text), '([[:digit:]])([[:alpha:]])'::text, '\1 \2'::text, 'g'::text), '[^[:alnum:]]+'::text, ' '::text, 'g'::text))) || ' '::text) ~~ (('% '::text || TRIM(BOTH FROM q.norm)) || ' %'::text))) THEN 1 ELSE 0 END), (ts_rank(to_tsvector('simple'::regconfig, unaccent((COALESCE(d_2.title, ''::character varying))::text)), q.ts)), d_2.id ROWS UNBOUNDED PRECEDING)
->  Sort  (cost=1.28..1.28 rows=1 width=12) (actual time=0.178..0.179 rows=0.00 loops=1)
Sort Key: (CASE WHEN ((TRIM(BOTH FROM q.norm) <> ''::text) AND (((' '::text || TRIM(BOTH FROM regexp_replace(regexp_replace(regexp_replace(lower(unaccent((COALESCE(d_2.title, ''::character varying))::text)), '([[:alpha:]])([[:digit:]])'::text, '\1 \2'::text, 'g'::text), '([[:digit:]])([[:alpha:]])'::text, '\1 \2'::text, 'g'::text), '[^[:alnum:]]+'::text, ' '::text, 'g'::text))) || ' '::text) ~~ (('% '::text || TRIM(BOTH FROM q.norm)) || ' %'::text))) THEN 1 ELSE 0 END) DESC, (ts_rank(to_tsvector('simple'::regconfig, unaccent((COALESCE(d_2.title, ''::character varying))::text)), q.ts)) DESC, d_2.id
Sort Method: quicksort  Memory: 25kB
->  Nested Loop  (cost=0.00..1.27 rows=1 width=12) (actual time=0.173..0.173 rows=0.00 loops=1)
Join Filter: ((to_tsvector('simple'::regconfig, unaccent((COALESCE(d_2.title, ''::character varying))::text)) @@ q.ts) OR ((TRIM(BOTH FROM q.norm) <> ''::text) AND (((' '::text || TRIM(BOTH FROM regexp_replace(regexp_replace(regexp_replace(lower(unaccent((COALESCE(d_2.title, ''::character varying))::text)), '([[:alpha:]])([[:digit:]])'::text, '\1 \2'::text, 'g'::text), '([[:digit:]])([[:alpha:]])'::text, '\1 \2'::text, 'g'::text), '[^[:alnum:]]+'::text, ' '::text, 'g'::text))) || ' '::text) ~~ (('% '::text || TRIM(BOTH FROM q.norm)) || ' %'::text))))
Rows Removed by Join Filter: 24
->  CTE Scan on q  (cost=0.00..0.02 rows=1 width=64) (actual time=0.000..0.000 rows=1.00 loops=1)
Storage: Memory  Maximum Storage: 17kB
->  CTE Scan on visible d_2  (cost=0.00..0.06 rows=3 width=520) (actual time=0.000..0.007 rows=24.00 loops=1)
Storage: Memory  Maximum Storage: 42kB
->  Hash  (cost=16.50..16.50 rows=2 width=32) (actual time=2.025..2.027 rows=2.00 loops=1)
Buckets: 1024  Batches: 1  Memory Usage: 9kB
Buffers: shared hit=124
->  Hash Full Join  (cost=16.44..16.50 rows=2 width=32) (actual time=2.021..2.025 rows=2.00 loops=1)
Hash Cond: (best.document_id = (NULL::integer))
Buffers: shared hit=124
->  WindowAgg  (cost=16.44..16.46 rows=2 width=28) (actual time=2.007..2.010 rows=2.00 loops=1)
Window: w1 AS (ORDER BY best.phrase, best.score, best.document_id ROWS UNBOUNDED PRECEDING)
Storage: Memory  Maximum Storage: 17kB
Buffers: shared hit=124
->  Sort  (cost=16.42..16.42 rows=2 width=20) (actual time=2.004..2.006 rows=2.00 loops=1)
Sort Key: best.phrase DESC, best.score DESC, best.document_id
Sort Method: quicksort  Memory: 25kB
Buffers: shared hit=124
->  Subquery Scan on best  (cost=16.29..16.41 rows=2 width=20) (actual time=1.985..1.989 rows=2.00 loops=1)
Buffers: shared hit=121
->  Unique  (cost=16.29..16.39 rows=2 width=37) (actual time=1.985..1.988 rows=2.00 loops=1)
Buffers: shared hit=121
->  WindowAgg  (cost=16.29..16.38 rows=2 width=37) (actual time=1.984..1.988 rows=4.00 loops=1)
Window: w2 AS (PARTITION BY d_3.id)
Storage: Memory  Maximum Storage: 17kB
Buffers: shared hit=121
->  WindowAgg  (cost=16.29..16.35 rows=2 width=29) (actual time=1.975..1.979 rows=4.00 loops=1)
Window: w1 AS (PARTITION BY d_3.id ORDER BY (CASE WHEN ((TRIM(BOTH FROM q_1.norm) <> ''::text) AND (((' '::text || TRIM(BOTH FROM regexp_replace(regexp_replace(regexp_replace(lower(unaccent(COALESCE(d_3.content, ''::text))), '([[:alpha:]])([[:digit:]])'::text, '\1 \2'::text, 'g'::text), '([[:digit:]])([[:alpha:]])'::text, '\1 \2'::text, 'g'::text), '[^[:alnum:]]+'::text, ' '::text, 'g'::text))) || ' '::text) ~~ (('% '::text || TRIM(BOTH FROM q_1.norm)) || ' %'::text))) THEN 1 ELSE 0 END), (ts_rank(to_tsvector('simple'::regconfig, unaccent(COALESCE(d_3.content, ''::text))), q_1.ts)), (((NULL::bigint) IS NULL)), (NULL::bigint))
Storage: Memory  Maximum Storage: 17kB
Buffers: shared hit=121
->  Sort  (cost=16.29..16.30 rows=2 width=21) (actual time=1.971..1.973 rows=4.00 loops=1)
Sort Key: d_3.id, (CASE WHEN ((TRIM(BOTH FROM q_1.norm) <> ''::text) AND (((' '::text || TRIM(BOTH FROM regexp_replace(regexp_replace(regexp_replace(lower(unaccent(COALESCE(d_3.content, ''::text))), '([[:alpha:]])([[:digit:]])'::text, '\1 \2'::text, 'g'::text), '([[:digit:]])([[:alpha:]])'::text, '\1 \2'::text, 'g'::text), '[^[:alnum:]]+'::text, ' '::text, 'g'::text))) || ' '::text) ~~ (('% '::text || TRIM(BOTH FROM q_1.norm)) || ' %'::text))) THEN 1 ELSE 0 END) DESC, (ts_rank(to_tsvector('simple'::regconfig, unaccent(COALESCE(d_3.content, ''::text))), q_1.ts)) DESC, (((NULL::bigint) IS NULL)), (NULL::bigint)
Sort Method: quicksort  Memory: 25kB
Buffers: shared hit=121
->  Result  (cost=0.00..16.28 rows=2 width=21) (actual time=0.854..1.948 rows=4.00 loops=1)
Buffers: shared hit=113
->  Append  (cost=0.00..16.26 rows=2 width=20) (actual time=0.853..1.947 rows=4.00 loops=1)
Buffers: shared hit=113
->  Nested Loop  (cost=0.00..1.17 rows=1 width=20) (actual time=0.853..1.782 rows=2.00 loops=1)
Join Filter: (to_tsvector('simple'::regconfig, unaccent(COALESCE(d_3.content, ''::text))) @@ q_1.ts)
Rows Removed by Join Filter: 22
Buffers: shared hit=67
->  CTE Scan on q q_1  (cost=0.00..0.02 rows=1 width=64) (actual time=0.689..0.689 rows=1.00 loops=1)
Storage: Memory  Maximum Storage: 17kB
Buffers: shared hit=29
->  CTE Scan on visible d_3  (cost=0.00..0.06 rows=3 width=36) (actual time=0.008..0.074 rows=24.00 loops=1)
Storage: Memory  Maximum Storage: 42kB
Buffers: shared hit=38
->  Nested Loop  (cost=0.25..15.09 rows=1 width=20) (actual time=0.081..0.164 rows=2.00 loops=1)
Join Filter: (c_1.search_vector @@ q_2.ts)
Rows Removed by Join Filter: 20
Buffers: shared hit=46
->  Nested Loop  (cost=0.25..15.02 rows=1 width=76) (actual time=0.038..0.075 rows=22.00 loops=1)
Buffers: shared hit=46
->  Hash Join  (cost=0.10..14.52 rows=1 width=12) (actual time=0.032..0.043 rows=22.00 loops=1)
Hash Cond: ((r.document_id = d_4.id) AND (r.checksum = (d_4.checksum)::text))
Buffers: shared hit=2
->  Seq Scan on document_index_runs r  (cost=0.00..13.20 rows=160 width=44) (actual time=0.003..0.008 rows=28.00 loops=1)
Filter: is_active
Buffers: shared hit=2
->  Hash  (cost=0.06..0.06 rows=3 width=520) (actual time=0.024..0.024 rows=24.00 loops=1)
Buckets: 1024  Batches: 1  Memory Usage: 11kB
->  CTE Scan on visible d_4  (cost=0.00..0.06 rows=3 width=520) (actual time=0.000..0.007 rows=24.00 loops=1)
Storage: Memory  Maximum Storage: 42kB
->  Index Scan using document_chunks_run_id_ordinal_key on document_chunks c_1  (cost=0.15..0.48 rows=2 width=80) (actual time=0.001..0.001 rows=1.00 loops=22)
Index Cond: (run_id = r.id)
Index Searches: 22
Buffers: shared hit=44
->  CTE Scan on q q_2  (cost=0.00..0.02 rows=1 width=64) (actual time=0.000..0.000 rows=1.00 loops=22)
Storage: Memory  Maximum Storage: 17kB
->  Hash  (cost=0.00..0.00 rows=0 width=0) (actual time=0.001..0.001 rows=0.00 loops=1)
Buckets: 1024  Batches: 1  Memory Usage: 8kB
->  Result  (cost=0.00..0.00 rows=0 width=0) (actual time=0.001..0.001 rows=0.00 loops=1)
One-Time Filter: false
->  Nested Loop Left Join  (cost=0.15..15.03 rows=2 width=740) (actual time=2.238..2.260 rows=2.00 loops=1)
Buffers: shared hit=128
->  Aggregate  (cost=0.04..0.06 rows=1 width=8) (actual time=2.216..2.216 rows=1.00 loops=1)
Buffers: shared hit=124
->  CTE Scan on fused  (cost=0.00..0.04 rows=2 width=0) (actual time=2.213..2.214 rows=2.00 loops=1)
Storage: Memory  Maximum Storage: 17kB
Buffers: shared hit=124
->  Nested Loop Left Join  (cost=0.10..14.96 rows=2 width=764) (actual time=0.020..0.042 rows=2.00 loops=1)
Join Filter: (d.id = p.id)
Rows Removed by Join Filter: 46
Buffers: shared hit=4
->  Hash Right Join  (cost=0.10..14.79 rows=2 width=208) (actual time=0.019..0.026 rows=2.00 loops=1)
Hash Cond: (c.id = p.chunk_id)
Buffers: shared hit=4
->  Seq Scan on document_chunks c  (cost=0.00..13.40 rows=340 width=144) (actual time=0.002..0.004 rows=28.00 loops=1)
Buffers: shared hit=4
->  Hash  (cost=0.07..0.07 rows=2 width=72) (actual time=0.010..0.011 rows=2.00 loops=1)
Buckets: 1024  Batches: 1  Memory Usage: 9kB
->  Subquery Scan on p  (cost=0.05..0.07 rows=2 width=72) (actual time=0.008..0.009 rows=2.00 loops=1)
->  Limit  (cost=0.05..0.06 rows=2 width=72) (actual time=0.008..0.008 rows=2.00 loops=1)
->  Sort  (cost=0.05..0.06 rows=2 width=72) (actual time=0.007..0.007 rows=2.00 loops=1)
Sort Key: fused_1.phrase DESC, fused_1.score DESC, fused_1.id
Sort Method: quicksort  Memory: 25kB
->  CTE Scan on fused fused_1  (cost=0.00..0.04 rows=2 width=72) (actual time=0.000..0.000 rows=2.00 loops=1)
Storage: Memory  Maximum Storage: 17kB
->  CTE Scan on visible d  (cost=0.00..0.06 rows=3 width=556) (actual time=0.000..0.006 rows=24.00 loops=2)
Storage: Memory  Maximum Storage: 42kB
Planning:
Buffers: shared hit=797
Planning Time: 1.762 ms
Execution Time: 2.808 ms
```

### hybrid — `EQ01`

SQL:

```sql
WITH visible AS ( SELECT d.id, d.title, d.content, d.workspace_id, d.checksum, d.search_vector FROM owned_or_group_documents(:uid) d WHERE NOT coalesce(d.is_public,false) ), q AS ( SELECT websearch_to_tsquery('simple',unaccent(:q)) AS ts, regexp_replace( regexp_replace( regexp_replace(lower(unaccent(:q)), '([[:alpha:]])([[:digit:]])', '\1 \2', 'g'), '([[:digit:]])([[:alpha:]])', '\1 \2', 'g'), '[^[:alnum:]]+', ' ', 'g') AS norm ), title_hits AS ( SELECT d.id AS document_id, CASE WHEN trim(q.norm) <> '' AND (' ' || trim(regexp_replace( regexp_replace( regexp_replace(lower(unaccent(coalesce(d.title,''))), '([[:alpha:]])([[:digit:]])', '\1 \2', 'g'), '([[:digit:]])([[:alpha:]])', '\1 \2', 'g'), '[^[:alnum:]]+', ' ', 'g')) || ' ') LIKE '% ' || trim(q.norm) || ' %' THEN 1 ELSE 0 END AS phrase, row_number() OVER ( ORDER BY CASE WHEN trim(q.norm) <> '' AND (' ' || trim(regexp_replace( regexp_replace( regexp_replace(lower(unaccent(coalesce(d.title,''))), '([[:alpha:]])([[:digit:]])', '\1 \2', 'g'), '([[:digit:]])([[:alpha:]])', '\1 \2', 'g'), '[^[:alnum:]]+', ' ', 'g')) || ' ') LIKE '% ' || trim(q.norm) || ' %' THEN 1 ELSE 0 END DESC, ts_rank(to_tsvector('simple',unaccent(coalesce(d.title,''))),q.ts) DESC,d.id) AS rank FROM visible d,q WHERE :title_enabled AND (to_tsvector('simple',unaccent(coalesce(d.title,''))) @@ q.ts OR (trim(q.norm) <> '' AND (' ' || trim(regexp_replace( regexp_replace( regexp_replace(lower(unaccent(coalesce(d.title,''))), '([[:alpha:]])([[:digit:]])', '\1 \2', 'g'), '([[:digit:]])([[:alpha:]])', '\1 \2', 'g'), '[^[:alnum:]]+', ' ', 'g')) || ' ') LIKE '% ' || trim(q.norm) || ' %')) ), lexical_hits AS ( SELECT d.id AS document_id,NULL::bigint AS chunk_id, ts_rank(to_tsvector('simple',unaccent(coalesce(d.content,''))),q.ts) AS score, CASE WHEN trim(q.norm) <> '' AND (' ' || trim(regexp_replace(regexp_replace(regexp_replace(lower(unaccent(coalesce(d.content,''))), '([[:alpha:]])([[:digit:]])', '\1 \2', 'g'), '([[:digit:]])([[:alpha:]])', '\1 \2', 'g'), '[^[:alnum:]]+', ' ', 'g')) || ' ') LIKE '% ' || trim(q.norm) || ' %' THEN 1 ELSE 0 END AS phrase FROM visible d,q WHERE :content_enabled AND to_tsvector('simple',unaccent(coalesce(d.content,''))) @@ q.ts UNION ALL SELECT d.id,c.id,ts_rank(c.search_vector,q.ts), CASE WHEN trim(q.norm) <> '' AND (' ' || trim(regexp_replace(regexp_replace(regexp_replace(lower(unaccent(coalesce(c.body,''))), '([[:alpha:]])([[:digit:]])', '\1 \2', 'g'), '([[:digit:]])([[:alpha:]])', '\1 \2', 'g'), '[^[:alnum:]]+', ' ', 'g')) || ' ') LIKE '% ' || trim(q.norm) || ' %' THEN 1 ELSE 0 END FROM visible d JOIN document_index_runs r ON r.document_id=d.id AND r.is_active AND r.checksum=d.checksum JOIN document_chunks c ON c.run_id=r.id CROSS JOIN q WHERE :content_enabled AND c.search_vector @@ q.ts ), lexical AS ( SELECT document_id,chunk_id,phrase,row_number() OVER (ORDER BY phrase DESC,score DESC,document_id) AS rank FROM (SELECT DISTINCT ON(document_id) document_id, first_value(chunk_id) OVER (PARTITION BY document_id ORDER BY phrase DESC,score DESC,(chunk_id IS NULL),chunk_id) AS chunk_id, max(score) OVER (PARTITION BY document_id) score, max(phrase) OVER (PARTITION BY document_id) phrase FROM lexical_hits) best ), semantic AS (SELECT NULL::integer document_id,NULL::bigint chunk_id,NULL::bigint rank WHERE false), content_semantic AS ( SELECT coalesce(l.document_id,s.document_id) AS document_id, CASE WHEN l.document_id IS NOT NULL THEN l.chunk_id ELSE s.chunk_id END AS chunk_id, l.rank AS content_rank,s.rank AS semantic_rank, coalesce(l.phrase,0) AS content_phrase FROM lexical l FULL JOIN semantic s USING(document_id) ), fused AS ( SELECT coalesce(t.document_id,b.document_id) AS id,b.chunk_id, t.rank AS title_rank,b.content_rank,b.semantic_rank, greatest(coalesce(t.phrase,0),coalesce(b.content_phrase,0)) AS phrase, coalesce(1.0/(60+t.rank),0)+coalesce(1.0/(60+b.content_rank),0) +coalesce(1.0/(60+b.semantic_rank),0) AS score FROM title_hits t FULL JOIN content_semantic b USING(document_id) ), page AS (SELECT * FROM fused ORDER BY phrase DESC,score DESC,id LIMIT :size OFFSET :offset) SELECT totals.total, p.id, d.title, d.workspace_id, c.id AS chunk_id, d.id AS document_id, c.run_id,coalesce(c.body,d.content) AS text,c.heading,c.source,c.location, p.title_rank,p.content_rank,p.semantic_rank,p.score FROM (SELECT count(*) AS total FROM fused) totals LEFT JOIN page p ON true LEFT JOIN visible d ON d.id=p.id LEFT JOIN document_chunks c ON c.id=p.chunk_id ORDER BY p.phrase DESC,p.score DESC,p.id
```

Plan:

```text
Sort  (cost=370.52..370.53 rows=2 width=740) (actual time=2.192..2.197 rows=1.00 loops=1)
Sort Key: p.phrase DESC, p.score DESC, p.id
Sort Method: quicksort  Memory: 25kB
Buffers: shared hit=134
CTE visible
->  Seq Scan on documents d_1  (cost=0.00..337.00 rows=3 width=1104) (actual time=0.006..0.054 rows=24.00 loops=1)
Filter: ((NOT is_deleted) AND (NOT COALESCE(is_public, false)) AND (((workspace_id IS NULL) AND (owner_id = 1)) OR EXISTS(SubPlan 3)))
Rows Removed by Filter: 6
Buffers: shared hit=38
SubPlan 3
->  Index Scan using workspaces_pkey on workspaces w  (cost=0.14..16.34 rows=1 width=0) (actual time=0.001..0.001 rows=0.68 loops=19)
Index Cond: (id = d_1.workspace_id)
Filter: ((NOT is_deleted) AND ((type)::text = 'group'::text) AND ((owner_id = 1) OR (ANY (id = (hashed SubPlan 2).col1))))
Rows Removed by Filter: 0
Index Searches: 15
Buffers: shared hit=32
SubPlan 2
->  Bitmap Heap Scan on workspace_members m  (cost=4.19..12.66 rows=5 width=4) (actual time=0.005..0.006 rows=1.00 loops=1)
Recheck Cond: (user_id = 1)
Heap Blocks: exact=1
Buffers: shared hit=2
->  Bitmap Index Scan on ix_workspace_members_user_id  (cost=0.00..4.19 rows=5 width=0) (actual time=0.002..0.002 rows=1.00 loops=1)
Index Cond: (user_id = 1)
Index Searches: 1
Buffers: shared hit=1
CTE q
->  Result  (cost=0.00..0.28 rows=1 width=64) (actual time=0.723..0.724 rows=1.00 loops=1)
Buffers: shared hit=29
CTE fused
->  Hash Full Join  (cost=17.80..18.20 rows=2 width=72) (actual time=2.141..2.144 rows=1.00 loops=1)
Hash Cond: (d_2.id = (COALESCE(best.document_id, (NULL::integer))))
Buffers: shared hit=124
->  WindowAgg  (cost=1.28..1.59 rows=1 width=20) (actual time=0.186..0.187 rows=0.00 loops=1)
Window: w1 AS (ORDER BY (CASE WHEN ((TRIM(BOTH FROM q.norm) <> ''::text) AND (((' '::text || TRIM(BOTH FROM regexp_replace(regexp_replace(regexp_replace(lower(unaccent((COALESCE(d_2.title, ''::character varying))::text)), '([[:alpha:]])([[:digit:]])'::text, '\1 \2'::text, 'g'::text), '([[:digit:]])([[:alpha:]])'::text, '\1 \2'::text, 'g'::text), '[^[:alnum:]]+'::text, ' '::text, 'g'::text))) || ' '::text) ~~ (('% '::text || TRIM(BOTH FROM q.norm)) || ' %'::text))) THEN 1 ELSE 0 END), (ts_rank(to_tsvector('simple'::regconfig, unaccent((COALESCE(d_2.title, ''::character varying))::text)), q.ts)), d_2.id ROWS UNBOUNDED PRECEDING)
->  Sort  (cost=1.28..1.28 rows=1 width=12) (actual time=0.186..0.186 rows=0.00 loops=1)
Sort Key: (CASE WHEN ((TRIM(BOTH FROM q.norm) <> ''::text) AND (((' '::text || TRIM(BOTH FROM regexp_replace(regexp_replace(regexp_replace(lower(unaccent((COALESCE(d_2.title, ''::character varying))::text)), '([[:alpha:]])([[:digit:]])'::text, '\1 \2'::text, 'g'::text), '([[:digit:]])([[:alpha:]])'::text, '\1 \2'::text, 'g'::text), '[^[:alnum:]]+'::text, ' '::text, 'g'::text))) || ' '::text) ~~ (('% '::text || TRIM(BOTH FROM q.norm)) || ' %'::text))) THEN 1 ELSE 0 END) DESC, (ts_rank(to_tsvector('simple'::regconfig, unaccent((COALESCE(d_2.title, ''::character varying))::text)), q.ts)) DESC, d_2.id
Sort Method: quicksort  Memory: 25kB
->  Nested Loop  (cost=0.00..1.27 rows=1 width=12) (actual time=0.182..0.182 rows=0.00 loops=1)
Join Filter: ((to_tsvector('simple'::regconfig, unaccent((COALESCE(d_2.title, ''::character varying))::text)) @@ q.ts) OR ((TRIM(BOTH FROM q.norm) <> ''::text) AND (((' '::text || TRIM(BOTH FROM regexp_replace(regexp_replace(regexp_replace(lower(unaccent((COALESCE(d_2.title, ''::character varying))::text)), '([[:alpha:]])([[:digit:]])'::text, '\1 \2'::text, 'g'::text), '([[:digit:]])([[:alpha:]])'::text, '\1 \2'::text, 'g'::text), '[^[:alnum:]]+'::text, ' '::text, 'g'::text))) || ' '::text) ~~ (('% '::text || TRIM(BOTH FROM q.norm)) || ' %'::text))))
Rows Removed by Join Filter: 24
->  CTE Scan on q  (cost=0.00..0.02 rows=1 width=64) (actual time=0.000..0.000 rows=1.00 loops=1)
Storage: Memory  Maximum Storage: 17kB
->  CTE Scan on visible d_2  (cost=0.00..0.06 rows=3 width=520) (actual time=0.000..0.015 rows=24.00 loops=1)
Storage: Memory  Maximum Storage: 42kB
->  Hash  (cost=16.50..16.50 rows=2 width=32) (actual time=1.946..1.948 rows=1.00 loops=1)
Buckets: 1024  Batches: 1  Memory Usage: 9kB
Buffers: shared hit=124
->  Hash Full Join  (cost=16.44..16.50 rows=2 width=32) (actual time=1.942..1.946 rows=1.00 loops=1)
Hash Cond: (best.document_id = (NULL::integer))
Buffers: shared hit=124
->  WindowAgg  (cost=16.44..16.46 rows=2 width=28) (actual time=1.935..1.937 rows=1.00 loops=1)
Window: w1 AS (ORDER BY best.phrase, best.score, best.document_id ROWS UNBOUNDED PRECEDING)
Storage: Memory  Maximum Storage: 17kB
Buffers: shared hit=124
->  Sort  (cost=16.42..16.42 rows=2 width=20) (actual time=1.932..1.934 rows=1.00 loops=1)
Sort Key: best.phrase DESC, best.score DESC, best.document_id
Sort Method: quicksort  Memory: 25kB
Buffers: shared hit=124
->  Subquery Scan on best  (cost=16.29..16.41 rows=2 width=20) (actual time=1.919..1.922 rows=1.00 loops=1)
Buffers: shared hit=121
->  Unique  (cost=16.29..16.39 rows=2 width=37) (actual time=1.919..1.921 rows=1.00 loops=1)
Buffers: shared hit=121
->  WindowAgg  (cost=16.29..16.38 rows=2 width=37) (actual time=1.918..1.920 rows=2.00 loops=1)
Window: w2 AS (PARTITION BY d_3.id)
Storage: Memory  Maximum Storage: 17kB
Buffers: shared hit=121
->  WindowAgg  (cost=16.29..16.35 rows=2 width=29) (actual time=1.914..1.916 rows=2.00 loops=1)
Window: w1 AS (PARTITION BY d_3.id ORDER BY (CASE WHEN ((TRIM(BOTH FROM q_1.norm) <> ''::text) AND (((' '::text || TRIM(BOTH FROM regexp_replace(regexp_replace(regexp_replace(lower(unaccent(COALESCE(d_3.content, ''::text))), '([[:alpha:]])([[:digit:]])'::text, '\1 \2'::text, 'g'::text), '([[:digit:]])([[:alpha:]])'::text, '\1 \2'::text, 'g'::text), '[^[:alnum:]]+'::text, ' '::text, 'g'::text))) || ' '::text) ~~ (('% '::text || TRIM(BOTH FROM q_1.norm)) || ' %'::text))) THEN 1 ELSE 0 END), (ts_rank(to_tsvector('simple'::regconfig, unaccent(COALESCE(d_3.content, ''::text))), q_1.ts)), (((NULL::bigint) IS NULL)), (NULL::bigint))
Storage: Memory  Maximum Storage: 17kB
Buffers: shared hit=121
->  Sort  (cost=16.29..16.30 rows=2 width=21) (actual time=1.909..1.911 rows=2.00 loops=1)
Sort Key: d_3.id, (CASE WHEN ((TRIM(BOTH FROM q_1.norm) <> ''::text) AND (((' '::text || TRIM(BOTH FROM regexp_replace(regexp_replace(regexp_replace(lower(unaccent(COALESCE(d_3.content, ''::text))), '([[:alpha:]])([[:digit:]])'::text, '\1 \2'::text, 'g'::text), '([[:digit:]])([[:alpha:]])'::text, '\1 \2'::text, 'g'::text), '[^[:alnum:]]+'::text, ' '::text, 'g'::text))) || ' '::text) ~~ (('% '::text || TRIM(BOTH FROM q_1.norm)) || ' %'::text))) THEN 1 ELSE 0 END) DESC, (ts_rank(to_tsvector('simple'::regconfig, unaccent(COALESCE(d_3.content, ''::text))), q_1.ts)) DESC, (((NULL::bigint) IS NULL)), (NULL::bigint)
Sort Method: quicksort  Memory: 25kB
Buffers: shared hit=121
->  Result  (cost=0.00..16.28 rows=2 width=21) (actual time=1.329..1.897 rows=2.00 loops=1)
Buffers: shared hit=113
->  Append  (cost=0.00..16.26 rows=2 width=20) (actual time=1.329..1.897 rows=2.00 loops=1)
Buffers: shared hit=113
->  Nested Loop  (cost=0.00..1.17 rows=1 width=20) (actual time=1.329..1.769 rows=1.00 loops=1)
Join Filter: (to_tsvector('simple'::regconfig, unaccent(COALESCE(d_3.content, ''::text))) @@ q_1.ts)
Rows Removed by Join Filter: 23
Buffers: shared hit=67
->  CTE Scan on q q_1  (cost=0.00..0.02 rows=1 width=64) (actual time=0.725..0.725 rows=1.00 loops=1)
Storage: Memory  Maximum Storage: 17kB
Buffers: shared hit=29
->  CTE Scan on visible d_3  (cost=0.00..0.06 rows=3 width=36) (actual time=0.008..0.074 rows=24.00 loops=1)
Storage: Memory  Maximum Storage: 42kB
Buffers: shared hit=38
->  Nested Loop  (cost=0.25..15.09 rows=1 width=20) (actual time=0.088..0.127 rows=1.00 loops=1)
Join Filter: (c_1.search_vector @@ q_2.ts)
Rows Removed by Join Filter: 21
Buffers: shared hit=46
->  Nested Loop  (cost=0.25..15.02 rows=1 width=76) (actual time=0.030..0.081 rows=22.00 loops=1)
Buffers: shared hit=46
->  Hash Join  (cost=0.10..14.52 rows=1 width=12) (actual time=0.025..0.036 rows=22.00 loops=1)
Hash Cond: ((r.document_id = d_4.id) AND (r.checksum = (d_4.checksum)::text))
Buffers: shared hit=2
->  Seq Scan on document_index_runs r  (cost=0.00..13.20 rows=160 width=44) (actual time=0.003..0.009 rows=28.00 loops=1)
Filter: is_active
Buffers: shared hit=2
->  Hash  (cost=0.06..0.06 rows=3 width=520) (actual time=0.015..0.015 rows=24.00 loops=1)
Buckets: 1024  Batches: 1  Memory Usage: 11kB
->  CTE Scan on visible d_4  (cost=0.00..0.06 rows=3 width=520) (actual time=0.001..0.007 rows=24.00 loops=1)
Storage: Memory  Maximum Storage: 42kB
->  Index Scan using document_chunks_run_id_ordinal_key on document_chunks c_1  (cost=0.15..0.48 rows=2 width=80) (actual time=0.002..0.002 rows=1.00 loops=22)
Index Cond: (run_id = r.id)
Index Searches: 22
Buffers: shared hit=44
->  CTE Scan on q q_2  (cost=0.00..0.02 rows=1 width=64) (actual time=0.000..0.000 rows=1.00 loops=22)
Storage: Memory  Maximum Storage: 17kB
->  Hash  (cost=0.00..0.00 rows=0 width=0) (actual time=0.001..0.001 rows=0.00 loops=1)
Buckets: 1024  Batches: 1  Memory Usage: 8kB
->  Result  (cost=0.00..0.00 rows=0 width=0) (actual time=0.001..0.001 rows=0.00 loops=1)
One-Time Filter: false
->  Nested Loop Left Join  (cost=0.15..15.03 rows=2 width=740) (actual time=2.172..2.182 rows=1.00 loops=1)
Buffers: shared hit=128
->  Aggregate  (cost=0.04..0.06 rows=1 width=8) (actual time=2.145..2.145 rows=1.00 loops=1)
Buffers: shared hit=124
->  CTE Scan on fused  (cost=0.00..0.04 rows=2 width=0) (actual time=2.143..2.143 rows=1.00 loops=1)
Storage: Memory  Maximum Storage: 17kB
Buffers: shared hit=124
->  Nested Loop Left Join  (cost=0.10..14.96 rows=2 width=764) (actual time=0.027..0.035 rows=1.00 loops=1)
Join Filter: (d.id = p.id)
Rows Removed by Join Filter: 23
Buffers: shared hit=4
->  Hash Right Join  (cost=0.10..14.79 rows=2 width=208) (actual time=0.022..0.026 rows=1.00 loops=1)
Hash Cond: (c.id = p.chunk_id)
Buffers: shared hit=4
->  Seq Scan on document_chunks c  (cost=0.00..13.40 rows=340 width=144) (actual time=0.002..0.004 rows=28.00 loops=1)
Buffers: shared hit=4
->  Hash  (cost=0.07..0.07 rows=2 width=72) (actual time=0.008..0.008 rows=1.00 loops=1)
Buckets: 1024  Batches: 1  Memory Usage: 9kB
->  Subquery Scan on p  (cost=0.05..0.07 rows=2 width=72) (actual time=0.006..0.007 rows=1.00 loops=1)
->  Limit  (cost=0.05..0.06 rows=2 width=72) (actual time=0.006..0.006 rows=1.00 loops=1)
->  Sort  (cost=0.05..0.06 rows=2 width=72) (actual time=0.005..0.006 rows=1.00 loops=1)
Sort Key: fused_1.phrase DESC, fused_1.score DESC, fused_1.id
Sort Method: quicksort  Memory: 25kB
->  CTE Scan on fused fused_1  (cost=0.00..0.04 rows=2 width=72) (actual time=0.000..0.000 rows=1.00 loops=1)
Storage: Memory  Maximum Storage: 17kB
->  CTE Scan on visible d  (cost=0.00..0.06 rows=3 width=556) (actual time=0.000..0.008 rows=24.00 loops=1)
Storage: Memory  Maximum Storage: 42kB
Planning:
Buffers: shared hit=792
Planning Time: 1.738 ms
Execution Time: 2.655 ms
```

## Ghi chú phương pháp

- Chỉ 30 tài liệu/60 câu tổng hợp; không phải dữ liệu thật.
- Latency đo retrieval, không tính chi phí gọi embedding (vector đã cache).
- EXPLAIN chạy trên cùng SQL/params với truy vấn benchmark; PLAN có thể đổi theo hardware.
- Khi pgvector khuyết, vector/hybrid bị bỏ qua và ghi unavailable.
- Keyword dùng `SearchService.full_text_search`; hybrid dùng `evidence_search.search` nguyên vẹn.
- Vector-only dùng branch semantic của hybrid, scope `evidence_search._VISIBLE`.
