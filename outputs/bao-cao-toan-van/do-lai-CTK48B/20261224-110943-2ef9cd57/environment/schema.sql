--
-- PostgreSQL database dump
--

\restrict ve7RoLGrxohbS9KuUnMLWPJUCgq8vX9Y4Tcz5uIOVUtzP2eUZcho3dOdQnGmDsg

-- Dumped from database version 18.7 (Debian 18.7-1.pgdg12+2)
-- Dumped by pg_dump version 19.0

SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET transaction_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

--
-- Name: btree_gist; Type: EXTENSION; Schema: -; Owner: -
--

CREATE EXTENSION IF NOT EXISTS btree_gist WITH SCHEMA public;


--
-- Name: EXTENSION btree_gist; Type: COMMENT; Schema: -; Owner: -
--

COMMENT ON EXTENSION btree_gist IS 'support for indexing common datatypes in GiST';


--
-- Name: pg_trgm; Type: EXTENSION; Schema: -; Owner: -
--

CREATE EXTENSION IF NOT EXISTS pg_trgm WITH SCHEMA public;


--
-- Name: EXTENSION pg_trgm; Type: COMMENT; Schema: -; Owner: -
--

COMMENT ON EXTENSION pg_trgm IS 'text similarity measurement and index searching based on trigrams';


--
-- Name: unaccent; Type: EXTENSION; Schema: -; Owner: -
--

CREATE EXTENSION IF NOT EXISTS unaccent WITH SCHEMA public;


--
-- Name: EXTENSION unaccent; Type: COMMENT; Schema: -; Owner: -
--

COMMENT ON EXTENSION unaccent IS 'text search dictionary that removes accents';


--
-- Name: vector; Type: EXTENSION; Schema: -; Owner: -
--

CREATE EXTENSION IF NOT EXISTS vector WITH SCHEMA public;


--
-- Name: EXTENSION vector; Type: COMMENT; Schema: -; Owner: -
--

COMMENT ON EXTENSION vector IS 'vector data type and ivfflat and hnsw access methods';


--
-- Name: apply_document_activity(); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.apply_document_activity() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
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
        END $$;


--
-- Name: apply_trash(integer, integer, integer[], text); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.apply_trash(actor integer, g integer, requested integer[], action text) RETURNS jsonb
    LANGUAGE plpgsql
    AS $$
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
END $$;


--
-- Name: document_file_key(text); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.document_file_key(text) RETURNS text
    LANGUAGE sql IMMUTABLE STRICT
    AS $_$
    SELECT regexp_replace(split_part(split_part($1,'?',1),'#',1),'^.*/storage/', 'storage/')
$_$;


--
-- Name: document_file_used(text); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.document_file_used(k text) RETURNS boolean
    LANGUAGE sql STABLE
    AS $$
    SELECT EXISTS(SELECT 1 FROM documents
                  WHERE k IN (document_file_key(file_path),document_file_key(thumbnail_path),
                              document_file_key(markdown_path)))
        OR EXISTS(SELECT 1 FROM document_versions WHERE document_file_key(file_path)=k)
$$;


--
-- Name: finish_dissolution(integer, timestamp with time zone); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.finish_dissolution(g integer, expected timestamp with time zone) RETURNS jsonb
    LANGUAGE plpgsql
    AS $$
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
END $$;


--
-- Name: group_transition(integer, integer, text); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.group_transition(g integer, actor integer, action text) RETURNS jsonb
    LANGUAGE plpgsql
    AS $$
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
END $$;


--
-- Name: guard_group_write(); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.guard_group_write() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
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
END $$;


--
-- Name: guard_restore(); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.guard_restore() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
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
END $$;


--
-- Name: guard_workspace(); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.guard_workspace() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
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
END $$;


--
-- Name: lock_document_files(); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.lock_document_files() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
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
END $$;


SET default_tablespace = '';

SET default_table_access_method = heap;

--
-- Name: documents; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.documents (
    id integer NOT NULL,
    owner_id integer NOT NULL,
    workspace_id integer,
    category_id integer,
    source_document_id integer,
    title character varying(255) NOT NULL,
    description text,
    file_path character varying(1024) NOT NULL,
    file_type character varying(255),
    file_size bigint,
    checksum character varying(255) NOT NULL,
    content text,
    metadata jsonb,
    search_vector tsvector,
    is_important boolean DEFAULT false NOT NULL,
    is_deleted boolean DEFAULT false NOT NULL,
    deleted_at timestamp with time zone,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    thumbnail_path text,
    markdown_path character varying(1024),
    is_orphaned boolean DEFAULT false NOT NULL,
    orphaned_at timestamp with time zone,
    trash_source character varying(30),
    trash_group_name character varying(150),
    is_public boolean DEFAULT false NOT NULL,
    subject_id integer,
    is_bundle boolean DEFAULT false NOT NULL,
    bundle_parent_id integer,
    CONSTRAINT chk_documents_scope CHECK ((NOT (is_public AND (workspace_id IS NOT NULL))))
);


--
-- Name: owned_or_group_documents(integer); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.owned_or_group_documents(p_user_id integer) RETURNS SETOF public.documents
    LANGUAGE sql STABLE
    AS $$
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
        $$;


--
-- Name: personal_apply_trash(integer, integer[]); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.personal_apply_trash(actor integer, requested integer[]) RETURNS jsonb
    LANGUAGE sql SECURITY DEFINER
    SET search_path TO 'pg_catalog', 'public', 'pg_temp'
    AS $_$ SELECT public.apply_trash($1, NULL, $2, 'purge') $_$;


--
-- Name: purge_document_rows(integer[]); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.purge_document_rows(ids integer[]) RETURNS jsonb
    LANGUAGE plpgsql
    AS $$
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
END $$;


--
-- Name: queue_document_index(); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.queue_document_index() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
        BEGIN
          IF TG_OP = 'UPDATE' THEN
            IF ROW(OLD.checksum, OLD.content, OLD.markdown_path, OLD.file_path) IS NOT DISTINCT FROM
               ROW(NEW.checksum, NEW.content, NEW.markdown_path, NEW.file_path) THEN RETURN NEW; END IF;
            UPDATE document_index_runs SET is_active=false,status='obsolete' WHERE document_id=NEW.id AND status <> 'obsolete';
          END IF;
          IF NOT coalesce(NEW.is_bundle,false) THEN
            INSERT INTO document_index_runs(document_id,checksum) VALUES(NEW.id,NEW.checksum)
            ON CONFLICT DO NOTHING;
          END IF;
          RETURN NEW;
        END $$;


--
-- Name: refresh_document_stats(timestamp with time zone); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.refresh_document_stats(p_at timestamp with time zone DEFAULT now()) RETURNS bigint
    LANGUAGE plpgsql
    AS $$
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
        END $$;


