# Phạm vi kiểm tra bằng Graphify

[Kết quả và khuyến nghị](README.md) · [Đối soát SQL](kiem-tra-du-lieu.sql)

Bảng liệt kê mã Python trong đồ thị bổ sung của bản làm việc. Số nút và số cạnh `calls` lấy từ dữ liệu trích xuất trước khi Graphify hợp nhất nút. Cột cuối chỉ hiện các đích gọi khác tệp thuộc services hoặc jobs được Graphify đánh dấu `EXTRACTED`. Dấu gạch ngang có nghĩa là không có cạnh thỏa bộ lọc. Các SQL viết trong chuỗi, lệnh gọi động, tác vụ nền và trigger được kiểm tra riêng. Số cạnh không đo độ bao phủ của kiểm thử.


## alembic

| Tệp | Dòng | Nút | Cạnh gọi | Đích trong services và jobs |
|---|---:|---:|---:|---|
| [env.py](../../alembic/env.py) | 86 | 5 | 2 | — |

## alembic/versions

| Tệp | Dòng | Nút | Cạnh gọi | Đích trong services và jobs |
|---|---:|---:|---:|---|
| [45ab664fbe54_restore_fts_search_vector_trigger.py](../../alembic/versions/45ab664fbe54_restore_fts_search_vector_trigger.py) | 47 | 3 | 0 | — |
| [6a8f0b1c2d3e_add_download_logs_access_filter_index.py](../../alembic/versions/6a8f0b1c2d3e_add_download_logs_access_filter_index.py) | 40 | 3 | 0 | — |
| [93f46eb359df_add_workspace_tags_table.py](../../alembic/versions/93f46eb359df_add_workspace_tags_table.py) | 159 | 3 | 2 | — |
| [a1b2c3d4e5a7_index_run_lease.py](../../alembic/versions/a1b2c3d4e5a7_index_run_lease.py) | 84 | 3 | 0 | — |
| [a1b2c3d4e5f6_add_notifications_link_and_user_todos.py](../../alembic/versions/a1b2c3d4e5f6_add_notifications_link_and_user_todos.py) | 51 | 3 | 1 | — |
| [a2b3c4d5e6f7_drop_obsolete_processing_jobs_and_trash_batches.py](../../alembic/versions/a2b3c4d5e6f7_drop_obsolete_processing_jobs_and_trash_batches.py) | 119 | 3 | 0 | — |
| [b2c3d4e5a6b8_embedding_quota_cache.py](../../alembic/versions/b2c3d4e5a6b8_embedding_quota_cache.py) | 52 | 3 | 0 | — |
| [b3c4d5e6f7a8_sync_schema_shares_bundle_and_community_stats.py](../../alembic/versions/b3c4d5e6f7a8_sync_schema_shares_bundle_and_community_stats.py) | 255 | 3 | 0 | — |
| [b7c8d9e0f1a2_fix_fts_unaccent_trigger_and_backfill.py](../../alembic/versions/b7c8d9e0f1a2_fix_fts_unaccent_trigger_and_backfill.py) | 80 | 3 | 0 | — |
| [b7d8e9f0a1b2_index_run_progress_at.py](../../alembic/versions/b7d8e9f0a1b2_index_run_progress_at.py) | 24 | 3 | 0 | — |
| [c3d4e5f6a7b8_add_document_share_partial_unique_index.py](../../alembic/versions/c3d4e5f6a7b8_add_document_share_partial_unique_index.py) | 49 | 3 | 0 | — |
| [c8d9e0f1a2b3_backfill_missing_document_stats.py](../../alembic/versions/c8d9e0f1a2b3_backfill_missing_document_stats.py) | 57 | 3 | 0 | — |
| [c9d0e1f2a3b4_bridge_live_baseline_before_f844.py](../../alembic/versions/c9d0e1f2a3b4_bridge_live_baseline_before_f844.py) | 196 | 3 | 1 | — |
| [d4e5f6a7b8c9_document_activity.py](../../alembic/versions/d4e5f6a7b8c9_document_activity.py) | 156 | 4 | 2 | — |
| [d76927b437fe_add_activity_tracking.py](../../alembic/versions/d76927b437fe_add_activity_tracking.py) | 73 | 4 | 0 | — |
| [d9e0f1a2b3c4_map_legacy_tag_and_clear_workspace.py](../../alembic/versions/d9e0f1a2b3c4_map_legacy_tag_and_clear_workspace.py) | 50 | 3 | 0 | — |
| [dae4972dff87_init_full_db_elibrary.py](../../alembic/versions/dae4972dff87_init_full_db_elibrary.py) | 276 | 3 | 1 | — |
| [e0f1a2b3c4d5_batch2_integrity_normalization.py](../../alembic/versions/e0f1a2b3c4d5_batch2_integrity_normalization.py) | 109 | 3 | 0 | — |
| [e4f5a6b7c8d9_add_workspace_members_primary_key.py](../../alembic/versions/e4f5a6b7c8d9_add_workspace_members_primary_key.py) | 31 | 3 | 0 | — |
| [ea41b38547bc_document_index.py](../../alembic/versions/ea41b38547bc_document_index.py) | 54 | 3 | 0 | — |
| [f1a2b3c4d5e6_normalize_workspace_member_permission_levels.py](../../alembic/versions/f1a2b3c4d5e6_normalize_workspace_member_permission_levels.py) | 48 | 3 | 0 | — |
| [f2c3d4e5a6b7_add_pgvector_embeddings.py](../../alembic/versions/f2c3d4e5a6b7_add_pgvector_embeddings.py) | 19 | 3 | 0 | — |
| [f5a6b7c8d9e0_drop_duplicate_fts_gin_index.py](../../alembic/versions/f5a6b7c8d9e0_drop_duplicate_fts_gin_index.py) | 38 | 3 | 0 | — |
| [f844331e6c1e_add_is_dissolving_and_dissolve_at_to_.py](../../alembic/versions/f844331e6c1e_add_is_dissolving_and_dissolve_at_to_.py) | 56 | 3 | 2 | — |

