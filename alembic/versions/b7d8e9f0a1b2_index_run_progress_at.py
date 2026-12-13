"""Track the last durable index progress timestamp.

``heartbeat_at`` proves the worker still holds a lease; it does not prove any
content moved. ``progress_at`` is written in the same transaction as committed
chunks or vectors, so the UI can separate "alive" from "made progress".

Revision ID: b7d8e9f0a1b2
Revises: b2c3d4e5a6b8
"""

from alembic import op

revision = "b7d8e9f0a1b2"
down_revision = "b2c3d4e5a6b8"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("ALTER TABLE document_index_runs ADD COLUMN progress_at timestamptz")


def downgrade():
    op.execute("ALTER TABLE document_index_runs DROP COLUMN IF EXISTS progress_at")