--
-- Name: trash_deadline(timestamp with time zone); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.trash_deadline(timestamp with time zone) RETURNS timestamp with time zone
    LANGUAGE sql STABLE STRICT
    AS $_$ SELECT $1 + interval '720 hours' $_$;


--
-- Name: trim_document_versions(); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.trim_document_versions() RETURNS trigger
    LANGUAGE plpgsql
    SET search_path TO 'pg_catalog', 'public', 'pg_temp'
    AS $$
        BEGIN
            PERFORM 1 FROM public.documents WHERE id = NEW.document_id FOR NO KEY UPDATE;
            DELETE FROM public.document_versions WHERE id IN (
                SELECT id FROM public.document_versions
                WHERE document_id = NEW.document_id
                ORDER BY version_no DESC OFFSET 5
            );
            RETURN NULL;
        END
        $$;


--
-- Name: update_document_search_vector(); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.update_document_search_vector() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
        BEGIN
            NEW.search_vector :=
                setweight(to_tsvector('simple', unaccent(coalesce(NEW.title, ''))), 'A') ||
                setweight(to_tsvector('simple', unaccent(coalesce(NEW.description, ''))), 'B') ||
                setweight(to_tsvector('simple', unaccent(coalesce(NEW.content, ''))), 'C');
            RETURN NEW;
        END;
        $$;


--
-- Name: alembic_version; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.alembic_version (
    version_num character varying(32) NOT NULL
);