## backend/app

| Tệp | Dòng | Nút | Cạnh gọi | Đích trong services và jobs |
|---|---:|---:|---:|---|
| [__init__.py](../../backend/app/__init__.py) | 0 | 1 | 0 | — |

## backend/app/constants

| Tệp | Dòng | Nút | Cạnh gọi | Đích trong services và jobs |
|---|---:|---:|---:|---|
| [__init__.py](../../backend/app/constants/__init__.py) | 0 | 1 | 0 | — |
| [activity_actions.py](../../backend/app/constants/activity_actions.py) | 17 | 2 | 0 | — |
| [trash_constants.py](../../backend/app/constants/trash_constants.py) | 4 | 1 | 0 | — |

## backend/app/core

| Tệp | Dòng | Nút | Cạnh gọi | Đích trong services và jobs |
|---|---:|---:|---:|---|
| [__init__.py](../../backend/app/core/__init__.py) | 0 | 1 | 0 | — |
| [config.py](../../backend/app/core/config.py) | 83 | 2 | 0 | — |
| [database.py](../../backend/app/core/database.py) | 25 | 2 | 0 | — |
| [demo_logger.py](../../backend/app/core/demo_logger.py) | 28 | 6 | 0 | — |
| [dependencies.py](../../backend/app/core/dependencies.py) | 94 | 7 | 4 | — |
| [roles.py](../../backend/app/core/roles.py) | 35 | 6 | 4 | — |
| [security.py](../../backend/app/core/security.py) | 84 | 7 | 2 | — |

## backend/app/jobs

| Tệp | Dòng | Nút | Cạnh gọi | Đích trong services và jobs |
|---|---:|---:|---:|---|
| [__init__.py](../../backend/app/jobs/__init__.py) | 1 | 1 | 0 | — |
| [scheduler.py](../../backend/app/jobs/scheduler.py) | 230 | 11 | 5 | [file_service](../../backend/app/services/file_service.py), [group_service](../../backend/app/services/group_service.py) |
| [main.py](../../backend/app/main.py) | 151 | 7 | 1 | [scheduler](../../backend/app/jobs/scheduler.py) |

## backend/app/models

