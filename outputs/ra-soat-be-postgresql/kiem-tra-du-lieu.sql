-- Dành cho schema Alembic d4e5f6a7b8c9. Mỗi kết quả là số nhóm hoặc dòng cần xem lại.
-- Không thay đổi dữ liệu. Có truy vấn gom nhóm trên toàn bảng, nên chạy trên bản sao.
-- Giá trị > 0 là tín hiệu đối soát. Xem README.md trước khi quyết định dọn dữ liệu.
BEGIN TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY;
SET LOCAL statement_timeout = '60s';
SET LOCAL lock_timeout = '2s';
SET LOCAL search_path = pg_catalog, public;

SELECT version_num AS alembic_head FROM alembic_version;

-- Mỗi nhóm trùng chỉ tính một lần, dù có nhiều hơn hai hàng.
SELECT 'submission_pending' AS dau_hieu, count(*) AS so_nhom
FROM (SELECT source_document_id FROM community_submissions WHERE status='pending'
      GROUP BY source_document_id HAVING count(*)>1) q
UNION ALL
SELECT 'invitation_pending', count(*)
FROM (SELECT workspace_id, invited_user_id FROM workspace_invitations WHERE status='pending'
      GROUP BY workspace_id,invited_user_id HAVING count(*)>1) q
UNION ALL
SELECT 'personal_tag_name', count(*)
FROM (SELECT owner_id, lower(btrim(name)) FROM tags
      WHERE workspace_id IS NULL AND owner_id IS NOT NULL
      GROUP BY owner_id,lower(btrim(name)) HAVING count(*)>1) q
UNION ALL
SELECT 'document_version', count(*)
FROM (SELECT document_id,version_no FROM document_versions
      GROUP BY document_id,version_no HAVING count(*)>1) q
UNION ALL
SELECT 'personal_active_source', count(*)
FROM (SELECT owner_id,source_document_id FROM documents
      WHERE workspace_id IS NULL AND NOT is_public AND NOT is_deleted
        AND source_document_id IS NOT NULL AND bundle_parent_id IS NULL
      GROUP BY owner_id,source_document_id HAVING count(*)>1) q
UNION ALL
SELECT 'public_active_source_subject', count(*)
FROM (SELECT source_document_id, subject_id FROM documents
      WHERE is_public AND NOT is_deleted AND source_document_id IS NOT NULL
      GROUP BY source_document_id,subject_id HAVING count(*)>1) q
UNION ALL
SELECT 'upload_checksum_including_trash', count(*)
FROM (SELECT workspace_id,CASE WHEN workspace_id IS NULL THEN owner_id END,checksum
      FROM documents WHERE NOT is_public AND NOT is_bundle AND source_document_id IS NULL
      GROUP BY 1,2,3 HAVING count(*)>1) q
UNION ALL
SELECT 'ambiguous_login_identifier', count(*)
FROM (SELECT item FROM users u CROSS JOIN LATERAL
         (VALUES(u.username),(u.email),(u.student_code)) AS ids(item)
      WHERE item IS NOT NULL GROUP BY item HAVING count(DISTINCT u.id)>1) q
UNION ALL
SELECT 'same_subject_name_several_faculties', count(*)
FROM (SELECT name FROM subjects GROUP BY name HAVING count(DISTINCT faculty_id)>1) q
UNION ALL
SELECT 'todo_multiple_reminders',count(*) FROM (
    SELECT user_id,link FROM notifications WHERE type='todo_due' AND link IS NOT NULL
    GROUP BY user_id,link HAVING count(*)>1
) q
ORDER BY 1;

-- Đếm dòng. Các nhóm có thể giao nhau, không cộng thành tổng số lỗi.
WITH sizes AS (
    SELECT bundle_parent_id, sum(file_size) FILTER (WHERE NOT is_deleted) AS bytes_active
    FROM documents WHERE bundle_parent_id IS NOT NULL GROUP BY bundle_parent_id
)
SELECT 'bundle_size_active_children' AS dau_hieu, count(*) AS so_dong
FROM documents b LEFT JOIN sizes s ON s.bundle_parent_id=b.id
WHERE b.is_bundle AND NOT b.is_deleted AND b.file_size IS DISTINCT FROM coalesce(s.bytes_active,0)
UNION ALL
SELECT 'bundle_invalid_parent_or_scope',count(*)
FROM documents c JOIN documents p ON p.id=c.bundle_parent_id
WHERE c.is_bundle OR c.id=p.id OR NOT p.is_bundle
   OR c.workspace_id IS DISTINCT FROM p.workspace_id OR c.is_public<>p.is_public
   OR (p.workspace_id IS NULL AND c.owner_id<>p.owner_id)
