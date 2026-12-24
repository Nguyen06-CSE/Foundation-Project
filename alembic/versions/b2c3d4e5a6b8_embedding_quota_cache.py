"""Add shared embedding quota windows and query embedding cache.

Revision ID: b2c3d4e5a6b8
Revises: a1b2c3d4e5a7
"""

from alembic import op

revision = "b2c3d4e5a6b8"
down_revision = "a1b2c3d4e5a7"
branch_labels = None
depends_on = None


def upgrade():
    op.execute(
        """
        CREATE TABLE embedding_quota_windows (
          scope text PRIMARY KEY,
          request_tokens double precision NOT NULL DEFAULT 0,
          request_refilled_at timestamptz NOT NULL DEFAULT now(),
          token_tokens double precision NOT NULL DEFAULT 0,
          token_refilled_at timestamptz NOT NULL DEFAULT now(),
          day date NOT NULL DEFAULT CURRENT_DATE,
          day_requests integer NOT NULL DEFAULT 0,
          blocked_until timestamptz,
          updated_at timestamptz NOT NULL DEFAULT now()
        )
        """
    )
    op.execute(
        """
        CREATE TABLE embedding_query_cache (
          query_hash text NOT NULL,
          model_key text NOT NULL,
          embedding vector NOT NULL,
          created_at timestamptz NOT NULL DEFAULT now(),
          PRIMARY KEY (query_hash, model_key)
        )
        """
    )
    op.execute(
        """
        CREATE INDEX ix_embedding_query_cache_created
          ON embedding_query_cache(created_at)
        """
    )


def downgrade():
    op.execute("DROP TABLE IF EXISTS embedding_query_cache")
    op.execute("DROP TABLE IF EXISTS embedding_quota_windows")