| Tệp | Dòng | Nút | Cạnh gọi | Đích trong services và jobs |
|---|---:|---:|---:|---|
| [__init__.py](../../backend/app/models/__init__.py) | 54 | 1 | 0 | — |
| [academic_class.py](../../backend/app/models/academic_class.py) | 23 | 2 | 0 | — |
| [base.py](../../backend/app/models/base.py) | 16 | 3 | 0 | — |
| [category.py](../../backend/app/models/category.py) | 23 | 2 | 0 | — |
| [community_submission.py](../../backend/app/models/community_submission.py) | 34 | 2 | 0 | — |
| [document.py](../../backend/app/models/document.py) | 131 | 3 | 1 | — |
| [document_rating.py](../../backend/app/models/document_rating.py) | 28 | 2 | 0 | — |
| [document_share.py](../../backend/app/models/document_share.py) | 41 | 2 | 0 | — |
| [document_stats.py](../../backend/app/models/document_stats.py) | 38 | 2 | 0 | — |
| [document_tag.py](../../backend/app/models/document_tag.py) | 11 | 1 | 0 | — |
| [document_version.py](../../backend/app/models/document_version.py) | 22 | 2 | 0 | — |
| [download_log.py](../../backend/app/models/download_log.py) | 39 | 2 | 0 | — |
| [faculty.py](../../backend/app/models/faculty.py) | 24 | 2 | 0 | — |
| [favorite.py](../../backend/app/models/favorite.py) | 17 | 2 | 0 | — |
| [folder.py](../../backend/app/models/folder.py) | 31 | 2 | 0 | — |
| [folder_tag.py](../../backend/app/models/folder_tag.py) | 14 | 2 | 0 | — |
| [note.py](../../backend/app/models/note.py) | 19 | 2 | 0 | — |
| [notification.py](../../backend/app/models/notification.py) | 16 | 2 | 0 | — |
| [processing_job.py](../../backend/app/models/processing_job.py) | 26 | 4 | 0 | — |
| [subject.py](../../backend/app/models/subject.py) | 24 | 2 | 0 | — |
| [tag.py](../../backend/app/models/tag.py) | 36 | 2 | 0 | — |
| [todo.py](../../backend/app/models/todo.py) | 29 | 2 | 0 | — |
| [trash_batch.py](../../backend/app/models/trash_batch.py) | 26 | 5 | 0 | — |
| [user.py](../../backend/app/models/user.py) | 99 | 2 | 0 | — |
| [workspace.py](../../backend/app/models/workspace.py) | 96 | 3 | 0 | — |
| [workspace_invitation.py](../../backend/app/models/workspace_invitation.py) | 52 | 2 | 0 | — |
| [workspace_member.py](../../backend/app/models/workspace_member.py) | 44 | 2 | 0 | — |
| [workspace_tag.py](../../backend/app/models/workspace_tag.py) | 62 | 4 | 0 | — |

## backend/app/routers

