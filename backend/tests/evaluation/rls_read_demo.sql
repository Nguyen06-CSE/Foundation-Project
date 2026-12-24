-- Run only in a disposable local PostgreSQL as a role allowed to create roles.
-- No application table is touched. Disconnecting also rolls back on errors.
BEGIN;
CREATE ROLE library_rls_reader NOLOGIN;
CREATE TEMPORARY TABLE demo_documents(id integer PRIMARY KEY, owner_id integer);
INSERT INTO demo_documents VALUES (1, 10), (2, 20), (3, 10);
ALTER TABLE demo_documents ENABLE ROW LEVEL SECURITY;
CREATE POLICY owner_read ON demo_documents FOR SELECT
    USING (owner_id = nullif(current_setting('app.user_id', true), '')::integer);
GRANT SELECT ON demo_documents TO library_rls_reader;
SET LOCAL ROLE library_rls_reader;

DO $$
BEGIN
    IF EXISTS (SELECT FROM demo_documents) THEN
        RAISE EXCEPTION 'Missing identity must not grant access';
    END IF;
    PERFORM set_config('app.user_id', '10', true);
    IF (SELECT array_agg(id ORDER BY id) FROM demo_documents) IS DISTINCT FROM ARRAY[1,3] THEN
        RAISE EXCEPTION 'Wrong rows for reader 10';
    END IF;
    PERFORM set_config('app.user_id', '20', true);
    IF (SELECT array_agg(id ORDER BY id) FROM demo_documents) IS DISTINCT FROM ARRAY[2] THEN
        RAISE EXCEPTION 'Wrong rows for reader 20';
    END IF;
END $$;
ROLLBACK;