--
-- Name: categories; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.categories (
    id integer NOT NULL,
    owner_id integer,
    name character varying(128) NOT NULL,
    parent_id integer,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: categories_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.categories_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: categories_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.categories_id_seq OWNED BY public.categories.id;


--
-- Name: classes; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.classes (
    id integer NOT NULL,
    faculty_id integer NOT NULL,
    code character varying(20) NOT NULL,
    name character varying(150) NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: classes_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.classes_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: classes_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.classes_id_seq OWNED BY public.classes.id;


--
-- Name: document_ratings; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.document_ratings (
    id integer NOT NULL,
    document_id integer NOT NULL,
    user_id integer NOT NULL,
    stars smallint NOT NULL,
    comment text,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now(),
    CONSTRAINT document_ratings_stars_check CHECK (((stars >= 1) AND (stars <= 5)))
);


--
-- Name: download_logs; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.download_logs (
    id integer NOT NULL,
    document_id integer,
    user_id integer NOT NULL,
    action character varying(30) NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    workspace_context character varying(20) DEFAULT 'personal'::character varying NOT NULL,
    workspace_id integer,
    extra_data jsonb DEFAULT '{}'::jsonb NOT NULL,
    dedup_window tstzrange,
    CONSTRAINT chk_download_logs_action CHECK (((action)::text = ANY ((ARRAY['DOCUMENT_VIEWED'::character varying, 'DOCUMENT_DOWNLOADED'::character varying, 'DOCUMENT_UPLOADED'::character varying, 'DOCUMENT_SHARED'::character varying, 'DOCUMENT_DELETED'::character varying, 'DOCUMENT_RESTORED'::character varying, 'DOCUMENT_RECEIVED'::character varying, 'DOCUMENT_CONTRIBUTED'::character varying, 'DOCUMENT_SAVED'::character varying])::text[])))
);


--
-- Name: subjects; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.subjects (
    id integer NOT NULL,
    faculty_id integer NOT NULL,
    code character varying(20) NOT NULL,
    name character varying(255) NOT NULL,
    description text,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: community_subject_stats; Type: MATERIALIZED VIEW; Schema: public; Owner: -
--

CREATE MATERIALIZED VIEW public.community_subject_stats AS
 SELECT s.id AS subject_id,
    s.faculty_id,
    count(d.id) AS document_count,
    COALESCE(sum(l.downloads), (0)::numeric) AS total_downloads,
    COALESCE((sum(r.stars_sum) / NULLIF(sum(r.votes), (0)::numeric)), (0)::numeric) AS avg_rating
   FROM (((public.subjects s
     LEFT JOIN public.documents d ON (((d.subject_id = s.id) AND d.is_public AND (NOT d.is_deleted))))
     LEFT JOIN ( SELECT download_logs.document_id,
            count(*) AS downloads
           FROM public.download_logs
          WHERE ((download_logs.action)::text = 'DOCUMENT_DOWNLOADED'::text)
          GROUP BY download_logs.document_id) l ON ((l.document_id = d.id)))
     LEFT JOIN ( SELECT document_ratings.document_id,
            avg(document_ratings.stars) AS avg_stars,
            sum(document_ratings.stars) AS stars_sum,
            count(*) AS votes
           FROM public.document_ratings
          GROUP BY document_ratings.document_id) r ON ((r.document_id = d.id)))
  GROUP BY s.id, s.faculty_id
  WITH NO DATA;


--
-- Name: community_submissions; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.community_submissions (
    id integer NOT NULL,
    source_document_id integer,
    published_document_id integer,
    submitter_id integer NOT NULL,
    subject_id integer NOT NULL,
    academic_year character varying(50),
    doc_type character varying(50),
    note text,
    status character varying(20) DEFAULT 'pending'::character varying NOT NULL,
    reviewed_by integer,
    reviewed_at timestamp with time zone,
    reject_reason text,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: community_submissions_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.community_submissions_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: community_submissions_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.community_submissions_id_seq OWNED BY public.community_submissions.id;


--
-- Name: document_chunks; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.document_chunks (
    id bigint NOT NULL,
    run_id bigint NOT NULL,
    ordinal integer NOT NULL,
    body text NOT NULL,
    heading text NOT NULL,
    source text NOT NULL,
    location jsonb NOT NULL,
    search_vector tsvector NOT NULL,
    embedding public.vector
);


--
-- Name: document_chunks_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.document_chunks_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: document_chunks_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.document_chunks_id_seq OWNED BY public.document_chunks.id;


--
-- Name: document_index_runs; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.document_index_runs (
    id bigint NOT NULL,
    document_id integer NOT NULL,
    checksum text NOT NULL,
    model text DEFAULT ''::text NOT NULL,
    processor integer DEFAULT 1 NOT NULL,
    status text DEFAULT 'pending'::text NOT NULL,
    is_active boolean DEFAULT false NOT NULL,
    attempts integer DEFAULT 0 NOT NULL,
    next_attempt timestamp with time zone DEFAULT now() NOT NULL,
    last_error text,
    coverage jsonb DEFAULT '{}'::jsonb NOT NULL,
    summary jsonb,
    lease_owner uuid,
    lease_expires_at timestamp with time zone,
    heartbeat_at timestamp with time zone,
    rate_limit_count integer DEFAULT 0 NOT NULL,
    last_rate_limited_at timestamp with time zone,
    publish_attempts integer DEFAULT 0 NOT NULL,
    recovery_count integer DEFAULT 0 NOT NULL,
    progress_at timestamp with time zone
);


--
-- Name: document_index_runs_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.document_index_runs_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: document_index_runs_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.document_index_runs_id_seq OWNED BY public.document_index_runs.id;


--
-- Name: document_ratings_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.document_ratings_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: document_ratings_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.document_ratings_id_seq OWNED BY public.document_ratings.id;


--
-- Name: document_shares; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.document_shares (
    id integer NOT NULL,
    document_id integer,
    source_document_id integer,
    from_user_id integer NOT NULL,
    to_user_id integer NOT NULL,
    share_type character varying(20) NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    source_workspace_id integer,
    status character varying(20) DEFAULT 'pending'::character varying,
    message character varying(500),
    expires_at timestamp with time zone,
    responded_at timestamp with time zone,
    CONSTRAINT chk_document_shares_status CHECK (((status)::text = ANY ((ARRAY['pending'::character varying, 'accepted'::character varying, 'rejected'::character varying, 'auto_accepted'::character varying, 'expired'::character varying, 'withdrawn'::character varying])::text[])))
);


--
-- Name: document_shares_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.document_shares_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: document_shares_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.document_shares_id_seq OWNED BY public.document_shares.id;


--
-- Name: document_stats; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.document_stats (
    document_id integer NOT NULL,
    view_count integer DEFAULT 0 NOT NULL,
    download_count integer DEFAULT 0 NOT NULL,
    save_count integer DEFAULT 0 NOT NULL,
    share_count integer DEFAULT 0 NOT NULL,
    unique_viewers integer DEFAULT 0 NOT NULL,
    trending_score double precision DEFAULT 0.0 NOT NULL,
    last_activity_at timestamp with time zone,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: document_tags; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.document_tags (
    document_id integer NOT NULL,
    tag_id integer NOT NULL
);


--
-- Name: document_versions; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.document_versions (
    id integer NOT NULL,
    document_id integer NOT NULL,
    version_no integer NOT NULL,
    file_path character varying(1024) NOT NULL,
    checksum character varying(255),
    uploaded_by integer,
    note character varying(255),
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    file_size bigint,
    file_type character varying(255),
    CONSTRAINT ck_document_versions_positive CHECK ((version_no > 0))
);


--
-- Name: document_versions_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.document_versions_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: document_versions_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.document_versions_id_seq OWNED BY public.document_versions.id;


--
-- Name: documents_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.documents_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: documents_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.documents_id_seq OWNED BY public.documents.id;


--
-- Name: download_logs_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.download_logs_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: download_logs_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.download_logs_id_seq OWNED BY public.download_logs.id;


--
-- Name: embedding_query_cache; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.embedding_query_cache (
    query_hash text NOT NULL,
    model_key text NOT NULL,
    embedding public.vector NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: embedding_quota_windows; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.embedding_quota_windows (
    scope text NOT NULL,
    request_tokens double precision DEFAULT 0 NOT NULL,
    request_refilled_at timestamp with time zone DEFAULT now() NOT NULL,
    token_tokens double precision DEFAULT 0 NOT NULL,
    token_refilled_at timestamp with time zone DEFAULT now() NOT NULL,
    day date DEFAULT CURRENT_DATE NOT NULL,
    day_requests integer DEFAULT 0 NOT NULL,
    blocked_until timestamp with time zone,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: faculties; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.faculties (
    id integer NOT NULL,
    code character varying(10) NOT NULL,
    name character varying(150) NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: faculties_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.faculties_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: faculties_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.faculties_id_seq OWNED BY public.faculties.id;


--
-- Name: favorites; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.favorites (
    user_id integer NOT NULL,
    document_id integer NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: folder_tags; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.folder_tags (
    folder_id integer NOT NULL,
    tag_id integer NOT NULL
);


--
-- Name: folders; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.folders (
    id integer NOT NULL,
    owner_id integer NOT NULL,
    name character varying(128) NOT NULL,
    color character varying(7),
    created_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    workspace_id integer
);


--
-- Name: folders_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.folders_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: folders_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.folders_id_seq OWNED BY public.folders.id;


--
-- Name: notes; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.notes (
    id integer NOT NULL,
    document_id integer NOT NULL,
    user_id integer NOT NULL,
    note text NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: notes_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.notes_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: notes_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.notes_id_seq OWNED BY public.notes.id;


--
-- Name: notifications; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.notifications (
    id integer NOT NULL,
    user_id integer NOT NULL,
    type character varying(50) NOT NULL,
    workspace_id integer,
    document_id integer,
    message character varying(255) NOT NULL,
    is_read boolean DEFAULT false NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    link character varying(255)
);


--
-- Name: notifications_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.notifications_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: notifications_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.notifications_id_seq OWNED BY public.notifications.id;


--
-- Name: subjects_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.subjects_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: subjects_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.subjects_id_seq OWNED BY public.subjects.id;


--
-- Name: tags; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.tags (
    id integer NOT NULL,
    owner_id integer,
    name character varying(128) NOT NULL,
    color character varying(7),
    parent_id integer,
    workspace_id integer
);


--
-- Name: tags_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.tags_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: tags_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.tags_id_seq OWNED BY public.tags.id;


--
-- Name: user_todos; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.user_todos (
    id integer NOT NULL,
    user_id integer NOT NULL,
    title character varying(255) NOT NULL,
    note text,
    task_type character varying(30) DEFAULT 'custom'::character varying NOT NULL,
    document_id integer,
    workspace_id integer,
    start_at timestamp with time zone,
    due_at timestamp with time zone,
    priority character varying(10) DEFAULT 'normal'::character varying NOT NULL,
    remind_before_minutes integer DEFAULT 30,
    reminded_at timestamp with time zone,
    completed_at timestamp with time zone,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: user_todos_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.user_todos_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: user_todos_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.user_todos_id_seq OWNED BY public.user_todos.id;


--
-- Name: users; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.users (
    id integer NOT NULL,
    username character varying(150) NOT NULL,
    email character varying(255) NOT NULL,
    password_hash character varying(255) NOT NULL,
    full_name character varying(150),
    role character varying(20) DEFAULT 'student'::character varying NOT NULL,
    student_code character varying(20),
    class_id integer,
    faculty_id integer,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: users_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.users_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: users_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.users_id_seq OWNED BY public.users.id;


--
-- Name: workspace_invitations; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.workspace_invitations (
    id integer NOT NULL,
    workspace_id integer NOT NULL,
    invited_user_id integer NOT NULL,
    invited_by integer NOT NULL,
    status character varying(20) NOT NULL,
    responded_at timestamp with time zone,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    message character varying(500)
);


--
-- Name: workspace_invitations_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.workspace_invitations_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: workspace_invitations_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.workspace_invitations_id_seq OWNED BY public.workspace_invitations.id;


--
-- Name: workspace_members; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.workspace_members (
    workspace_id integer NOT NULL,
    user_id integer NOT NULL,
    permission_level character varying(10) NOT NULL,
    joined_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT chk_workspace_members_permission CHECK (((permission_level)::text = ANY ((ARRAY['view'::character varying, 'full'::character varying])::text[])))
);


--
-- Name: workspace_tags; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.workspace_tags (
    id integer NOT NULL,
    workspace_id integer NOT NULL,
    tag_id integer NOT NULL,
    owner_user_id integer NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: workspace_tags_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.workspace_tags_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: workspace_tags_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.workspace_tags_id_seq OWNED BY public.workspace_tags.id;


--
-- Name: workspaces; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.workspaces (
    id integer NOT NULL,
    type character varying(20) NOT NULL,
    name character varying(150) NOT NULL,
    description text,
    owner_id integer NOT NULL,
    ref_class_id integer,
    ref_faculty_id integer,
    default_member_permission character varying(10) NOT NULL,
    is_deleted boolean NOT NULL,
    deleted_at timestamp with time zone,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP,
    is_dissolving boolean DEFAULT false NOT NULL,
    dissolve_at timestamp with time zone,
    CONSTRAINT chk_workspaces_type CHECK (((type)::text = ANY ((ARRAY['group'::character varying, 'faculty'::character varying, 'class'::character varying])::text[])))
);


--
-- Name: workspaces_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.workspaces_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: workspaces_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.workspaces_id_seq OWNED BY public.workspaces.id;


--
-- Name: categories id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.categories ALTER COLUMN id SET DEFAULT nextval('public.categories_id_seq'::regclass);


--
-- Name: classes id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.classes ALTER COLUMN id SET DEFAULT nextval('public.classes_id_seq'::regclass);


--
-- Name: community_submissions id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.community_submissions ALTER COLUMN id SET DEFAULT nextval('public.community_submissions_id_seq'::regclass);


--
-- Name: document_chunks id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.document_chunks ALTER COLUMN id SET DEFAULT nextval('public.document_chunks_id_seq'::regclass);


--
-- Name: document_index_runs id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.document_index_runs ALTER COLUMN id SET DEFAULT nextval('public.document_index_runs_id_seq'::regclass);


--
-- Name: document_ratings id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.document_ratings ALTER COLUMN id SET DEFAULT nextval('public.document_ratings_id_seq'::regclass);


--
-- Name: document_shares id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.document_shares ALTER COLUMN id SET DEFAULT nextval('public.document_shares_id_seq'::regclass);


--
-- Name: document_versions id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.document_versions ALTER COLUMN id SET DEFAULT nextval('public.document_versions_id_seq'::regclass);


--
-- Name: documents id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.documents ALTER COLUMN id SET DEFAULT nextval('public.documents_id_seq'::regclass);


--
-- Name: download_logs id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.download_logs ALTER COLUMN id SET DEFAULT nextval('public.download_logs_id_seq'::regclass);


--
-- Name: faculties id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.faculties ALTER COLUMN id SET DEFAULT nextval('public.faculties_id_seq'::regclass);


--
-- Name: folders id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.folders ALTER COLUMN id SET DEFAULT nextval('public.folders_id_seq'::regclass);


--
-- Name: notes id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.notes ALTER COLUMN id SET DEFAULT nextval('public.notes_id_seq'::regclass);


--
-- Name: notifications id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.notifications ALTER COLUMN id SET DEFAULT nextval('public.notifications_id_seq'::regclass);


--
-- Name: subjects id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.subjects ALTER COLUMN id SET DEFAULT nextval('public.subjects_id_seq'::regclass);


--
-- Name: tags id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.tags ALTER COLUMN id SET DEFAULT nextval('public.tags_id_seq'::regclass);


--
-- Name: user_todos id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.user_todos ALTER COLUMN id SET DEFAULT nextval('public.user_todos_id_seq'::regclass);


--
-- Name: users id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.users ALTER COLUMN id SET DEFAULT nextval('public.users_id_seq'::regclass);


--
-- Name: workspace_invitations id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.workspace_invitations ALTER COLUMN id SET DEFAULT nextval('public.workspace_invitations_id_seq'::regclass);


--
-- Name: workspace_tags id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.workspace_tags ALTER COLUMN id SET DEFAULT nextval('public.workspace_tags_id_seq'::regclass);


--
-- Name: workspaces id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.workspaces ALTER COLUMN id SET DEFAULT nextval('public.workspaces_id_seq'::regclass);


--
-- Name: alembic_version alembic_version_pkc; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.alembic_version
    ADD CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num);


--
-- Name: categories categories_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.categories
    ADD CONSTRAINT categories_pkey PRIMARY KEY (id);


--
-- Name: classes classes_code_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.classes
    ADD CONSTRAINT classes_code_key UNIQUE (code);


--
-- Name: classes classes_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.classes
    ADD CONSTRAINT classes_pkey PRIMARY KEY (id);


--
-- Name: community_submissions community_submissions_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.community_submissions
    ADD CONSTRAINT community_submissions_pkey PRIMARY KEY (id);


--
-- Name: document_chunks document_chunks_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.document_chunks
    ADD CONSTRAINT document_chunks_pkey PRIMARY KEY (id);


--
-- Name: document_chunks document_chunks_run_id_ordinal_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.document_chunks
    ADD CONSTRAINT document_chunks_run_id_ordinal_key UNIQUE (run_id, ordinal);


--
-- Name: document_index_runs document_index_runs_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.document_index_runs
    ADD CONSTRAINT document_index_runs_pkey PRIMARY KEY (id);


--
-- Name: document_ratings document_ratings_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.document_ratings
    ADD CONSTRAINT document_ratings_pkey PRIMARY KEY (id);


--
-- Name: document_ratings document_ratings_unique_user_doc; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.document_ratings
    ADD CONSTRAINT document_ratings_unique_user_doc UNIQUE (document_id, user_id);


--
-- Name: document_shares document_shares_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.document_shares
    ADD CONSTRAINT document_shares_pkey PRIMARY KEY (id);


--
-- Name: document_stats document_stats_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.document_stats
    ADD CONSTRAINT document_stats_pkey PRIMARY KEY (document_id);


--
-- Name: document_tags document_tags_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.document_tags
    ADD CONSTRAINT document_tags_pkey PRIMARY KEY (document_id, tag_id);


--
-- Name: document_versions document_versions_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.document_versions
    ADD CONSTRAINT document_versions_pkey PRIMARY KEY (id);


--
-- Name: documents documents_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.documents
    ADD CONSTRAINT documents_pkey PRIMARY KEY (id);


--
-- Name: download_logs download_logs_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.download_logs
    ADD CONSTRAINT download_logs_pkey PRIMARY KEY (id);


--
-- Name: embedding_query_cache embedding_query_cache_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.embedding_query_cache
    ADD CONSTRAINT embedding_query_cache_pkey PRIMARY KEY (query_hash, model_key);


--
-- Name: embedding_quota_windows embedding_quota_windows_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.embedding_quota_windows
    ADD CONSTRAINT embedding_quota_windows_pkey PRIMARY KEY (scope);


--
-- Name: download_logs excl_activity_window; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.download_logs
    ADD CONSTRAINT excl_activity_window EXCLUDE USING gist (document_id WITH =, user_id WITH =, action WITH =, dedup_window WITH &&) WHERE ((dedup_window IS NOT NULL));


--
-- Name: faculties faculties_code_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.faculties
    ADD CONSTRAINT faculties_code_key UNIQUE (code);


--
-- Name: faculties faculties_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.faculties
    ADD CONSTRAINT faculties_pkey PRIMARY KEY (id);


--
-- Name: favorites favorites_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.favorites
    ADD CONSTRAINT favorites_pkey PRIMARY KEY (user_id, document_id);


--
-- Name: folder_tags folder_tags_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.folder_tags
    ADD CONSTRAINT folder_tags_pkey PRIMARY KEY (folder_id, tag_id);


--
-- Name: folders folders_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.folders
    ADD CONSTRAINT folders_pkey PRIMARY KEY (id);


--
-- Name: notes notes_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.notes
    ADD CONSTRAINT notes_pkey PRIMARY KEY (id);


--
-- Name: notifications notifications_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.notifications
    ADD CONSTRAINT notifications_pkey PRIMARY KEY (id);


--
-- Name: workspace_members pk_workspace_members; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.workspace_members
    ADD CONSTRAINT pk_workspace_members PRIMARY KEY (workspace_id, user_id);


--
-- Name: subjects subjects_code_faculty_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.subjects
    ADD CONSTRAINT subjects_code_faculty_key UNIQUE (faculty_id, code);


--
-- Name: subjects subjects_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.subjects
    ADD CONSTRAINT subjects_pkey PRIMARY KEY (id);


--
-- Name: tags tags_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.tags
    ADD CONSTRAINT tags_pkey PRIMARY KEY (id);


--
-- Name: document_versions uq_document_versions_number; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.document_versions
    ADD CONSTRAINT uq_document_versions_number UNIQUE (document_id, version_no);


--
-- Name: workspace_tags uq_workspace_tag; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.workspace_tags
    ADD CONSTRAINT uq_workspace_tag UNIQUE (workspace_id, tag_id);


--
-- Name: user_todos user_todos_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.user_todos
    ADD CONSTRAINT user_todos_pkey PRIMARY KEY (id);


--
-- Name: users users_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.users
    ADD CONSTRAINT users_pkey PRIMARY KEY (id);


--
-- Name: users users_student_code_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.users
    ADD CONSTRAINT users_student_code_key UNIQUE (student_code);


--
-- Name: workspace_invitations workspace_invitations_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.workspace_invitations
    ADD CONSTRAINT workspace_invitations_pkey PRIMARY KEY (id);


--
-- Name: workspace_tags workspace_tags_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.workspace_tags
    ADD CONSTRAINT workspace_tags_pkey PRIMARY KEY (id);


--
-- Name: workspaces workspaces_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.workspaces
    ADD CONSTRAINT workspaces_pkey PRIMARY KEY (id);


--
-- Name: idx_documents_title_trgm; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_documents_title_trgm ON public.documents USING gin (title public.gin_trgm_ops);


--
-- Name: idx_subjects_name_trgm; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_subjects_name_trgm ON public.subjects USING gin (name public.gin_trgm_ops);


--
-- Name: idx_users_email_trgm; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_users_email_trgm ON public.users USING gin (email public.gin_trgm_ops);


--
-- Name: idx_users_full_name_trgm; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_users_full_name_trgm ON public.users USING gin (full_name public.gin_trgm_ops);


--
-- Name: idx_users_student_code_trgm; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_users_student_code_trgm ON public.users USING gin (student_code public.gin_trgm_ops);


--
-- Name: idx_users_username_trgm; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_users_username_trgm ON public.users USING gin (username public.gin_trgm_ops);


--
-- Name: idx_workspaces_name_trgm; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_workspaces_name_trgm ON public.workspaces USING gin (name public.gin_trgm_ops);


--
-- Name: ix_chunk_fts; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_chunk_fts ON public.document_chunks USING gin (search_vector);


--
-- Name: ix_community_submissions_reviewed_by; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_community_submissions_reviewed_by ON public.community_submissions USING btree (reviewed_by);


--
-- Name: ix_community_submissions_status; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_community_submissions_status ON public.community_submissions USING btree (status);


--
-- Name: ix_community_submissions_subject; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_community_submissions_subject ON public.community_submissions USING btree (subject_id);


--
-- Name: ix_community_submissions_submitter; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_community_submissions_submitter ON public.community_submissions USING btree (submitter_id);


--
-- Name: ix_document_ratings_document_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_document_ratings_document_id ON public.document_ratings USING btree (document_id);


--
-- Name: ix_document_ratings_user_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_document_ratings_user_id ON public.document_ratings USING btree (user_id);


--
-- Name: ix_document_run_lease; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_document_run_lease ON public.document_index_runs USING btree (lease_expires_at) WHERE (status = 'processing'::text);


--
-- Name: ix_document_run_lookup; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_document_run_lookup ON public.document_index_runs USING btree (document_id, id DESC);


--
-- Name: ix_document_run_queue; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_document_run_queue ON public.document_index_runs USING btree (next_attempt, id) WHERE (status = ANY (ARRAY['pending'::text, 'retry'::text]));


--
-- Name: ix_document_shares_from_user_status; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_document_shares_from_user_status ON public.document_shares USING btree (from_user_id, status);


--
-- Name: ix_document_shares_to_user_status; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_document_shares_to_user_status ON public.document_shares USING btree (to_user_id, status);


--
-- Name: ix_document_tags_tag_document; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_document_tags_tag_document ON public.document_tags USING btree (tag_id, document_id);


--
-- Name: ix_documents_bundle_parent_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_documents_bundle_parent_id ON public.documents USING btree (bundle_parent_id);


--
-- Name: ix_documents_checksum; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_documents_checksum ON public.documents USING btree (checksum);


--
-- Name: ix_documents_is_public; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_documents_is_public ON public.documents USING btree (is_public);


--
-- Name: ix_documents_owner_workspace_created; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_documents_owner_workspace_created ON public.documents USING btree (owner_id, workspace_id, is_deleted, is_public, bundle_parent_id, created_at, id);


--
-- Name: ix_documents_search_vector; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_documents_search_vector ON public.documents USING gin (search_vector);


--
-- Name: ix_documents_source_owner; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_documents_source_owner ON public.documents USING btree (source_document_id, owner_id) WHERE ((is_deleted = false) AND (source_document_id IS NOT NULL));


--
-- Name: ix_documents_subject_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_documents_subject_id ON public.documents USING btree (subject_id);


--
-- Name: ix_documents_workspace_created; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_documents_workspace_created ON public.documents USING btree (workspace_id, is_deleted, bundle_parent_id, created_at, id);


--
-- Name: ix_download_logs_action_created_at; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_download_logs_action_created_at ON public.download_logs USING btree (action, created_at DESC);


--
-- Name: ix_download_logs_document_id_created_at; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_download_logs_document_id_created_at ON public.download_logs USING btree (document_id, created_at DESC);


--
-- Name: ix_download_logs_user_action_created_document; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_download_logs_user_action_created_document ON public.download_logs USING btree (user_id, action, created_at, document_id);


--
-- Name: ix_download_logs_user_id_created_at; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_download_logs_user_id_created_at ON public.download_logs USING btree (user_id, created_at DESC);


--
-- Name: ix_embedding_query_cache_created; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_embedding_query_cache_created ON public.embedding_query_cache USING btree (created_at);


--
-- Name: ix_folders_workspace_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_folders_workspace_id ON public.folders USING btree (workspace_id);


--
-- Name: ix_owner_user_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_owner_user_id ON public.workspace_tags USING btree (owner_user_id);


--
-- Name: ix_subjects_faculty_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_subjects_faculty_id ON public.subjects USING btree (faculty_id);


--
-- Name: ix_tag_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_tag_id ON public.workspace_tags USING btree (tag_id);


--
-- Name: ix_user_todos_user_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_user_todos_user_id ON public.user_todos USING btree (user_id);


--
-- Name: ix_users_email; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX ix_users_email ON public.users USING btree (email);


--
-- Name: ix_users_username; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX ix_users_username ON public.users USING btree (username);


--
-- Name: ix_workspace_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_workspace_id ON public.workspace_tags USING btree (workspace_id);


--
-- Name: ix_workspace_invitations_invited_user; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_workspace_invitations_invited_user ON public.workspace_invitations USING btree (invited_user_id, status);


--
-- Name: ix_workspace_members_user_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_workspace_members_user_id ON public.workspace_members USING btree (user_id);


--
-- Name: uq_community_subject_stats_subject_id; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_community_subject_stats_subject_id ON public.community_subject_stats USING btree (subject_id);


--
-- Name: uq_document_active_run; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_document_active_run ON public.document_index_runs USING btree (document_id) WHERE is_active;


--
-- Name: uq_document_open_run; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_document_open_run ON public.document_index_runs USING btree (document_id) WHERE (status = ANY (ARRAY['pending'::text, 'retry'::text, 'processing'::text]));


--
-- Name: uq_document_share_pending; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_document_share_pending ON public.document_shares USING btree (from_user_id, to_user_id, source_document_id) WHERE (((status)::text = 'pending'::text) AND (source_document_id IS NOT NULL));


--
-- Name: document_tags protect_pending_group; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER protect_pending_group BEFORE INSERT OR DELETE OR UPDATE ON public.document_tags FOR EACH ROW EXECUTE FUNCTION public.guard_group_write();


--
-- Name: document_versions protect_pending_group; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER protect_pending_group BEFORE INSERT OR DELETE OR UPDATE ON public.document_versions FOR EACH ROW EXECUTE FUNCTION public.guard_group_write();


--
-- Name: documents protect_pending_group; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER protect_pending_group BEFORE INSERT OR DELETE OR UPDATE ON public.documents FOR EACH ROW EXECUTE FUNCTION public.guard_group_write();


--
-- Name: favorites protect_pending_group; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER protect_pending_group BEFORE INSERT OR DELETE OR UPDATE ON public.favorites FOR EACH ROW EXECUTE FUNCTION public.guard_group_write();


--
-- Name: folder_tags protect_pending_group; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER protect_pending_group BEFORE INSERT OR DELETE OR UPDATE ON public.folder_tags FOR EACH ROW EXECUTE FUNCTION public.guard_group_write();


--
-- Name: folders protect_pending_group; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER protect_pending_group BEFORE INSERT OR DELETE OR UPDATE ON public.folders FOR EACH ROW EXECUTE FUNCTION public.guard_group_write();


--
-- Name: notes protect_pending_group; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER protect_pending_group BEFORE INSERT OR DELETE OR UPDATE ON public.notes FOR EACH ROW EXECUTE FUNCTION public.guard_group_write();


--
-- Name: tags protect_pending_group; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER protect_pending_group BEFORE INSERT OR DELETE OR UPDATE ON public.tags FOR EACH ROW EXECUTE FUNCTION public.guard_group_write();


--
-- Name: workspace_invitations protect_pending_group; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER protect_pending_group BEFORE INSERT OR DELETE OR UPDATE ON public.workspace_invitations FOR EACH ROW EXECUTE FUNCTION public.guard_group_write();


--
-- Name: workspace_members protect_pending_group; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER protect_pending_group BEFORE INSERT OR DELETE OR UPDATE ON public.workspace_members FOR EACH ROW EXECUTE FUNCTION public.guard_group_write();


--
-- Name: workspace_tags protect_pending_group; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER protect_pending_group BEFORE INSERT OR DELETE OR UPDATE ON public.workspace_tags FOR EACH ROW EXECUTE FUNCTION public.guard_group_write();


--
-- Name: documents protect_restore; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER protect_restore BEFORE UPDATE OF is_deleted, deleted_at ON public.documents FOR EACH ROW EXECUTE FUNCTION public.guard_restore();


--
-- Name: document_versions protect_storage; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER protect_storage BEFORE INSERT OR UPDATE OF file_path ON public.document_versions FOR EACH ROW EXECUTE FUNCTION public.lock_document_files();


--
-- Name: documents protect_storage; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER protect_storage BEFORE INSERT OR UPDATE OF file_path, thumbnail_path, markdown_path ON public.documents FOR EACH ROW EXECUTE FUNCTION public.lock_document_files();


--
-- Name: workspaces protect_workspace; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER protect_workspace BEFORE DELETE OR UPDATE ON public.workspaces FOR EACH ROW EXECUTE FUNCTION public.guard_workspace();


--
-- Name: documents queue_document_index; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER queue_document_index AFTER INSERT OR UPDATE OF checksum, content, markdown_path, file_path ON public.documents FOR EACH ROW EXECUTE FUNCTION public.queue_document_index();


--
-- Name: download_logs trg_document_activity; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER trg_document_activity AFTER INSERT ON public.download_logs REFERENCING NEW TABLE AS new_activity FOR EACH STATEMENT EXECUTE FUNCTION public.apply_document_activity();


--
-- Name: documents trg_documents_search_vector; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER trg_documents_search_vector BEFORE INSERT OR UPDATE OF title, description, content ON public.documents FOR EACH ROW EXECUTE FUNCTION public.update_document_search_vector();


--
-- Name: document_versions trg_trim_document_versions; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER trg_trim_document_versions AFTER INSERT ON public.document_versions FOR EACH ROW EXECUTE FUNCTION public.trim_document_versions();


--
-- Name: categories categories_owner_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.categories
    ADD CONSTRAINT categories_owner_id_fkey FOREIGN KEY (owner_id) REFERENCES public.users(id);


--
-- Name: categories categories_parent_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.categories
    ADD CONSTRAINT categories_parent_id_fkey FOREIGN KEY (parent_id) REFERENCES public.categories(id);


--
-- Name: classes classes_faculty_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.classes
    ADD CONSTRAINT classes_faculty_id_fkey FOREIGN KEY (faculty_id) REFERENCES public.faculties(id);


--
-- Name: community_submissions community_submissions_published_document_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.community_submissions
    ADD CONSTRAINT community_submissions_published_document_id_fkey FOREIGN KEY (published_document_id) REFERENCES public.documents(id) ON DELETE SET NULL;


--
-- Name: community_submissions community_submissions_reviewed_by_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.community_submissions
    ADD CONSTRAINT community_submissions_reviewed_by_fkey FOREIGN KEY (reviewed_by) REFERENCES public.users(id) ON DELETE SET NULL;


--
-- Name: community_submissions community_submissions_source_document_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.community_submissions
    ADD CONSTRAINT community_submissions_source_document_id_fkey FOREIGN KEY (source_document_id) REFERENCES public.documents(id) ON DELETE SET NULL;


--
-- Name: community_submissions community_submissions_subject_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.community_submissions
    ADD CONSTRAINT community_submissions_subject_id_fkey FOREIGN KEY (subject_id) REFERENCES public.subjects(id) ON DELETE CASCADE;


--
-- Name: community_submissions community_submissions_submitter_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.community_submissions
    ADD CONSTRAINT community_submissions_submitter_id_fkey FOREIGN KEY (submitter_id) REFERENCES public.users(id) ON DELETE CASCADE;


--
-- Name: document_chunks document_chunks_run_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.document_chunks
    ADD CONSTRAINT document_chunks_run_id_fkey FOREIGN KEY (run_id) REFERENCES public.document_index_runs(id) ON DELETE CASCADE;


--
-- Name: document_index_runs document_index_runs_document_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.document_index_runs
    ADD CONSTRAINT document_index_runs_document_id_fkey FOREIGN KEY (document_id) REFERENCES public.documents(id) ON DELETE CASCADE;


--
-- Name: document_ratings document_ratings_document_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.document_ratings
    ADD CONSTRAINT document_ratings_document_id_fkey FOREIGN KEY (document_id) REFERENCES public.documents(id) ON DELETE CASCADE;


--
-- Name: document_ratings document_ratings_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.document_ratings
    ADD CONSTRAINT document_ratings_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE;


--
-- Name: document_shares document_shares_document_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.document_shares
    ADD CONSTRAINT document_shares_document_id_fkey FOREIGN KEY (document_id) REFERENCES public.documents(id) ON DELETE SET NULL;


--
-- Name: document_shares document_shares_from_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.document_shares
    ADD CONSTRAINT document_shares_from_user_id_fkey FOREIGN KEY (from_user_id) REFERENCES public.users(id);


--
-- Name: document_shares document_shares_source_document_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.document_shares
    ADD CONSTRAINT document_shares_source_document_id_fkey FOREIGN KEY (source_document_id) REFERENCES public.documents(id) ON DELETE SET NULL;


--
-- Name: document_shares document_shares_source_workspace_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.document_shares
    ADD CONSTRAINT document_shares_source_workspace_id_fkey FOREIGN KEY (source_workspace_id) REFERENCES public.workspaces(id) ON DELETE CASCADE;


--
-- Name: document_shares document_shares_to_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.document_shares
    ADD CONSTRAINT document_shares_to_user_id_fkey FOREIGN KEY (to_user_id) REFERENCES public.users(id);


--
-- Name: document_stats document_stats_document_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.document_stats
    ADD CONSTRAINT document_stats_document_id_fkey FOREIGN KEY (document_id) REFERENCES public.documents(id) ON DELETE CASCADE;


--
-- Name: document_tags document_tags_document_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.document_tags
    ADD CONSTRAINT document_tags_document_id_fkey FOREIGN KEY (document_id) REFERENCES public.documents(id) ON DELETE CASCADE;


--
-- Name: document_tags document_tags_tag_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.document_tags
    ADD CONSTRAINT document_tags_tag_id_fkey FOREIGN KEY (tag_id) REFERENCES public.tags(id) ON DELETE CASCADE;


--
-- Name: document_versions document_versions_document_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.document_versions
    ADD CONSTRAINT document_versions_document_id_fkey FOREIGN KEY (document_id) REFERENCES public.documents(id);


--
-- Name: document_versions document_versions_uploaded_by_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.document_versions
    ADD CONSTRAINT document_versions_uploaded_by_fkey FOREIGN KEY (uploaded_by) REFERENCES public.users(id);


--
-- Name: documents documents_category_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.documents
    ADD CONSTRAINT documents_category_id_fkey FOREIGN KEY (category_id) REFERENCES public.categories(id);


--
-- Name: documents documents_owner_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.documents
    ADD CONSTRAINT documents_owner_id_fkey FOREIGN KEY (owner_id) REFERENCES public.users(id);


--
-- Name: documents documents_source_document_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.documents
    ADD CONSTRAINT documents_source_document_id_fkey FOREIGN KEY (source_document_id) REFERENCES public.documents(id) ON DELETE SET NULL;


--
-- Name: documents documents_subject_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.documents
    ADD CONSTRAINT documents_subject_id_fkey FOREIGN KEY (subject_id) REFERENCES public.subjects(id) ON DELETE SET NULL;


--
-- Name: documents documents_workspace_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.documents
    ADD CONSTRAINT documents_workspace_id_fkey FOREIGN KEY (workspace_id) REFERENCES public.workspaces(id);


--
-- Name: download_logs download_logs_document_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.download_logs
    ADD CONSTRAINT download_logs_document_id_fkey FOREIGN KEY (document_id) REFERENCES public.documents(id) ON DELETE SET NULL;


--
-- Name: download_logs download_logs_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.download_logs
    ADD CONSTRAINT download_logs_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id);


--
-- Name: download_logs download_logs_workspace_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.download_logs
    ADD CONSTRAINT download_logs_workspace_id_fkey FOREIGN KEY (workspace_id) REFERENCES public.workspaces(id) ON DELETE SET NULL;


--
-- Name: favorites favorites_document_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.favorites
    ADD CONSTRAINT favorites_document_id_fkey FOREIGN KEY (document_id) REFERENCES public.documents(id);


--
-- Name: favorites favorites_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.favorites
    ADD CONSTRAINT favorites_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id);


--
-- Name: documents fk_documents_bundle_parent_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.documents
    ADD CONSTRAINT fk_documents_bundle_parent_id FOREIGN KEY (bundle_parent_id) REFERENCES public.documents(id) ON DELETE CASCADE;


--
-- Name: folder_tags folder_tags_folder_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.folder_tags
    ADD CONSTRAINT folder_tags_folder_id_fkey FOREIGN KEY (folder_id) REFERENCES public.folders(id) ON DELETE CASCADE;


--
-- Name: folder_tags folder_tags_tag_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.folder_tags
    ADD CONSTRAINT folder_tags_tag_id_fkey FOREIGN KEY (tag_id) REFERENCES public.tags(id) ON DELETE CASCADE;


--
-- Name: folders folders_owner_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.folders
    ADD CONSTRAINT folders_owner_id_fkey FOREIGN KEY (owner_id) REFERENCES public.users(id);


--
-- Name: folders folders_workspace_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.folders
    ADD CONSTRAINT folders_workspace_id_fkey FOREIGN KEY (workspace_id) REFERENCES public.workspaces(id) ON DELETE CASCADE;


--
-- Name: notes notes_document_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.notes
    ADD CONSTRAINT notes_document_id_fkey FOREIGN KEY (document_id) REFERENCES public.documents(id);


--
-- Name: notes notes_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.notes
    ADD CONSTRAINT notes_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id);


--
-- Name: notifications notifications_document_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.notifications
    ADD CONSTRAINT notifications_document_id_fkey FOREIGN KEY (document_id) REFERENCES public.documents(id);


--
-- Name: notifications notifications_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.notifications
    ADD CONSTRAINT notifications_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id);


--
-- Name: notifications notifications_workspace_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.notifications
    ADD CONSTRAINT notifications_workspace_id_fkey FOREIGN KEY (workspace_id) REFERENCES public.workspaces(id);


--
-- Name: subjects subjects_faculty_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.subjects
    ADD CONSTRAINT subjects_faculty_id_fkey FOREIGN KEY (faculty_id) REFERENCES public.faculties(id) ON DELETE CASCADE;


--
-- Name: tags tags_owner_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.tags
    ADD CONSTRAINT tags_owner_id_fkey FOREIGN KEY (owner_id) REFERENCES public.users(id);


--
-- Name: tags tags_parent_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.tags
    ADD CONSTRAINT tags_parent_id_fkey FOREIGN KEY (parent_id) REFERENCES public.tags(id);


--
-- Name: tags tags_workspace_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.tags
    ADD CONSTRAINT tags_workspace_id_fkey FOREIGN KEY (workspace_id) REFERENCES public.workspaces(id);


--
-- Name: user_todos user_todos_document_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.user_todos
    ADD CONSTRAINT user_todos_document_id_fkey FOREIGN KEY (document_id) REFERENCES public.documents(id) ON DELETE SET NULL;


--
-- Name: user_todos user_todos_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.user_todos
    ADD CONSTRAINT user_todos_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE;


--
-- Name: user_todos user_todos_workspace_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.user_todos
    ADD CONSTRAINT user_todos_workspace_id_fkey FOREIGN KEY (workspace_id) REFERENCES public.workspaces(id) ON DELETE SET NULL;


--
-- Name: users users_class_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.users
    ADD CONSTRAINT users_class_id_fkey FOREIGN KEY (class_id) REFERENCES public.classes(id);


--
-- Name: users users_faculty_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.users
    ADD CONSTRAINT users_faculty_id_fkey FOREIGN KEY (faculty_id) REFERENCES public.faculties(id);


--
-- Name: workspace_invitations workspace_invitations_invited_by_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.workspace_invitations
    ADD CONSTRAINT workspace_invitations_invited_by_fkey FOREIGN KEY (invited_by) REFERENCES public.users(id) ON DELETE CASCADE;


--
-- Name: workspace_invitations workspace_invitations_invited_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.workspace_invitations
    ADD CONSTRAINT workspace_invitations_invited_user_id_fkey FOREIGN KEY (invited_user_id) REFERENCES public.users(id) ON DELETE CASCADE;


--
-- Name: workspace_invitations workspace_invitations_workspace_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.workspace_invitations
    ADD CONSTRAINT workspace_invitations_workspace_id_fkey FOREIGN KEY (workspace_id) REFERENCES public.workspaces(id) ON DELETE CASCADE;


--
-- Name: workspace_members workspace_members_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.workspace_members
    ADD CONSTRAINT workspace_members_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE;


--
-- Name: workspace_members workspace_members_workspace_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.workspace_members
    ADD CONSTRAINT workspace_members_workspace_id_fkey FOREIGN KEY (workspace_id) REFERENCES public.workspaces(id) ON DELETE CASCADE;


--
-- Name: workspace_tags workspace_tags_owner_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.workspace_tags
    ADD CONSTRAINT workspace_tags_owner_user_id_fkey FOREIGN KEY (owner_user_id) REFERENCES public.users(id) ON DELETE CASCADE;


--
-- Name: workspace_tags workspace_tags_tag_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.workspace_tags
    ADD CONSTRAINT workspace_tags_tag_id_fkey FOREIGN KEY (tag_id) REFERENCES public.tags(id) ON DELETE CASCADE;


--
-- Name: workspace_tags workspace_tags_workspace_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.workspace_tags
    ADD CONSTRAINT workspace_tags_workspace_id_fkey FOREIGN KEY (workspace_id) REFERENCES public.workspaces(id) ON DELETE CASCADE;


--
-- Name: workspaces workspaces_owner_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.workspaces
    ADD CONSTRAINT workspaces_owner_id_fkey FOREIGN KEY (owner_id) REFERENCES public.users(id) ON DELETE RESTRICT;


--
-- Name: workspaces workspaces_ref_class_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.workspaces
    ADD CONSTRAINT workspaces_ref_class_id_fkey FOREIGN KEY (ref_class_id) REFERENCES public.classes(id);


--
-- Name: workspaces workspaces_ref_faculty_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.workspaces
    ADD CONSTRAINT workspaces_ref_faculty_id_fkey FOREIGN KEY (ref_faculty_id) REFERENCES public.faculties(id);


--
-- PostgreSQL database dump complete
--

\unrestrict ve7RoLGrxohbS9KuUnMLWPJUCgq8vX9Y4Tcz5uIOVUtzP2eUZcho3dOdQnGmDsg

