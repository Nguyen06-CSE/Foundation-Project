WITH active AS (
                SELECT DISTINCT document_id FROM download_logs
                WHERE created_at > %(at)s - interval '48 hours'
            ), totals AS (
                SELECT l.document_id,
                       count(*) FILTER (WHERE action = 'DOCUMENT_VIEWED') AS views,
                       count(*) FILTER (WHERE action = 'DOCUMENT_DOWNLOADED') AS downloads,
                       count(*) FILTER (WHERE action = 'DOCUMENT_SAVED') AS saves,
                       count(*) FILTER (WHERE action IN ('DOCUMENT_SHARED', 'DOCUMENT_CONTRIBUTED')) AS shares,
                       count(DISTINCT user_id) FILTER (WHERE action = 'DOCUMENT_VIEWED') AS viewers,
                       max(created_at) AS last_at
                FROM download_logs l JOIN active a ON a.document_id = l.document_id
                GROUP BY l.document_id
            )
            INSERT INTO document_stats AS ds
                (document_id, view_count, download_count, save_count, share_count,
                 unique_viewers, trending_score, last_activity_at, updated_at)
            SELECT t.document_id, views, downloads, saves, shares, viewers,
                   (views + 2*downloads + 3*saves + 2*shares)::float8
                   / power(greatest(extract(epoch FROM (%(at)s - d.created_at))::float8 / 3600, 0.001) + 2, 1.5::float8)
                   * CASE WHEN last_at > %(at)s - interval '24 hours' THEN 1.5 ELSE 1 END,
                   last_at, %(at)s
            FROM totals t JOIN documents d ON d.id = t.document_id
            ORDER BY t.document_id
            ON CONFLICT (document_id) DO UPDATE SET
                view_count = excluded.view_count,
                download_count = excluded.download_count,
                save_count = excluded.save_count,
                share_count = excluded.share_count,
                unique_viewers = excluded.unique_viewers,
                trending_score = excluded.trending_score,
                last_activity_at = excluded.last_activity_at,
                updated_at = excluded.updated_at
            -- A concurrent trigger may have incremented the row since our snapshot.
            WHERE ds.xmin = (SELECT old.xmin FROM document_stats old
                             WHERE old.document_id = excluded.document_id);