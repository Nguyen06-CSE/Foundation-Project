"""Transactional trash, dissolution and reference protection, without new relations."""
from alembic import op

revision = "e5f6a7b8c9d0"
down_revision = "d4e5f6a7b8c9"
branch_labels = depends_on = None

GROUP_TABLES = (
    "documents", "workspace_members", "workspace_invitations", "workspace_tags",
    "tags", "folders", "document_tags", "folder_tags", "document_versions", "notes", "favorites",
)


def _source_rule(table, action):
    # Preserve the existing endpoints and the installation's constraint name.
    rule = f"ON DELETE {action}" if action else ""
    op.execute(f"""
        DO $migration$
        DECLARE fk_name name;
        BEGIN
            SELECT c.conname INTO STRICT fk_name
            FROM pg_constraint c JOIN pg_attribute a ON a.attrelid=c.conrelid
              AND c.conkey=ARRAY[a.attnum]
            WHERE c.conrelid='{table}'::regclass AND c.confrelid='documents'::regclass
              AND a.attname='source_document_id' AND c.contype='f'
              AND c.confkey=ARRAY[(SELECT attnum FROM pg_attribute
                                   WHERE attrelid='documents'::regclass AND attname='id')];
            EXECUTE format('ALTER TABLE {table} DROP CONSTRAINT %I',fk_name);
            EXECUTE format('ALTER TABLE {table} ADD CONSTRAINT %I FOREIGN KEY (source_document_id)
                            REFERENCES documents(id) {rule}',fk_name);
        END $migration$
    """)


def upgrade():
    op.alter_column("community_submissions", "source_document_id", nullable=True)
    for table in ("community_submissions", "documents"):
        _source_rule(table, "SET NULL")
    for definition in FUNCTIONS.values():
        op.execute(definition)
    op.execute("REVOKE EXECUTE ON FUNCTION purge_document_rows(int[]) FROM PUBLIC")
    op.execute("REVOKE EXECUTE ON FUNCTION apply_trash(int,int,int[],text) FROM PUBLIC")
    op.execute("REVOKE EXECUTE ON FUNCTION finish_dissolution(int,timestamptz) FROM PUBLIC")
    # Only the trusted API passes an actor ID. No end-user login gets this capability.
    for sql in (
        "CREATE ROLE foundation_purge_owner NOLOGIN",
        "CREATE ROLE foundation_purge_api NOLOGIN",
        "GRANT foundation_purge_api TO CURRENT_USER",
        "GRANT USAGE ON SCHEMA public TO foundation_purge_owner, foundation_purge_api",
        "GRANT SELECT (id, type, is_deleted) ON workspaces TO foundation_purge_owner",
        "GRANT SELECT ON documents, document_versions, community_submissions, document_shares, notifications, favorites, notes, download_logs TO foundation_purge_owner",
        "GRANT UPDATE (bundle_parent_id, file_size) ON documents TO foundation_purge_owner",
        "GRANT UPDATE (status, responded_at) ON document_shares TO foundation_purge_owner",
        "GRANT UPDATE (document_id, link) ON notifications TO foundation_purge_owner",
        "GRANT DELETE ON documents, document_versions, favorites, notes, download_logs TO foundation_purge_owner",
        "GRANT EXECUTE ON FUNCTION apply_trash(int,int,int[],text), purge_document_rows(int[]) TO foundation_purge_owner",
        """CREATE FUNCTION personal_apply_trash(actor int, requested int[]) RETURNS jsonb
           LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, public, pg_temp
           AS $$ SELECT public.apply_trash($1, NULL, $2, 'purge') $$""",
        "ALTER FUNCTION personal_apply_trash(int,int[]) OWNER TO foundation_purge_owner",
        "REVOKE EXECUTE ON FUNCTION personal_apply_trash(int,int[]) FROM PUBLIC",
        "GRANT EXECUTE ON FUNCTION personal_apply_trash(int,int[]) TO foundation_purge_api",
    ):
        op.execute(sql)
    for table in GROUP_TABLES:
        op.execute(f"""CREATE TRIGGER protect_pending_group BEFORE INSERT OR UPDATE OR DELETE
                       ON {table} FOR EACH ROW EXECUTE FUNCTION guard_group_write()""")
    op.execute("""CREATE TRIGGER protect_restore BEFORE UPDATE OF is_deleted,deleted_at
                  ON documents FOR EACH ROW EXECUTE FUNCTION guard_restore()""")
    op.execute("""CREATE TRIGGER protect_workspace BEFORE UPDATE OR DELETE
                  ON workspaces FOR EACH ROW EXECUTE FUNCTION guard_workspace()""")
    for table, keys in (("documents", "file_path,thumbnail_path,markdown_path"),
                        ("document_versions", "file_path")):
        op.execute(f"""CREATE TRIGGER protect_storage BEFORE INSERT OR UPDATE OF {keys}
                       ON {table} FOR EACH ROW EXECUTE FUNCTION lock_document_files()""")


