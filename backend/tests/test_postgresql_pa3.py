"""PA3 on a fresh, disposable cluster. Never use a configured application database."""
import os
import secrets
import subprocess
import sys
import time
from contextlib import ExitStack, closing
from pathlib import Path

import psycopg2
import pytest

pytestmark = pytest.mark.skipif(os.getenv("PA3_TEST") != "1", reason="opt in with PA3_TEST=1")
HERE = Path(__file__).resolve().parent
DELETE = "SELECT pa3.permanently_delete_document(%s)"
MIDPOINT = "PA3 documents=1 versions=0"


@pytest.fixture(scope="module")
def database():
    # Roles are cluster-wide. Only install them inside a container owned by this run.
    password = secrets.token_hex(24)
    container = subprocess.check_output(
        ["docker", "run", "--rm", "--pull=never", "-d", "-p", "127.0.0.1::5432",
         "-e", "POSTGRES_DB=pa3_test", "-e", "POSTGRES_PASSWORD", "pgvector/pgvector:pg18"],
        env=dict(os.environ, POSTGRES_PASSWORD=password), text=True,
    ).strip()
    try:
        address = subprocess.check_output(["docker", "port", container, "5432/tcp"], text=True)
        host, port = address.strip().split(":")
        assert host == "127.0.0.1" and port.isdecimal()
        params = dict(dbname="pa3_test", host=host, port=port, connect_timeout=3)
        with ExitStack() as stack:
            for attempt in range(100):
                try:
                    admin = psycopg2.connect(**params, user="postgres", password=password)
                    break
                except psycopg2.OperationalError:
                    if attempt == 99:
                        raise
                    time.sleep(0.2)
            stack.enter_context(closing(admin))
            url = f"postgresql+asyncpg://postgres:{password}@{host}:{port}/pa3_test"
            subprocess.run(
                [sys.executable, "-m", "alembic", "upgrade", "head"], check=True,
                cwd=HERE.parents[1], env=dict(os.environ, DATABASE_URL=url,
                                              SECRET_KEY="pa3-test", MINIO_ENDPOINT=""),
            )
            cur = stack.enter_context(admin.cursor())
            with admin:
                cur.execute((HERE / "evaluation/pa3_delete.sql").read_text())
                cur.execute("CREATE ROLE pa3_guard LOGIN")
                cur.execute("GRANT SELECT(id), DELETE ON documents TO pa3_guard")
                credentials = {r: secrets.token_hex(24) for r in ("pa3_an", "pa3_binh", "pa3_guard")}
                for role, secret in credentials.items():
                    cur.execute(f"ALTER ROLE {role} PASSWORD %s", (secret,))
                cur.execute("""
                    INSERT INTO users(id,username,email,password_hash)
                    VALUES (101,'pa3_an','an@example.invalid','test'),
                           (102,'pa3_binh','binh@example.invalid','test');
                    INSERT INTO tags(id,owner_id,name) VALUES (1,101,'PA3');
                    INSERT INTO workspaces(id,type,name,owner_id,default_member_permission,is_deleted)
                    VALUES (1,'group','PA3',101,'view',false);
                """)
            admin.autocommit = True
            cur.execute("SELECT current_setting('server_version'), version_num FROM alembic_version")
            print("PostgreSQL, Alembic:", cur.fetchone())
            clients = {}
            for role, secret in credentials.items():
                conn = psycopg2.connect(**params, user=role, password=secret)
                stack.enter_context(closing(conn))
                client = stack.enter_context(conn.cursor())
                with conn:
                    client.execute("SELECT session_user, current_user, current_setting('is_superuser')")
                    assert client.fetchone() == (role, role, "off")
                clients[role] = client
            yield cur, clients
    finally:
        subprocess.run(["docker", "stop", "-t", "5", container], check=True, stdout=subprocess.DEVNULL)


@pytest.fixture
def sample(database):
    admin, clients = database
    admin.execute("""
        INSERT INTO documents(owner_id,title,file_path,checksum,is_deleted,deleted_at)
        VALUES (101,'PA3','/fake/v6','v6',true,now()) RETURNING id
    """)
    doc = admin.fetchone()[0]
    admin.execute("""
        INSERT INTO document_versions(document_id,version_no,file_path,checksum,uploaded_by)
        SELECT %s, n, '/fake/v'||n, 'v'||n, 101 FROM generate_series(2,6) n;
        INSERT INTO document_tags(document_id,tag_id) VALUES (%s,1);
        INSERT INTO user_todos(user_id,title,document_id) VALUES (101,'PA3',%s) RETURNING id
    """, (doc, doc, doc))
    todo = admin.fetchone()[0]
    for client in clients.values():
        client.connection.notices.clear()
    return admin, clients, doc, todo


