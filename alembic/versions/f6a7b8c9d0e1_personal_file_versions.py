"""Keep the five latest file versions and retain detached activity records."""
from alembic import op

revision = "f6a7b8c9d0e1"
down_revision = "e5f6a7b8c9d0"


def upgrade():
    op.execute("""
        ALTER TABLE document_versions
            ADD COLUMN file_size bigint,
            ADD COLUMN file_type varchar(255),
            ALTER COLUMN checksum TYPE varchar(255),
            ADD CONSTRAINT uq_document_versions_number UNIQUE (document_id, version_no),
            ADD CONSTRAINT ck_document_versions_positive CHECK (version_no > 0)
    """)
    op.execute("""
        ALTER TABLE download_logs
            DROP CONSTRAINT download_logs_document_id_fkey,
            ALTER COLUMN document_id DROP NOT NULL,
            ADD CONSTRAINT download_logs_document_id_fkey
                FOREIGN KEY (document_id) REFERENCES documents(id) ON DELETE SET NULL
    """)
    op.execute("""
        CREATE FUNCTION trim_document_versions() RETURNS trigger
        LANGUAGE plpgsql SET search_path = pg_catalog, public, pg_temp AS $$
        BEGIN
            PERFORM 1 FROM public.documents WHERE id = NEW.document_id FOR NO KEY UPDATE;
            DELETE FROM public.document_versions WHERE id IN (
                SELECT id FROM public.document_versions
                WHERE document_id = NEW.document_id
                ORDER BY version_no DESC OFFSET 5
            );
            RETURN NULL;
        END
        $$
    """)
    op.execute("""
        CREATE TRIGGER trg_trim_document_versions
        AFTER INSERT ON document_versions
        FOR EACH ROW EXECUTE FUNCTION trim_document_versions()
    """)
    op.execute("""
        INSERT INTO document_versions
            (document_id, version_no, file_path, checksum, file_size, file_type, uploaded_by, created_at)
        SELECT id, 1, file_path, checksum, file_size, file_type, owner_id, created_at
        FROM documents d
        WHERE workspace_id IS NULL AND NOT is_public AND NOT is_deleted
            AND NOT is_orphaned AND NOT is_bundle AND bundle_parent_id IS NULL
            AND file_path NOT IN ('', '__bundle__')
            AND NOT EXISTS (SELECT FROM document_versions WHERE document_id = d.id)
    """)


def downgrade():
    # SET NOT NULL intentionally refuses to discard detached audit records.
    op.execute("""
        ALTER TABLE download_logs
            DROP CONSTRAINT download_logs_document_id_fkey,
            ALTER COLUMN document_id SET NOT NULL,
            ADD CONSTRAINT download_logs_document_id_fkey
                FOREIGN KEY (document_id) REFERENCES documents(id)
    """)
    op.execute("DROP TRIGGER trg_trim_document_versions ON document_versions")
    op.execute("DROP FUNCTION trim_document_versions()")
    op.execute("""
        ALTER TABLE document_versions
            DROP CONSTRAINT ck_document_versions_positive,
            DROP CONSTRAINT uq_document_versions_number,
            ALTER COLUMN checksum TYPE varchar(64),
            DROP COLUMN file_type,
            DROP COLUMN file_size
    """)