def downgrade():
    # Fail transactionally instead of inventing IDs for previously deleted sources.
    op.alter_column("community_submissions", "source_document_id", nullable=False)
    op.execute("DROP FUNCTION personal_apply_trash(int,int[])")
    op.execute("REVOKE ALL ON SCHEMA public FROM foundation_purge_owner, foundation_purge_api")
    op.execute("REVOKE SELECT (id, type, is_deleted) ON workspaces FROM foundation_purge_owner")
    op.execute("REVOKE ALL ON documents, document_versions, community_submissions, document_shares, notifications, favorites, notes, download_logs FROM foundation_purge_owner")
    _source_rule("community_submissions", "CASCADE")
    _source_rule("documents", None)
    for table in GROUP_TABLES:
        op.execute(f"DROP TRIGGER IF EXISTS protect_pending_group ON {table}")
    op.execute("DROP TRIGGER protect_workspace ON workspaces")
    op.execute("DROP TRIGGER protect_restore ON documents")
    for table in ("documents", "document_versions"):
        op.execute(f"DROP TRIGGER protect_storage ON {table}")
    for signature in reversed(FUNCTIONS):
        op.execute(f"DROP FUNCTION {signature}")
    op.execute("DROP ROLE foundation_purge_owner, foundation_purge_api")


