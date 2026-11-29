#!/usr/bin/env bash
# Tạo danh sách lệnh embed THỦ CÔNG, mỗi dòng đúng 1 document.
# Không source file này. Chạy khối python bên dưới, rồi copy từng dòng output,
# cách nhau ~60s. Worker treo vẫn đang TẮT.

cd /Users/caotiendattx/Developer/Foundation-Project

# Trạng thái hiện tại (28/11): output đang RỖNG vì:
#   - 15 document từng liệt kê ở file cũ đều is_deleted=true -> worker bỏ qua.
#   - 978 document còn sống nhưng chưa có active run đều thiếu file nguồn
#     (959 failed/OSError, 19 failed/HTTPStatusError).

PYTHONPATH=backend .venv/bin/python - <<'PY'
import asyncio
from sqlalchemy import text
from app.core.database import AsyncSessionLocal

async def main():
    async with AsyncSessionLocal() as db:
        rows = (await db.execute(text("""
            SELECT r.document_id
            FROM document_index_runs r
            JOIN documents d ON d.id = r.document_id
            WHERE r.status IN ('pending','retry')
              AND r.next_attempt <= now()
              AND NOT d.is_deleted
              AND d.checksum = r.checksum
              AND r.document_id <> 1089  -- đang lỗi publish/IntegrityError, sửa riêng
            ORDER BY r.next_attempt, r.id
        """))).scalars().all()
        if not rows:
            print("# Không có document nào cần embed thủ công lúc này.")
        for doc_id in rows:
            print(f"PYTHONPATH=backend .venv/bin/python -u -m app.services.index_worker --once --document-id {doc_id}")

asyncio.run(main())
PY

# Sau khi mọi document cần thiết đã xong, mới bật worker treo cho upload mới:
# PYTHONPATH=backend .venv/bin/python -u -m app.services.index_worker