| Tệp | Dòng | Nút | Cạnh gọi | Đích trong services và jobs |
|---|---:|---:|---:|---|
| [__init__.py](../../backend/app/routers/__init__.py) | 0 | 1 | 0 | — |
| [academic.py](../../backend/app/routers/academic.py) | 25 | 3 | 0 | — |
| [auth.py](../../backend/app/routers/auth.py) | 84 | 4 | 4 | [folder_service](../../backend/app/services/folder_service.py) |
| [categories.py](../../backend/app/routers/categories.py) | 69 | 5 | 0 | — |
| [dashboard.py](../../backend/app/routers/dashboard.py) | 28 | 3 | 1 | [dashboard_service](../../backend/app/services/dashboard_service.py) |
| [document_insights.py](../../backend/app/routers/document_insights.py) | 110 | 11 | 12 | [evidence_search](../../backend/app/services/evidence_search.py), [group_service](../../backend/app/services/group_service.py), [index_progress](../../backend/app/services/index_progress.py) |
| [document_versions.py](../../backend/app/routers/document_versions.py) | 34 | 2 | 0 | — |
| [documents.py](../../backend/app/routers/documents.py) | 1545 | 28 | 26 | [document_query_service](../../backend/app/services/document_query_service.py), [document_service](../../backend/app/services/document_service.py), [file_processor](../../backend/app/services/file_processor.py), [file_service](../../backend/app/services/file_service.py), [group_service](../../backend/app/services/group_service.py) |
| [download_logs.py](../../backend/app/routers/download_logs.py) | 22 | 2 | 0 | — |
| [favorites.py](../../backend/app/routers/favorites.py) | 38 | 4 | 0 | — |
| [folders.py](../../backend/app/routers/folders.py) | 277 | 15 | 13 | [folder_service](../../backend/app/services/folder_service.py) |
| [groups.py](../../backend/app/routers/groups.py) | 1668 | 55 | 65 | [document_query_service](../../backend/app/services/document_query_service.py), [document_service](../../backend/app/services/document_service.py), [file_processor](../../backend/app/services/file_processor.py), [file_service](../../backend/app/services/file_service.py), [folder_service](../../backend/app/services/folder_service.py), [group_service](../../backend/app/services/group_service.py) |
| [library.py](../../backend/app/routers/library.py) | 1474 | 45 | 14 | — |
| [notes.py](../../backend/app/routers/notes.py) | 48 | 5 | 0 | — |
| [notifications.py](../../backend/app/routers/notifications.py) | 111 | 10 | 0 | — |
| [search.py](../../backend/app/routers/search.py) | 64 | 4 | 5 | [evidence_search](../../backend/app/services/evidence_search.py), [search_service](../../backend/app/services/search_service.py) |
| [shares.py](../../backend/app/routers/shares.py) | 942 | 21 | 16 | [group_service](../../backend/app/services/group_service.py), [index_progress](../../backend/app/services/index_progress.py) |
| [stats.py](../../backend/app/routers/stats.py) | 244 | 5 | 3 | — |
| [tags.py](../../backend/app/routers/tags.py) | 224 | 8 | 0 | — |
| [todos.py](../../backend/app/routers/todos.py) | 166 | 6 | 3 | — |
| [trash.py](../../backend/app/routers/trash.py) | 123 | 5 | 4 | [document_service](../../backend/app/services/document_service.py) |
| [users.py](../../backend/app/routers/users.py) | 74 | 5 | 3 | — |
| [workspace_tags.py](../../backend/app/routers/workspace_tags.py) | 209 | 16 | 12 | [workspace_tag_service](../../backend/app/services/workspace_tag_service.py) |
| [workspaces.py](../../backend/app/routers/workspaces.py) | 55 | 3 | 0 | — |

## backend/app/schemas

| Tệp | Dòng | Nút | Cạnh gọi | Đích trong services và jobs |
|---|---:|---:|---:|---|
| [__init__.py](../../backend/app/schemas/__init__.py) | 0 | 1 | 0 | — |
| [academic.py](../../backend/app/schemas/academic.py) | 20 | 3 | 0 | — |
| [activity.py](../../backend/app/schemas/activity.py) | 69 | 7 | 0 | — |
| [auth.py](../../backend/app/schemas/auth.py) | 84 | 8 | 1 | — |
| [category.py](../../backend/app/schemas/category.py) | 26 | 5 | 0 | — |
| [dashboard.py](../../backend/app/schemas/dashboard.py) | 75 | 8 | 0 | — |
| [document.py](../../backend/app/schemas/document.py) | 149 | 14 | 1 | [file_service](../../backend/app/services/file_service.py) |
| [favorite.py](../../backend/app/schemas/favorite.py) | 16 | 3 | 0 | — |
| [folder.py](../../backend/app/schemas/folder.py) | 35 | 8 | 0 | — |
| [group.py](../../backend/app/schemas/group.py) | 102 | 15 | 0 | — |
| [library.py](../../backend/app/schemas/library.py) | 136 | 17 | 0 | — |
| [note.py](../../backend/app/schemas/note.py) | 23 | 4 | 0 | — |
| [notification.py](../../backend/app/schemas/notification.py) | 16 | 2 | 0 | — |
| [search.py](../../backend/app/schemas/search.py) | 47 | 6 | 0 | — |
| [share.py](../../backend/app/schemas/share.py) | 80 | 9 | 0 | — |
| [tag.py](../../backend/app/schemas/tag.py) | 36 | 7 | 0 | — |
| [todo.py](../../backend/app/schemas/todo.py) | 55 | 5 | 0 | — |
| [user.py](../../backend/app/schemas/user.py) | 36 | 6 | 0 | — |
| [workspace.py](../../backend/app/schemas/workspace.py) | 23 | 4 | 0 | — |
| [workspace_tag.py](../../backend/app/schemas/workspace_tag.py) | 38 | 9 | 0 | — |

