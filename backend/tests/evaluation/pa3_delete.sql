-- Install only in the disposable, migrated PA3 test database.
DO $$
BEGIN
    IF current_database() <> 'pa3_test' THEN
        RAISE EXCEPTION 'PA3 requires the isolated pa3_test database';
    END IF;
END;
$$;

CREATE ROLE pa3_owner NOLOGIN;
CREATE ROLE pa3_client NOLOGIN;
CREATE ROLE pa3_an LOGIN IN ROLE pa3_client;
CREATE ROLE pa3_binh LOGIN IN ROLE pa3_client;
CREATE SCHEMA pa3 AUTHORIZATION pa3_owner;

GRANT USAGE ON SCHEMA public TO pa3_owner;
GRANT SELECT (id, username) ON public.users TO pa3_owner;
GRANT SELECT (id, owner_id, is_deleted, workspace_id, is_public, is_orphaned,
              source_document_id, is_bundle, bundle_parent_id),
      DELETE, UPDATE (is_deleted) ON public.documents TO pa3_owner;
GRANT SELECT (document_id), DELETE ON public.document_versions TO pa3_owner;

CREATE FUNCTION pa3.permanently_delete_document(p_document_id integer)
RETURNS integer
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, pg_temp
AS $$
DECLARE
    versions_deleted integer;
    documents_deleted integer;
BEGIN
    -- FOR UPDATE also blocks new foreign-key references to this document until commit.
    PERFORM d.id
    FROM public.documents AS d
    JOIN public.users AS u ON u.id = d.owner_id
    WHERE d.id = p_document_id
      AND u.username = session_user::text
      AND d.is_deleted IS TRUE
      AND d.workspace_id IS NULL
      AND d.is_public IS FALSE
      AND d.is_orphaned IS FALSE
      AND d.source_document_id IS NULL
      AND d.is_bundle IS FALSE
      AND d.bundle_parent_id IS NULL
    FOR UPDATE OF d;

    IF NOT FOUND OR EXISTS (
        SELECT 1 FROM public.documents AS child WHERE child.bundle_parent_id = p_document_id
    ) THEN
        RAISE EXCEPTION 'Document is unavailable for personal deletion' USING ERRCODE = '42501';
    END IF;

    DELETE FROM public.document_versions WHERE document_id = p_document_id;
    GET DIAGNOSTICS versions_deleted = ROW_COUNT;
    RAISE NOTICE 'PA3 documents=% versions=%',
        (SELECT count(*) FROM public.documents WHERE id = p_document_id),
        (SELECT count(*) FROM public.document_versions WHERE document_id = p_document_id);

    DELETE FROM public.documents WHERE id = p_document_id;
    GET DIAGNOSTICS documents_deleted = ROW_COUNT;
    IF documents_deleted <> 1 THEN
        RAISE EXCEPTION 'Expected to delete exactly one document';
    END IF;

    RETURN versions_deleted;
END;
$$;

ALTER FUNCTION pa3.permanently_delete_document(integer) OWNER TO pa3_owner;
REVOKE ALL ON FUNCTION pa3.permanently_delete_document(integer) FROM PUBLIC;
GRANT USAGE ON SCHEMA pa3 TO pa3_client;
GRANT EXECUTE ON FUNCTION pa3.permanently_delete_document(integer) TO pa3_client;