FUNCTIONS = {
    "trash_deadline(timestamptz)": """
CREATE FUNCTION trash_deadline(timestamptz) RETURNS timestamptz
LANGUAGE sql STABLE STRICT AS $$ SELECT $1 + interval '720 hours' $$""",

    "guard_restore()": """
CREATE FUNCTION guard_restore() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF OLD.is_deleted AND NOT NEW.is_deleted AND
       (OLD.deleted_at IS NULL OR clock_timestamp() >= trash_deadline(OLD.deleted_at)) THEN
        RAISE EXCEPTION 'Hết hạn khôi phục' USING ERRCODE='P4030';
    END IF;
    IF NOT OLD.is_deleted AND NEW.is_deleted AND NEW.deleted_at IS NULL THEN
        NEW.deleted_at := clock_timestamp();
    ELSIF OLD.is_deleted AND NOT NEW.is_deleted THEN
        NEW.deleted_at := NULL;
    END IF;
    IF OLD.is_deleted AND NEW.is_deleted AND OLD.deleted_at IS NOT NULL
       AND NEW.deleted_at IS DISTINCT FROM OLD.deleted_at THEN
        RAISE EXCEPTION 'Không thể thay đổi ngày xóa' USING ERRCODE='P4030';
    END IF;
    RETURN NEW;
END $$""",

    "guard_workspace()": """
CREATE FUNCTION guard_workspace() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF OLD.type='group' AND OLD.is_dissolving AND NOT OLD.is_deleted THEN
        IF TG_OP='DELETE' OR NEW.is_dissolving OR NEW.dissolve_at IS NOT NULL
           OR (NEW.owner_id,NEW.name,NEW.description,NEW.type,NEW.default_member_permission)
               IS DISTINCT FROM
              (OLD.owner_id,OLD.name,OLD.description,OLD.type,OLD.default_member_permission)
           OR NEW.is_deleted IS DISTINCT FROM (clock_timestamp() >= OLD.dissolve_at) THEN
            RAISE EXCEPTION 'Nhóm đang chờ giải tán' USING ERRCODE='P4024';
        END IF;
    END IF;
    RETURN COALESCE(NEW, OLD);
END $$""",

    "guard_group_write()": """
CREATE FUNCTION guard_group_write() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    before_group int;
    after_group int;
    w record;
BEGIN
    IF TG_TABLE_NAME IN ('document_tags','document_versions','notes','favorites') THEN
        SELECT workspace_id INTO before_group FROM public.documents WHERE id=OLD.document_id;
        SELECT workspace_id INTO after_group FROM public.documents WHERE id=NEW.document_id;
    ELSIF TG_TABLE_NAME='folder_tags' THEN
        SELECT workspace_id INTO before_group FROM folders WHERE id=OLD.folder_id;
        SELECT workspace_id INTO after_group FROM folders WHERE id=NEW.folder_id;
    ELSE
        before_group := OLD.workspace_id;
        after_group := NEW.workspace_id;
    END IF;
    IF before_group IS NULL AND after_group IS NULL THEN RETURN COALESCE(NEW,OLD); END IF;
    -- A retained group copy may lose its private source via ON DELETE SET NULL.
    IF TG_TABLE_NAME='documents' AND TG_OP='UPDATE' AND pg_trigger_depth()>1 THEN
        IF NEW.source_document_id IS NULL AND OLD.source_document_id IS NOT NULL
           AND before_group=after_group THEN RETURN NEW; END IF;
    END IF;
    FOR w IN SELECT * FROM workspaces WHERE id IN (before_group,after_group)
             AND type='group' ORDER BY id FOR UPDATE LOOP
        IF w.is_dissolving OR (w.is_deleted AND after_group=w.id AND before_group IS NULL) THEN
            RAISE EXCEPTION 'Nhóm đang chờ giải tán' USING ERRCODE='P4024';
        END IF;
    END LOOP;
    RETURN COALESCE(NEW,OLD);
END $$""",

    "document_file_key(text)": r"""
CREATE FUNCTION document_file_key(text) RETURNS text LANGUAGE sql IMMUTABLE STRICT AS $$
    SELECT regexp_replace(split_part(split_part($1,'?',1),'#',1),'^.*/storage/', 'storage/')
$$""",

    "document_file_used(text)": """
CREATE FUNCTION document_file_used(k text) RETURNS boolean LANGUAGE sql STABLE AS $$
    SELECT EXISTS(SELECT 1 FROM documents
                  WHERE k IN (document_file_key(file_path),document_file_key(thumbnail_path),
                              document_file_key(markdown_path)))
        OR EXISTS(SELECT 1 FROM document_versions WHERE document_file_key(file_path)=k)
$$""",

    "lock_document_files()": """
CREATE FUNCTION lock_document_files() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    paths text[] := ARRAY[NEW.file_path];
    k text;
BEGIN
    IF TG_TABLE_NAME='documents' THEN
        paths := paths || ARRAY[NEW.thumbnail_path,NEW.markdown_path];
    END IF;
    FOR k IN SELECT DISTINCT document_file_key(p) FROM unnest(paths) p
             WHERE p IS NOT NULL AND p NOT IN ('','__bundle__') ORDER BY 1 LOOP
        PERFORM pg_advisory_xact_lock(hashtextextended(k, 701));
    END LOOP;
    RETURN NEW;
END $$""",

    "group_transition(int,int,text)": """
CREATE FUNCTION group_transition(g int, actor int, action text) RETURNS jsonb
LANGUAGE plpgsql AS $$
DECLARE
    w workspaces;
    moment timestamptz;
    changed boolean := false;
BEGIN
    SELECT * INTO w FROM workspaces WHERE id=g AND type='group' AND NOT is_deleted FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'Nhóm không tồn tại' USING ERRCODE='P4004'; END IF;
    moment := clock_timestamp();
    IF action='save' THEN
        IF w.owner_id IS DISTINCT FROM actor AND NOT EXISTS (
            SELECT 1 FROM workspace_members WHERE workspace_id=g AND user_id=actor
                AND permission_level='full'
        ) THEN RAISE EXCEPTION 'Không có quyền lưu' USING ERRCODE='P4003'; END IF;
        IF w.is_dissolving AND (w.dissolve_at IS NULL OR w.dissolve_at<=moment) THEN
            RAISE EXCEPTION 'Đã hết thời gian lưu' USING ERRCODE='P4024';
        END IF;
    ELSIF w.owner_id IS DISTINCT FROM actor THEN
        RAISE EXCEPTION 'Chỉ chủ nhóm được thực hiện' USING ERRCODE='P4003';
    ELSIF action='request' THEN
        IF NOT w.is_dissolving THEN
            UPDATE workspaces SET is_dissolving=true,dissolve_at=moment + interval '24 hours'
                WHERE id=g RETURNING * INTO w;
            changed := true;
        END IF;
    ELSIF action='cancel' THEN
        IF NOT w.is_dissolving OR w.dissolve_at IS NULL OR moment>=w.dissolve_at THEN
            RAISE EXCEPTION 'Không thể hủy giải tán' USING ERRCODE='P4024';
        END IF;
        UPDATE workspaces SET is_dissolving=false,dissolve_at=NULL WHERE id=g RETURNING * INTO w;
        changed := true;
    ELSE
        RAISE EXCEPTION 'Invalid transition';
    END IF;
    RETURN jsonb_build_object('is_dissolving',w.is_dissolving,'dissolve_at',w.dissolve_at,
                              'changed',changed,'name',w.name);
END $$""",

    "purge_document_rows(int[])": """
CREATE FUNCTION purge_document_rows(ids int[]) RETURNS jsonb LANGUAGE plpgsql AS $$
DECLARE
    paths text[];
    protected int[];
    versioned int[];
BEGIN
    -- Block destructive cleanup of legacy public bundles lacking independent children.
    IF EXISTS(SELECT 1 FROM documents source
              JOIN community_submissions s ON s.source_document_id=source.id
              JOIN documents published ON published.id=s.published_document_id
              WHERE source.id=ANY(ids) AND source.is_bundle AND s.status='approved'
                AND published.file_path='__bundle__' AND NOT EXISTS (
                    SELECT 1 FROM documents c WHERE c.bundle_parent_id=published.id AND c.is_public
                )) THEN
        RAISE EXCEPTION 'Cần kiểm tra gói đã duyệt thiếu tệp' USING ERRCODE='P4090';
    END IF;
    -- Never allow a cascade to erase an unclassified child.
    IF ids IS NULL OR array_position(ids,NULL) IS NOT NULL OR
       EXISTS(SELECT 1 FROM documents WHERE bundle_parent_id=ANY(ids) AND NOT id=ANY(ids))
       OR EXISTS(SELECT 1 FROM documents d WHERE d.id=ANY(ids) AND NOT d.is_deleted
                 AND NOT EXISTS(SELECT 1 FROM workspaces w WHERE w.id=d.workspace_id
                                AND w.type='group' AND w.is_deleted)) THEN
        RAISE EXCEPTION 'Phạm vi xóa không hợp lệ' USING ERRCODE='P4003';
    END IF;
    SELECT ARRAY(SELECT DISTINCT path FROM (
        SELECT unnest(ARRAY[file_path,thumbnail_path,markdown_path]) AS path
            FROM documents WHERE id=ANY(ids)
        UNION ALL SELECT file_path FROM document_versions WHERE document_id=ANY(ids)
    ) files WHERE path IS NOT NULL AND path NOT IN ('','__bundle__')) INTO paths;
    UPDATE document_shares SET status='withdrawn', responded_at=clock_timestamp()
        WHERE status='pending' AND source_document_id=ANY(ids);
    UPDATE notifications SET document_id=NULL, link=NULL WHERE document_id=ANY(ids);
    -- Personal originals keep their FK guards. Copies and groups have separate lifecycles.
    SELECT ARRAY(SELECT id FROM documents WHERE id=ANY(ids) AND workspace_id IS NULL
        AND NOT is_public AND NOT is_bundle AND bundle_parent_id IS NULL
        AND NOT is_orphaned AND source_document_id IS NULL AND trash_source IS DISTINCT FROM 'group_dissolved'
    ) INTO protected;
    SELECT ARRAY(SELECT DISTINCT document_id FROM document_versions
                 WHERE document_id=ANY(protected)) INTO versioned;
    DELETE FROM document_versions WHERE document_id=ANY(ids);
    DELETE FROM favorites WHERE document_id=ANY(ids) AND NOT document_id=ANY(protected);
    DELETE FROM notes WHERE document_id=ANY(ids) AND NOT document_id=ANY(protected);
    DELETE FROM download_logs WHERE document_id=ANY(ids) AND NOT document_id=ANY(versioned);
    DELETE FROM documents WHERE id=ANY(ids);
    RETURN jsonb_build_object('ids',ids,'paths',paths);
END $$""",

    "apply_trash(int,int,int[],text)": """
CREATE FUNCTION apply_trash(actor int, g int, requested int[], action text)
RETURNS jsonb LANGUAGE plpgsql AS $$
DECLARE
    ids int[];
    roots int[];
    parents int[];
    stamp timestamptz;
    result jsonb;
    w workspaces;
BEGIN
    IF action IS NULL OR action NOT IN ('trash','restore','purge','expire') OR
       (requested IS NULL AND action<>'purge') OR
       (actor IS NULL AND action<>'expire') OR cardinality(requested)=0 THEN
        RAISE EXCEPTION 'Yêu cầu không hợp lệ' USING ERRCODE='P4003';
    END IF;
    IF g IS NOT NULL THEN
        SELECT * INTO w FROM workspaces WHERE id=g AND type='group' AND NOT is_deleted FOR UPDATE;
        IF NOT FOUND THEN RAISE EXCEPTION 'Không tìm thấy nhóm' USING ERRCODE='P4004'; END IF;
        IF w.is_dissolving THEN
            RAISE EXCEPTION 'Nhóm đang chờ giải tán' USING ERRCODE='P4024';
        END IF;
        IF action<>'expire' AND w.owner_id<>actor AND NOT (action='trash' AND EXISTS(
            SELECT 1 FROM workspace_members WHERE workspace_id=g AND user_id=actor AND permission_level='full'
        )) THEN RAISE EXCEPTION 'Không có quyền' USING ERRCODE='P4003'; END IF;
    END IF;

    SELECT ARRAY(SELECT id FROM documents WHERE workspace_id IS NOT DISTINCT FROM g
        AND (g IS NOT NULL OR owner_id=actor OR action='expire') AND NOT is_public
        AND is_deleted=(action<>'trash') AND (requested IS NULL OR id=ANY(requested))
        AND (action<>'expire' OR trash_deadline(deleted_at)<=clock_timestamp())
        ORDER BY id FOR UPDATE) INTO roots;
    IF requested IS NOT NULL AND action<>'expire' AND
       cardinality(roots)<>(SELECT count(DISTINCT i) FROM unnest(requested) i) THEN
        RAISE EXCEPTION 'Không tìm thấy tài liệu' USING ERRCODE='P4004';
    END IF;
    IF cardinality(roots)=0 THEN
        RETURN jsonb_build_object('ids',roots,'paths',ARRAY[]::text[]);
    END IF;
    PERFORM 1 FROM documents WHERE bundle_parent_id=ANY(roots) ORDER BY id FOR UPDATE;
    -- Older independent removals must not be restored/purged with a bundle.
    UPDATE documents c SET bundle_parent_id=NULL FROM documents p
        WHERE c.bundle_parent_id=p.id AND p.id=ANY(roots) AND c.is_deleted
          AND (NOT p.is_deleted OR c.deleted_at<p.deleted_at);
    SELECT ARRAY(SELECT id FROM documents WHERE id=ANY(roots) OR bundle_parent_id=ANY(roots)
                 ORDER BY id) INTO ids;
    stamp := clock_timestamp();
    IF EXISTS (SELECT 1 FROM documents WHERE id=ANY(ids) AND (
        workspace_id IS DISTINCT FROM g OR is_public OR
        (g IS NULL AND action<>'expire' AND owner_id<>actor) OR
        is_deleted<>(action<>'trash') OR
        (action='expire' AND (deleted_at IS NULL OR trash_deadline(deleted_at)>stamp))
    )) THEN RAISE EXCEPTION 'Gói tài liệu không hợp lệ' USING ERRCODE='P4003'; END IF;
    SELECT ARRAY(SELECT DISTINCT bundle_parent_id FROM documents WHERE id=ANY(ids)
                AND bundle_parent_id IS NOT NULL AND NOT bundle_parent_id=ANY(ids)) INTO parents;
    UPDATE documents SET bundle_parent_id=NULL WHERE id=ANY(ids) AND bundle_parent_id=ANY(parents);

    IF action='trash' THEN
        UPDATE documents SET is_deleted=true,deleted_at=stamp WHERE id=ANY(ids);
    ELSIF action='restore' THEN
        UPDATE documents SET is_deleted=false,deleted_at=NULL,trash_group_name=NULL,trash_source=NULL
            WHERE id=ANY(ids);
    ELSE
        result := purge_document_rows(ids);
    END IF;
    UPDATE documents p SET file_size=coalesce((SELECT sum(c.file_size) FROM documents c
        WHERE c.bundle_parent_id=p.id),0) WHERE p.id=ANY(parents);
    RETURN coalesce(result,jsonb_build_object('ids',ids,'paths',ARRAY[]::text[]));
END $$""",

    "finish_dissolution(int,timestamptz)": """
CREATE FUNCTION finish_dissolution(g int, expected timestamptz) RETURNS jsonb LANGUAGE plpgsql AS $$
DECLARE
    w workspaces;
    stamp timestamptz;
    keep int[];
    discard int[];
    result jsonb;
BEGIN
    SELECT * INTO w FROM workspaces WHERE id=g AND type='group' AND NOT is_deleted
        AND is_dissolving AND dissolve_at=expected FOR UPDATE SKIP LOCKED;
    IF NOT FOUND OR w.dissolve_at>clock_timestamp() THEN RETURN NULL; END IF;

    -- Lock sources and all surviving direct personal copies before the first change.
    PERFORM d.id FROM documents d WHERE d.workspace_id=g OR d.id IN (
        SELECT source_document_id FROM documents WHERE workspace_id=g
    ) OR d.source_document_id IN (SELECT id FROM documents WHERE workspace_id=g)
    ORDER BY d.id FOR UPDATE;
    stamp := clock_timestamp();
    IF EXISTS (SELECT 1 FROM documents WHERE workspace_id=g AND is_deleted AND deleted_at IS NULL)
    THEN RAISE EXCEPTION 'Thiếu ngày xóa, cần kiểm tra dữ liệu' USING ERRCODE='P4030'; END IF;

    -- Classify files individually, including children. Public copies never count as personal.
    SELECT ARRAY(
        SELECT d.id FROM documents d WHERE d.workspace_id=g AND NOT d.is_bundle
          AND (d.owner_id=w.owner_id OR EXISTS (
            SELECT 1 FROM workspace_members m WHERE m.workspace_id=g AND m.user_id=d.owner_id))
          AND CASE WHEN d.is_deleted THEN trash_deadline(d.deleted_at)>stamp
                   ELSE trash_deadline(w.dissolve_at)>stamp AND NOT EXISTS (
                       SELECT 1 FROM documents p WHERE p.workspace_id IS NULL AND NOT p.is_public
                        AND (p.source_document_id=d.id OR
                             (d.source_document_id=p.id AND p.owner_id=d.owner_id))
                   ) END
    ) INTO keep;

    -- No other transaction can observe or modify this workspace until commit.
    UPDATE workspaces SET is_deleted=true,deleted_at=w.dissolve_at,is_dissolving=false,dissolve_at=NULL
        WHERE id=g;
    UPDATE documents c SET bundle_parent_id=NULL FROM documents p
        WHERE c.workspace_id=g AND c.bundle_parent_id=p.id AND (
          c.owner_id<>p.owner_id OR p.workspace_id IS DISTINCT FROM g OR
          c.is_deleted<>p.is_deleted OR c.deleted_at IS DISTINCT FROM p.deleted_at
        );
    keep := keep || ARRAY(
        SELECT p.id FROM documents p WHERE p.workspace_id=g AND p.is_bundle
          AND EXISTS(SELECT 1 FROM documents c WHERE c.bundle_parent_id=p.id AND c.id=ANY(keep))
    );
    SELECT ARRAY(SELECT id FROM documents WHERE workspace_id=g AND NOT id=ANY(keep)) INTO discard;

    UPDATE document_shares SET status='withdrawn',responded_at=stamp WHERE status='pending'
        AND (source_workspace_id=g OR source_document_id=ANY(keep));
    UPDATE notifications SET document_id=NULL,link=NULL WHERE document_id=ANY(keep);
    UPDATE notifications SET link=NULL WHERE workspace_id=g;
    UPDATE user_todos SET document_id=NULL WHERE document_id=ANY(keep);
    DELETE FROM notes WHERE document_id=ANY(keep);
    DELETE FROM favorites WHERE document_id=ANY(keep);
    DELETE FROM document_tags WHERE document_id=ANY(keep);
    UPDATE documents SET workspace_id=NULL,is_deleted=true,
        deleted_at=CASE WHEN is_deleted THEN deleted_at ELSE w.dissolve_at END,
        trash_source='group_dissolved',trash_group_name=w.name,is_orphaned=false,orphaned_at=NULL
        WHERE id=ANY(keep);
    result := purge_document_rows(discard);
    UPDATE documents p SET file_size=(SELECT coalesce(sum(c.file_size),0) FROM documents c
        WHERE c.bundle_parent_id=p.id) WHERE p.id=ANY(keep) AND p.is_bundle;

    DELETE FROM folders WHERE workspace_id=g;
    DELETE FROM workspace_tags WHERE workspace_id=g;
    DELETE FROM tags t WHERE t.workspace_id=g
        AND NOT EXISTS (SELECT 1 FROM document_tags WHERE tag_id=t.id)
        AND NOT EXISTS (SELECT 1 FROM workspace_tags WHERE tag_id=t.id)
        AND NOT EXISTS (SELECT 1 FROM folder_tags WHERE tag_id=t.id)
        AND NOT EXISTS (SELECT 1 FROM tags child WHERE child.parent_id=t.id);
    DELETE FROM workspace_invitations WHERE workspace_id=g;
    DELETE FROM workspace_members WHERE workspace_id=g;
    RETURN result || jsonb_build_object('moved',keep);
END $$""",
}