## backend/app/services

| Tệp | Dòng | Nút | Cạnh gọi | Đích trong services và jobs |
|---|---:|---:|---:|---|
| [chunking.py](../../backend/app/services/chunking.py) | 123 | 8 | 13 | [file_processor](../../backend/app/services/file_processor.py), [file_service](../../backend/app/services/file_service.py) |
| [dashboard_service.py](../../backend/app/services/dashboard_service.py) | 309 | 2 | 7 | — |
| [document_query_service.py](../../backend/app/services/document_query_service.py) | 422 | 8 | 5 | [evidence_text](../../backend/app/services/evidence_text.py), [index_progress](../../backend/app/services/index_progress.py) |
| [document_service.py](../../backend/app/services/document_service.py) | 281 | 10 | 9 | [file_service](../../backend/app/services/file_service.py) |
| [embedding_errors.py](../../backend/app/services/embedding_errors.py) | 66 | 24 | 0 | — |
| [embedding_gateway.py](../../backend/app/services/embedding_gateway.py) | 185 | 12 | 24 | [embedding_errors](../../backend/app/services/embedding_errors.py), [embedding_rate_limit](../../backend/app/services/embedding_rate_limit.py), [embedding_service](../../backend/app/services/embedding_service.py) |
| [embedding_rate_limit.py](../../backend/app/services/embedding_rate_limit.py) | 378 | 29 | 20 | [embedding_errors](../../backend/app/services/embedding_errors.py) |
| [embedding_service.py](../../backend/app/services/embedding_service.py) | 103 | 4 | 9 | [embedding_errors](../../backend/app/services/embedding_errors.py), [embedding_rate_limit](../../backend/app/services/embedding_rate_limit.py) |
| [evidence_search.py](../../backend/app/services/evidence_search.py) | 377 | 16 | 34 | [embedding_gateway](../../backend/app/services/embedding_gateway.py), [embedding_service](../../backend/app/services/embedding_service.py), [evidence_text](../../backend/app/services/evidence_text.py), [search_service](../../backend/app/services/search_service.py) |
| [evidence_text.py](../../backend/app/services/evidence_text.py) | 275 | 23 | 28 | [search_service](../../backend/app/services/search_service.py) |
| [file_processor.py](../../backend/app/services/file_processor.py) | 269 | 13 | 10 | — |
| [file_service.py](../../backend/app/services/file_service.py) | 252 | 22 | 16 | — |
| [folder_service.py](../../backend/app/services/folder_service.py) | 146 | 7 | 3 | — |
| [group_service.py](../../backend/app/services/group_service.py) | 272 | 12 | 12 | — |
| [index_progress.py](../../backend/app/services/index_progress.py) | 163 | 12 | 4 | — |
| [index_worker.py](../../backend/app/services/index_worker.py) | 767 | 35 | 55 | [embedding_errors](../../backend/app/services/embedding_errors.py), [embedding_gateway](../../backend/app/services/embedding_gateway.py), [embedding_rate_limit](../../backend/app/services/embedding_rate_limit.py), [embedding_service](../../backend/app/services/embedding_service.py) |
| [search_service.py](../../backend/app/services/search_service.py) | 344 | 12 | 12 | — |
| [workspace_tag_service.py](../../backend/app/services/workspace_tag_service.py) | 180 | 13 | 1 | — |

## backend/app/utils

| Tệp | Dòng | Nút | Cạnh gọi | Đích trong services và jobs |
|---|---:|---:|---:|---|
| [checksum.py](../../backend/app/utils/checksum.py) | 23 | 2 | 1 | — |