def snapshot(admin):
    """Compare complete rows, including control documents and unmodified file paths."""
    rows = {}
    for table in ("documents", "document_versions", "document_tags", "tags", "user_todos",
                  "favorites", "document_index_runs"):
        admin.execute(f"SELECT * FROM {table} ORDER BY 1,2")
        rows[table] = admin.fetchall()
    return rows


def rejected(client, query, doc, sqlstate="42501"):
    with pytest.raises(psycopg2.Error) as error, client.connection:
        client.execute(query, (doc,))
    assert error.value.pgcode == sqlstate
    print(client.connection.info.user, sqlstate, error.value.diag.message_primary)
    return error.value.diag.constraint_name


def test_foreign_keys(database):
    admin, _ = database
    admin.execute("""
        SELECT conrelid::regclass::text, confdeltype, condeferrable, condeferred
        FROM pg_constraint
        WHERE contype='f' AND confrelid='documents'::regclass
          AND conrelid IN ('document_versions'::regclass, 'favorites'::regclass,
                           'document_tags'::regclass, 'user_todos'::regclass)
    """)
    policies = admin.fetchall()
    print("FK on delete, deferrable, deferred:", policies)
    assert sorted(policies) == [
        ("document_tags", "c", False, False),
        ("document_versions", "a", False, False),
        ("favorites", "a", False, False),
        ("user_todos", "n", False, False),
    ]


def test_function_privileges(database):
    admin, _ = database
    admin.execute("""
        SELECT r.rolname, r.rolcanlogin, r.rolsuper, p.prosecdef, p.proconfig,
               has_function_privilege('pa3_guard', p.oid, 'EXECUTE'),
               has_function_privilege('pa3_client', p.oid, 'EXECUTE')
        FROM pg_proc p JOIN pg_roles r ON r.oid=p.proowner
        WHERE p.oid='pa3.permanently_delete_document(integer)'::regprocedure
    """)
    assert admin.fetchone() == (
        "pa3_owner", False, False, True, ["search_path=pg_catalog, pg_temp"], False, True
    )
    # A WHERE clause can fail just because SELECT is missing. Check write ACLs too.
    for role in ("pa3_an", "pa3_binh"):
        admin.execute("""
            SELECT has_table_privilege(%s, rel, 'DELETE, TRUNCATE'),
                   has_any_column_privilege(%s, rel, 'INSERT, UPDATE')
            FROM (VALUES ('public.documents'), ('public.document_versions'), ('public.users')) t(rel)
        """, (role, role))
        assert admin.fetchall() == [(False, False)] * 3


def test_invoker_cannot_act_with_client_privileges(sample):
    admin, clients, doc, _ = sample
    before = snapshot(admin)
    function = "pa3.permanently_delete_document(integer)"
    admin.execute(f"ALTER FUNCTION {function} SECURITY INVOKER")
    try:
        rejected(clients["pa3_an"], DELETE, doc)
        assert snapshot(admin) == before
    finally:
        admin.execute(f"ALTER FUNCTION {function} SECURITY DEFINER")


@pytest.mark.parametrize("query", [
    "DELETE FROM documents WHERE id=%s",
    "UPDATE documents SET is_deleted=true WHERE id=%s",
    "UPDATE document_versions SET version_no=99 WHERE document_id=%s",
    "DELETE FROM document_versions WHERE document_id=%s",
    "INSERT INTO document_versions(document_id,version_no,file_path) VALUES (%s,7,'/fake')",
])
def test_no_direct_write(sample, query):
    admin, clients, doc, _ = sample
    before = snapshot(admin)
    rejected(clients["pa3_an"], query, doc)
    assert snapshot(admin) == before


def test_commit(sample):
    admin, clients, doc, todo = sample
    an = clients["pa3_an"]
    with an.connection:
        an.execute(DELETE, (doc,))
        assert an.fetchone() == (5,)
        assert MIDPOINT in "".join(an.connection.notices)
    admin.execute("""
        SELECT (SELECT count(*) FROM documents WHERE id=%s),
               (SELECT count(*) FROM document_versions WHERE document_id=%s),
               (SELECT count(*) FROM document_tags WHERE document_id=%s),
               (SELECT count(*) FROM tags WHERE id=1),
               (SELECT count(*) FROM user_todos WHERE id=%s AND document_id IS NULL)
    """, (doc, doc, doc, todo))
    result = admin.fetchone()
    print("COMMIT documents, versions, links, tags, unlinked todos:", result)
    assert result == (0, 0, 0, 1, 1)


