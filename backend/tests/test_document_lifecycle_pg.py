"""Run explicitly against a migrated disposable DB. Each case rolls back its fixtures."""
import os

import psycopg2
import pytest

pytestmark = pytest.mark.skipif(not os.getenv("LIFECYCLE_TEST_DSN"), reason="needs disposable PostgreSQL")


@pytest.fixture()
def sql():
    conn = psycopg2.connect(os.environ["LIFECYCLE_TEST_DSN"])
    cur = conn.cursor()
    def run(query, *args):
        cur.execute(query, args)
        if cur.description:
            row = cur.fetchone()
            return row[0] if row else None
    try:
        run("""INSERT INTO users(id,username,email,password_hash)
               SELECT i,'member'||i,'member'||i||'@example.test','-' FROM generate_series(-5,-1) i""")
        run("""INSERT INTO workspaces(id,name,type,owner_id,is_deleted,default_member_permission)
               VALUES(-1,'Study','group',-1,false,'view')""")
        run("""INSERT INTO workspace_members(workspace_id,user_id,permission_level)
               VALUES(-1,-1,'full'),(-1,-2,'full'),(-1,-3,'view')""")
        yield run
    finally:
        conn.rollback()
        conn.close()


def doc(sql, key, owner=-2, group=-1, days=None, source=None, public=False, parent=None, bundle=False):
    sql("""INSERT INTO documents(id,title,file_path,checksum,owner_id,workspace_id,
               is_deleted,deleted_at,source_document_id,is_public,bundle_parent_id,is_bundle,file_size)
           VALUES(%s,'Book',%s,'test',%s,%s,%s,now()-%s*interval '24 hours',%s,%s,%s,%s,10)""",
        key, "__bundle__" if bundle else f"storage/2/{abs(key):032x}.pdf", owner, group,
        days is not None, days, source, public, parent, bundle)


def finish(sql):
    when = sql("""UPDATE workspaces SET is_dissolving=true, dissolve_at=now()-interval '1 second'
                  WHERE id=-1 RETURNING dissolve_at""")
    result = sql("SELECT finish_dissolution(-1,%s)", when)
    assert sql("SELECT finish_dissolution(-1,%s)", when) is None
    return result


def test_dissolution_matrix(sql):
    for i in range(1, 8):
        doc(sql, -i, days=28 if i in (2, 3) else None)
    doc(sql, -8, owner=-4)
    doc(sql, -9, owner=-4, days=2)
    for i in (3, 4, 5, 6):
        doc(sql, -10-i, owner=-3, group=None, days=28 if i in (5, 6) else None, source=-i)
    sql("SELECT apply_trash(-3,NULL,ARRAY[-16],'purge')")
    doc(sql, -17, group=None, days=29)
    sql("UPDATE documents SET source_document_id=-17 WHERE id=-7")
    doc(sql, -18, group=None, source=-4, public=True)
    sql("INSERT INTO faculties(id,name,code) VALUES(-1,'Science','SCI')")
    sql("INSERT INTO subjects(id,name,code,faculty_id) VALUES(-1,'Study','STD',-1)")
    sql("""INSERT INTO community_submissions(source_document_id,published_document_id,
           submitter_id,subject_id,status,reviewed_by) VALUES(-4,-18,-2,-1,'approved',-1)""")
    sql("INSERT INTO favorites(user_id,document_id) VALUES(-2,-4)")
    sql("INSERT INTO notes(user_id,document_id,note) VALUES(-2,-4,'private')")
    sql("INSERT INTO document_versions(document_id,version_no,file_path) VALUES(-4,1,'version')")
    sql("INSERT INTO notifications(user_id,document_id,type,message) VALUES(-1,-4,'test','test')")
    deadline = sql("SELECT deleted_at FROM documents WHERE id=-3")
    result = finish(sql)
    assert set(result['moved']) == {-1, -2, -3, -6}
    assert set(result['ids']) == {-4,-5,-7,-8,-9}
    assert 'version' in result['paths']
    assert sql("SELECT bool_and(workspace_id IS NULL AND is_deleted AND owner_id=-2) FROM documents WHERE id=ANY(%s)",result['moved'])
    assert sql("SELECT deleted_at FROM documents WHERE id=-3") == deadline
    assert sql("SELECT count(*) FROM documents WHERE id IN (-13,-14,-15,-17,-18)") == 5
    assert sql("SELECT is_deleted FROM documents WHERE id=-15")
    assert sql("SELECT NOT is_deleted AND is_public FROM documents WHERE id=-18")
    assert sql("""SELECT source_document_id IS NULL AND reviewed_by=-1 AND status='approved'
                  FROM community_submissions WHERE published_document_id=-18""")
    assert sql("SELECT count(*) FROM workspace_members WHERE workspace_id=-1") == 0