## backend

| Tệp | Dòng | Nút | Cạnh gọi | Đích trong services và jobs |
|---|---:|---:|---:|---|
| [apply_fts.py](../../backend/apply_fts.py) | 28 | 2 | 0 | — |

## backend/db

| Tệp | Dòng | Nút | Cạnh gọi | Đích trong services và jobs |
|---|---:|---:|---:|---|
| [__init__.py](../../backend/db/__init__.py) | 0 | 1 | 0 | — |
| [add_markdown_path.py](../../backend/db/add_markdown_path.py) | 23 | 3 | 0 | — |
| [fix_passwords.py](../../backend/db/fix_passwords.py) | 43 | 3 | 2 | — |
| [seed.py](../../backend/db/seed.py) | 621 | 17 | 16 | — |
| [seed_activity_heat.py](../../backend/db/seed_activity_heat.py) | 92 | 3 | 1 | — |
| [seed_inc_user.py](../../backend/db/seed_inc_user.py) | 344 | 11 | 8 | — |
| [seed_incremental.py](../../backend/db/seed_incremental.py) | 1374 | 17 | 21 | — |
| [seed_library_other_faculties.py](../../backend/db/seed_library_other_faculties.py) | 314 | 4 | 6 | — |
| [seed_perf_documents.py](../../backend/db/seed_perf_documents.py) | 181 | 4 | 5 | — |
| [sync_group_schema.py](../../backend/db/sync_group_schema.py) | 50 | 2 | 0 | — |
| [sync_share_schema.py](../../backend/db/sync_share_schema.py) | 99 | 2 | 0 | — |

## backend/tests

