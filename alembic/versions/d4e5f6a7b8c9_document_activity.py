"""Move document activity aggregation and shared visibility into PostgreSQL."""

from alembic import op

revision = "d4e5f6a7b8c9"
down_revision = "b7d8e9f0a1b2"
branch_labels = None
depends_on = None


def _community_stats(*, original: bool):
    # The API weights every vote equally. Aggregate ratings and downloads separately
    # to avoid multiplying the counts when a document has several of each.
    rating = "avg(r.avg_stars)" if original else "sum(r.stars_sum) / nullif(sum(r.votes), 0)"
    op.execute("DROP MATERIALIZED VIEW community_subject_stats")
    op.execute(f"""
        CREATE MATERIALIZED VIEW community_subject_stats AS
        SELECT s.id AS subject_id, s.faculty_id, count(d.id) AS document_count,
               coalesce(sum(l.downloads), 0) AS total_downloads,
               coalesce({rating}, 0) AS avg_rating
        FROM subjects s
        LEFT JOIN documents d ON d.subject_id = s.id AND d.is_public AND NOT d.is_deleted
        LEFT JOIN (
            SELECT document_id, count(*) AS downloads FROM download_logs
            WHERE action = 'DOCUMENT_DOWNLOADED' GROUP BY document_id
        ) l ON l.document_id = d.id
        LEFT JOIN (
            SELECT document_id, avg(stars) AS avg_stars, sum(stars) AS stars_sum, count(*) AS votes
            FROM document_ratings GROUP BY document_id
        ) r ON r.document_id = d.id
        GROUP BY s.id, s.faculty_id
    """)
    op.execute("""
        CREATE UNIQUE INDEX uq_community_subject_stats_subject_id
        ON community_subject_stats (subject_id)
    """)


def upgrade():
    op.execute("CREATE EXTENSION IF NOT EXISTS btree_gist")
    op.execute("ALTER TABLE download_logs ADD COLUMN dedup_window tstzrange")
    op.execute("""
        ALTER TABLE download_logs ADD CONSTRAINT excl_activity_window
        EXCLUDE USING gist (document_id WITH =, user_id WITH =, action WITH =, dedup_window WITH &&)
        WHERE (dedup_window IS NOT NULL)
    """)
    op.execute("""
        CREATE FUNCTION apply_document_activity() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            INSERT INTO document_stats AS ds
                (document_id, view_count, download_count, save_count, share_count,
                 unique_viewers, trending_score, last_activity_at, updated_at)
            SELECT document_id,
                   count(*) FILTER (WHERE action = 'DOCUMENT_VIEWED'),
                   count(*) FILTER (WHERE action = 'DOCUMENT_DOWNLOADED'),
                   count(*) FILTER (WHERE action = 'DOCUMENT_SAVED'),
                   count(*) FILTER (WHERE action IN ('DOCUMENT_SHARED', 'DOCUMENT_CONTRIBUTED')),
                   count(DISTINCT user_id) FILTER (WHERE action = 'DOCUMENT_VIEWED'),
                   sum(CASE WHEN action = 'DOCUMENT_VIEWED' THEN 1
                            WHEN action = 'DOCUMENT_DOWNLOADED' THEN 3
                            WHEN action = 'DOCUMENT_SAVED' THEN 5 ELSE 2 END),
                   max(created_at), now()
            FROM new_activity GROUP BY document_id ORDER BY document_id
            ON CONFLICT (document_id) DO UPDATE SET
                view_count = ds.view_count + excluded.view_count,
                download_count = ds.download_count + excluded.download_count,
                save_count = ds.save_count + excluded.save_count,
                share_count = ds.share_count + excluded.share_count,
                trending_score = ds.trending_score + excluded.trending_score,
                last_activity_at = greatest(ds.last_activity_at, excluded.last_activity_at),
                updated_at = now();
            RETURN NULL;
        END $$
    """)
    op.execute("""
        CREATE TRIGGER trg_document_activity AFTER INSERT ON download_logs
        REFERENCING NEW TABLE AS new_activity
        FOR EACH STATEMENT EXECUTE FUNCTION apply_document_activity()
    """)
    op.execute("""
        CREATE FUNCTION refresh_document_stats(p_at timestamptz DEFAULT now())
        RETURNS bigint LANGUAGE plpgsql AS $$
        DECLARE affected bigint;
        BEGIN
            IF NOT pg_try_advisory_xact_lock(748291038593) THEN
                RETURN NULL;
            END IF;
            WITH active AS (
                SELECT DISTINCT document_id FROM download_logs
                WHERE created_at > p_at - interval '48 hours'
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
                   / power(greatest(extract(epoch FROM (p_at - d.created_at))::float8 / 3600, 0.001) + 2, 1.5::float8)
                   * CASE WHEN last_at > p_at - interval '24 hours' THEN 1.5 ELSE 1 END,
                   last_at, p_at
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
            GET DIAGNOSTICS affected = ROW_COUNT;
            RETURN affected;
        END $$
    """)
    op.execute("""
        CREATE FUNCTION owned_or_group_documents(p_user_id integer)
        RETURNS SETOF documents LANGUAGE sql STABLE SECURITY INVOKER AS $$
            SELECT d.* FROM documents d WHERE NOT d.is_deleted AND (
                (d.workspace_id IS NULL AND d.owner_id = p_user_id)
                OR EXISTS (
                    SELECT 1 FROM workspaces w WHERE w.id = d.workspace_id
                    AND w.type = 'group' AND NOT w.is_deleted AND (
                        w.owner_id = p_user_id OR EXISTS (
                            SELECT 1 FROM workspace_members m
                            WHERE m.workspace_id = w.id AND m.user_id = p_user_id
                        )
                    )
                )
            )
        $$
    """)
    _community_stats(original=False)


def downgrade():
    _community_stats(original=True)
    op.execute("DROP FUNCTION owned_or_group_documents(integer)")
    op.execute("DROP FUNCTION refresh_document_stats(timestamptz)")
    op.execute("DROP TRIGGER trg_document_activity ON download_logs")
    op.execute("DROP FUNCTION apply_document_activity()")
    op.execute("ALTER TABLE download_logs DROP CONSTRAINT excl_activity_window")
    op.execute("ALTER TABLE download_logs DROP COLUMN dedup_window")
    # btree_gist may already be shared by other constraints.
