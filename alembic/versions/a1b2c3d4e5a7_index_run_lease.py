"""Add lease, counters and the open-run unique index.

Revision ID: a1b2c3d4e5a7
Revises: f2c3d4e5a6b7
"""

from alembic import op

revision = "a1b2c3d4e5a7"
down_revision = "f2c3d4e5a6b7"
branch_labels = None
depends_on = None


def upgrade():
    op.execute(
        """
        ALTER TABLE document_index_runs
          ADD COLUMN lease_owner uuid,
          ADD COLUMN lease_expires_at timestamptz,
          ADD COLUMN heartbeat_at timestamptz,
          ADD COLUMN rate_limit_count integer NOT NULL DEFAULT 0,
          ADD COLUMN last_rate_limited_at timestamptz,
          ADD COLUMN publish_attempts integer NOT NULL DEFAULT 0,
          ADD COLUMN recovery_count integer NOT NULL DEFAULT 0
        """
    )
    # Defensive dedupe: the old index allowed at most one pending/retry run,
    # but a processing run could coexist with a newly queued one. Keep the
    # newest open run and retire the rest before creating the stricter index.
    op.execute(
        """
        UPDATE document_index_runs r
        SET status = 'obsolete', is_active = false,
            lease_owner = NULL, lease_expires_at = NULL, heartbeat_at = NULL
        FROM (
          SELECT id, row_number() OVER (
                   PARTITION BY document_id ORDER BY id DESC
                 ) AS rn
          FROM document_index_runs
          WHERE status IN ('pending','retry','processing')
        ) dup
        WHERE r.id = dup.id AND dup.rn > 1
        """
    )
    op.execute("DROP INDEX IF EXISTS uq_document_pending_run")
    op.execute(
        """
        CREATE UNIQUE INDEX uq_document_open_run
          ON document_index_runs(document_id)
          WHERE status IN ('pending','retry','processing')
        """
    )
    op.execute(
        """
        CREATE INDEX ix_document_run_lease
          ON document_index_runs(lease_expires_at)
          WHERE status = 'processing'
        """
    )


def downgrade():
    op.execute("DROP INDEX IF EXISTS ix_document_run_lease")
    op.execute("DROP INDEX IF EXISTS uq_document_open_run")
    op.execute(
        """
        CREATE UNIQUE INDEX uq_document_pending_run
          ON document_index_runs(document_id)
          WHERE status IN ('pending','retry')
        """
    )
    op.execute(
        """
        ALTER TABLE document_index_runs
          DROP COLUMN IF EXISTS recovery_count,
          DROP COLUMN IF EXISTS publish_attempts,
          DROP COLUMN IF EXISTS last_rate_limited_at,
          DROP COLUMN IF EXISTS rate_limit_count,
          DROP COLUMN IF EXISTS heartbeat_at,
          DROP COLUMN IF EXISTS lease_expires_at,
          DROP COLUMN IF EXISTS lease_owner
        """
    )