| Tệp | Dòng | Nút | Cạnh gọi | Đích trong services và jobs |
|---|---:|---:|---:|---|
| [benchmark_accessed_within.py](../../backend/tests/benchmark_accessed_within.py) | 184 | 6 | 5 | — |
| [conftest.py](../../backend/tests/conftest.py) | 90 | 19 | 2 | — |
| [benchmark_document_stats.py](../../backend/tests/evaluation/benchmark_document_stats.py) | 71 | 3 | 1 | — |
| [corpus.py](../../backend/tests/evaluation/corpus.py) | 1539 | 6 | 0 | — |
| [generate_corpus.py](../../backend/tests/evaluation/generate_corpus.py) | 405 | 17 | 23 | — |
| [run_baseline.py](../../backend/tests/evaluation/run_baseline.py) | 937 | 33 | 30 | — |
| [run_hybrid_benchmark.py](../../backend/tests/evaluation/run_hybrid_benchmark.py) | 774 | 35 | 48 | — |
| [run_local_phase6_acceptance.py](../../backend/tests/evaluation/run_local_phase6_acceptance.py) | 70 | 3 | 8 | — |
| [test_hybrid_benchmark.py](../../backend/tests/evaluation/test_hybrid_benchmark.py) | 142 | 12 | 8 | — |
| [test_activity_sorting.py](../../backend/tests/test_activity_sorting.py) | 113 | 11 | 3 | — |
| [test_auth.py](../../backend/tests/test_auth.py) | 53 | 7 | 4 | — |
| [test_batch2_integrity_constraints.py](../../backend/tests/test_batch2_integrity_constraints.py) | 85 | 6 | 0 | — |
| [test_batch3_deployment_and_legacy_tracing.py](../../backend/tests/test_batch3_deployment_and_legacy_tracing.py) | 121 | 11 | 3 | — |
| [test_categories_tags.py](../../backend/tests/test_categories_tags.py) | 3 | 2 | 0 | — |
| [test_dashboard.py](../../backend/tests/test_dashboard.py) | 84 | 7 | 12 | — |
| [test_document_indexing.py](../../backend/tests/test_document_indexing.py) | 804 | 69 | 95 | — |
| [test_document_insights.py](../../backend/tests/test_document_insights.py) | 261 | 31 | 41 | — |
| [test_document_list_index_status_contract.py](../../backend/tests/test_document_list_index_status_contract.py) | 48 | 8 | 2 | — |
| [test_document_preview_and_summary.py](../../backend/tests/test_document_preview_and_summary.py) | 321 | 27 | 8 | — |
| [test_document_storage.py](../../backend/tests/test_document_storage.py) | 69 | 5 | 3 | — |
| [test_documents.py](../../backend/tests/test_documents.py) | 41 | 4 | 1 | — |
| [test_embedding_gateway.py](../../backend/tests/test_embedding_gateway.py) | 169 | 22 | 20 | — |
| [test_embedding_rate_limit.py](../../backend/tests/test_embedding_rate_limit.py) | 346 | 48 | 81 | — |
| [test_embedding_service.py](../../backend/tests/test_embedding_service.py) | 260 | 30 | 30 | — |
| [test_hybrid_search.py](../../backend/tests/test_hybrid_search.py) | 320 | 28 | 27 | — |
| [test_index_progress.py](../../backend/tests/test_index_progress.py) | 176 | 17 | 22 | — |
| [test_index_progress_integration.py](../../backend/tests/test_index_progress_integration.py) | 363 | 22 | 46 | — |
| [test_library_counts.py](../../backend/tests/test_library_counts.py) | 42 | 3 | 3 | — |
| [test_library_download_action_filter.py](../../backend/tests/test_library_download_action_filter.py) | 77 | 4 | 2 | — |
| [test_migration_clean_chain.py](../../backend/tests/test_migration_clean_chain.py) | 98 | 8 | 3 | — |
| [test_new_features.py](../../backend/tests/test_new_features.py) | 56 | 4 | 6 | — |
| [test_permission_normalization.py](../../backend/tests/test_permission_normalization.py) | 140 | 12 | 3 | — |
| [test_phase4_suggestions.py](../../backend/tests/test_phase4_suggestions.py) | 37 | 6 | 2 | — |
| [test_phase5_interest_counts.py](../../backend/tests/test_phase5_interest_counts.py) | 37 | 4 | 2 | — |
| [test_phase6_local_insights.py](../../backend/tests/test_phase6_local_insights.py) | 136 | 7 | 11 | — |
| [test_phase6_local_integration.py](../../backend/tests/test_phase6_local_integration.py) | 25 | 4 | 2 | — |
| [test_phase6_local_permissions.py](../../backend/tests/test_phase6_local_permissions.py) | 79 | 5 | 8 | — |
| [test_phase6_local_uploads.py](../../backend/tests/test_phase6_local_uploads.py) | 124 | 13 | 15 | — |
| [test_phase6a_contracts.py](../../backend/tests/test_phase6a_contracts.py) | 160 | 33 | 23 | — |
| [test_postgresql_activity.py](../../backend/tests/test_postgresql_activity.py) | 190 | 12 | 12 | — |
| [test_schema_sync_shares_and_community_stats.py](../../backend/tests/test_schema_sync_shares_and_community_stats.py) | 262 | 21 | 10 | — |
| [test_search.py](../../backend/tests/test_search.py) | 552 | 38 | 19 | — |
| [test_search_unaccent_integration.py](../../backend/tests/test_search_unaccent_integration.py) | 106 | 8 | 9 | — |
| [test_shares.py](../../backend/tests/test_shares.py) | 164 | 8 | 10 | — |
| [test_storage_dedup.py](../../backend/tests/test_storage_dedup.py) | 75 | 9 | 4 | — |
| [test_trash.py](../../backend/tests/test_trash.py) | 157 | 20 | 12 | — |
| [verify_phase2_endpoints.py](../../backend/tests/verify_phase2_endpoints.py) | 140 | 2 | 1 | — |

## Ngoài đồ thị Python

- [entrypoint.sh](../../backend/entrypoint.sh) chạy Alembic trước khi khởi động ứng dụng.
- [embed_documents_manual.sh](../../backend/scripts/embed_documents_manual.sh) chọn tác vụ theo SQL và in lệnh vận hành thủ công. Danh sách loại trừ ID riêng trong script không phải quy tắc của bảng.
- [rls_read_demo.sql](../../backend/tests/evaluation/rls_read_demo.sql) là thử nghiệm bảng tạm. Không xem đây là chính sách đã triển khai trên các bảng ứng dụng.
