# Phase 6D local insights benchmark

Fixture/test đã tạo tại `backend/tests/test_phase6_local_insights.py`; fixture chỉ tồn tại trong transaction và rollback sau mỗi test. Báo cáo metrics sẽ được ghi đè khi chạy với `PHASE6_LOCAL_DATABASE_URL`.

Phạm vi: 4 fact kỳ vọng (binary tree, primary key, OSI, Docker), các mode keyword/hybrid/semantic-only; kiểm tra tag suggestions có citation chunk và related loại current/checksum duplicate/deleted/nonmember.

Trạng thái môi trường agent: chưa chạy benchmark vì không có `pytest`/PostgreSQL client trong PATH. Không ghi ID, body, vector hay thông tin xác thực.