def test_bundle_keeps_separate_trash_and_deadline(sql):
    doc(sql,-1,bundle=True)
    doc(sql,-2,parent=-1)
    doc(sql,-3,parent=-1,days=28)
    doc(sql,-4,parent=-1)
    doc(sql,-5,group=None,source=-4)
    result=finish(sql)
    assert set(result['moved']) == {-1,-2,-3}
    assert sql("SELECT file_size FROM documents WHERE id=-1") == 10
    assert sql("SELECT bundle_parent_id FROM documents WHERE id=-3") is None
    sql("SELECT apply_trash(-2,NULL,ARRAY[-1,-2],'restore')")
    assert sql("SELECT is_deleted FROM documents WHERE id=-3")
    sql("SELECT apply_trash(-2,NULL,ARRAY[-1],'trash')")
    assert set(sql("SELECT apply_trash(-2,NULL,ARRAY[-1,-2,-1],'purge')")['ids'])=={-1,-2}
    assert sql("SELECT is_deleted FROM documents WHERE id=-3")


def test_repeated_request_cancel_permissions_and_stale_work(sql):
    doc(sql,-1)
    a=sql("SELECT group_transition(-1,-1,'request')")
    assert not sql("SELECT group_transition(-1,-1,'request')")['changed']
    sql("SELECT group_transition(-1,-2,'save')")
    for stmt in ("SELECT group_transition(-1,-3,'save')","SELECT group_transition(-1,-2,'cancel')",
                 "DELETE FROM workspace_members WHERE workspace_id=-1",
                 "UPDATE documents SET title='changed' WHERE id=-1",
                 "UPDATE workspaces SET name='changed' WHERE id=-1"):
        sql("SAVEPOINT guarded")
        with pytest.raises(psycopg2.Error) as error:
            sql(stmt)
        assert error.value.pgcode in ('P4003','P4024')
        sql("ROLLBACK TO guarded")
    sql("SELECT group_transition(-1,-1,'cancel')")
    assert sql("SELECT group_transition(-1,-1,'request')")['dissolve_at']!=a['dissolve_at']
    assert sql("SELECT finish_dissolution(-1,%s)",a['dissolve_at']) is None


def test_restore_deadline_and_wrong_scope(sql):
    doc(sql,-1,group=None,days=30)
    doc(sql,-2,group=None,days=29)
    for stmt,code in (("SELECT apply_trash(-2,NULL,ARRAY[-2,-1],'restore')","P4030"),
                      ("UPDATE documents SET is_deleted=false WHERE id=-1","P4030"),
                      ("SELECT apply_trash(-3,NULL,ARRAY[-1],'purge')","P4004")):
        sql("SAVEPOINT deadline")
        with pytest.raises(psycopg2.Error) as error:
            sql(stmt)
        assert error.value.pgcode==code
        sql("ROLLBACK TO deadline")
    assert sql("SELECT is_deleted FROM documents WHERE id=-2")
    sql("SELECT apply_trash(-2,NULL,ARRAY[-2],'restore')")
    assert sql("SELECT apply_trash(NULL,NULL,ARRAY[-1,-2],'expire')")['ids']==[-1]