UNION ALL
SELECT 'bundle_active_child_deleted_parent',count(*)
FROM documents c JOIN documents p ON p.id=c.bundle_parent_id
WHERE NOT c.is_deleted AND p.is_deleted
UNION ALL
SELECT 'bundle_placeholder_as_file',count(*) FROM documents WHERE file_path='__bundle__' AND NOT is_bundle
UNION ALL
SELECT 'negative_size',count(*) FROM documents WHERE file_size<0
UNION ALL
SELECT 'document_deleted_timestamp',count(*) FROM documents WHERE is_deleted<>(deleted_at IS NOT NULL)
UNION ALL
SELECT 'public_trashed_by_dissolution',count(*) FROM documents
WHERE is_public AND is_deleted AND trash_source='group_dissolved'
UNION ALL
SELECT 'public_derived_from_live_group',count(*)
FROM documents p JOIN documents src ON src.id=p.source_document_id
JOIN workspaces w ON w.id=src.workspace_id
WHERE p.is_public AND NOT p.is_deleted AND NOT src.is_deleted AND NOT w.is_deleted AND w.type='group'
UNION ALL
SELECT 'unlinked_public_copy',count(*) FROM documents p
WHERE p.is_public AND NOT p.is_deleted AND p.source_document_id IS NOT NULL
AND NOT EXISTS (SELECT 1 FROM community_submissions s WHERE s.published_document_id=p.id AND s.status='approved')
UNION ALL
SELECT 'share_null_status',count(*) FROM document_shares WHERE status IS NULL
UNION ALL
SELECT 'share_pending_expired',count(*) FROM document_shares WHERE status='pending' AND expires_at<now()
UNION ALL
SELECT 'submission_status_or_reason',count(*) FROM community_submissions
WHERE status NOT IN ('pending','approved','rejected')
   OR (status='rejected' AND coalesce(btrim(reject_reason),'')='')
   OR ((status='pending')<>(reviewed_at IS NULL))
UNION ALL
SELECT 'invitation_status_or_time',count(*) FROM workspace_invitations
WHERE status NOT IN ('pending','accepted','rejected') OR ((status='pending')<>(responded_at IS NULL))
UNION ALL
SELECT 'group_owner_missing_full',count(*) FROM workspaces w
WHERE w.type='group' AND NOT w.is_deleted AND NOT EXISTS (
    SELECT 1 FROM workspace_members m WHERE m.workspace_id=w.id AND m.user_id=w.owner_id AND m.permission_level='full')
UNION ALL
SELECT 'group_default_permission',count(*) FROM workspaces
WHERE type='group' AND default_member_permission NOT IN ('view','full')
UNION ALL
SELECT 'legacy_workspace_tag',count(*) FROM tags WHERE workspace_id IS NOT NULL
UNION ALL
SELECT 'todo_invalid',count(*) FROM user_todos
WHERE due_at<start_at OR remind_before_minutes<0 OR btrim(title)=''
UNION ALL
SELECT 'class_faculty_mismatch', count(*) FROM users u JOIN classes c ON c.id=u.class_id
WHERE u.faculty_id IS NOT NULL AND u.faculty_id<>c.faculty_id
UNION ALL
SELECT 'index_run_inconsistent',count(*) FROM document_index_runs
WHERE status NOT IN ('pending','retry','processing','ready','empty','failed','obsolete')
   OR (is_active AND status NOT IN ('ready','empty'))
   OR (status='processing' AND (lease_owner IS NULL OR lease_expires_at IS NULL))
   OR least(attempts,recovery_count,rate_limit_count,publish_attempts)<0
UNION ALL
SELECT 'purge_with_favorites_or_notifications', count(*) FROM documents d
WHERE d.is_deleted AND (EXISTS (SELECT 1 FROM favorites f WHERE f.document_id=d.id)
                     OR EXISTS (SELECT 1 FROM notifications n WHERE n.document_id=d.id))
ORDER BY 1;
ROLLBACK;