def test_rollback_on_favorite(sample):
    admin, clients, doc, _ = sample
    an = clients["pa3_an"]
    admin.execute("INSERT INTO favorites(user_id,document_id) VALUES (102,%s)", (doc,))
    before = snapshot(admin)
    admin.execute("SELECT version_no FROM document_versions WHERE document_id=%s ORDER BY 1", (doc,))
    assert [r[0] for r in admin.fetchall()] == [2, 3, 4, 5, 6]
    assert rejected(an, DELETE, doc, "23503") == "favorites_document_id_fkey"
    assert MIDPOINT in "".join(an.connection.notices)
    assert snapshot(admin) == before
    print("V2–V6 ->", "".join(an.connection.notices).strip(), "-> ROLLBACK: V2–V6, identical rows")


def test_version_fk_without_function(sample):
    admin, clients, doc, _ = sample
    before = snapshot(admin)
    fk = rejected(clients["pa3_guard"], "DELETE FROM documents WHERE id=%s", doc, "23503")
    assert fk == "document_versions_document_id_fkey"
    assert snapshot(admin) == before


@pytest.mark.parametrize("role, change", [
    ("pa3_binh", None),
    ("pa3_an", "is_deleted=false, deleted_at=NULL"),
    ("pa3_an", "is_public=true"),
    ("pa3_an", "is_orphaned=true"),
    ("pa3_an", "is_bundle=true"),
    ("pa3_an", "workspace_id=1"),
])
def test_scope(sample, role, change):
    admin, clients, doc, _ = sample
    if change:
        admin.execute(f"UPDATE documents SET {change} WHERE id=%s", (doc,))
    before = snapshot(admin)
    rejected(clients[role], DELETE, doc)
    assert MIDPOINT not in "".join(clients[role].connection.notices)
    assert snapshot(admin) == before


def test_bundle_relationship_blocks_both_ends(sample):
    admin, clients, parent, _ = sample
    # Even inconsistent data (is_bundle=false with a child) must not cascade.
    admin.execute("""
        INSERT INTO documents(owner_id,title,file_path,checksum,is_deleted,deleted_at,bundle_parent_id)
        VALUES (101,'Child','/fake/child','child',true,now(),%s) RETURNING id
    """, (parent,))
    child = admin.fetchone()[0]
    before = snapshot(admin)
    for doc in (parent, child):
        rejected(clients["pa3_an"], DELETE, doc)
    assert snapshot(admin) == before


def test_live_purge_role_and_atomic_batch(sample):
    admin, _, doc, _ = sample
    admin.execute("""
        INSERT INTO documents(owner_id,title,file_path,checksum,is_deleted,deleted_at)
        VALUES (101,'Other','/other','other',true,now()) RETURNING id
    """)
    other = admin.fetchone()[0]
    admin.execute("INSERT INTO favorites(user_id,document_id) VALUES (102,%s)", (doc,))
    before = snapshot(admin)
    with admin.connection:
        admin.execute("SET LOCAL ROLE foundation_purge_api")
        admin.execute("SELECT has_table_privilege(current_user, 'documents', 'DELETE')")
        assert admin.fetchone() == (False,)
    for actor, state in ((102, "P4004"), (101, "23503")):
        with pytest.raises(psycopg2.Error) as error, admin.connection:
            admin.execute("SET LOCAL ROLE foundation_purge_api")
            admin.execute("SELECT personal_apply_trash(%s, ARRAY[%s,%s])", (actor, other, doc))
        assert error.value.pgcode == state, error.value
        assert snapshot(admin) == before
    admin.execute("DELETE FROM favorites WHERE document_id=%s", (doc,))
    with admin.connection:
        admin.execute("SET LOCAL ROLE foundation_purge_api")
        admin.execute("SELECT personal_apply_trash(101, ARRAY[%s])", (doc,))
        result = admin.fetchone()[0]
    assert result["ids"] == [doc]
    assert set(result["paths"]) == {f"/fake/v{n}" for n in range(2, 7)}
    admin.execute("SELECT count(*) FROM documents WHERE id=%s", (doc,))
    assert admin.fetchone() == (0,)
