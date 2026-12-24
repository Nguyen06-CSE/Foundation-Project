---
title: Phân chia xử lý giữa backend và PostgreSQL
sidebar_label: Backend và PostgreSQL
sidebar_position: 7
---

# Phân chia xử lý giữa backend và PostgreSQL

Một sinh viên mở một bài giảng rồi hỏi “Khóa ngoại là gì?”. Backend xác định sinh viên là ai, đọc tệp nếu cần và gọi dịch vụ tạo vector. PostgreSQL giới hạn tập tài liệu được đọc, so khớp các đoạn liên quan và cập nhật thống kê khi nhận nhật ký. Backend ghép câu trả lời với trích dẫn để người học kiểm tra lại.

Bài này giải thích ranh giới xử lý. Đọc tiếp [mã SQL và các ví dụ tính tay](./thong-ke-va-tuong-tac.md) và [cách đo, dữ liệu gốc và cách chạy lại](./thu-nghiem-thong-ke.md).

## 1. Cách quyết định đặt mã ở đâu

| Câu hỏi khi tiếp nhận chức năng | Quyết định trong thư viện | Lý do |
|---|---|---|
| Có đọc tệp, chờ mạng hoặc phụ thuộc dịch vụ khác? | Backend xử lý upload, download, OCR và gọi mô hình | Có thể thử lại hoặc đổi dịch vụ lưu trữ mà không giữ giao dịch mở trong lúc chờ. |
| Cùng một quy tắc phải đúng dù ghi từ API nào? | PostgreSQL kiểm soát khoảng chống trùng và cập nhật bộ đếm | Cả luồng chia sẻ và xem tài liệu đều đi qua bảng nhật ký. |
| Có phải chuyển nhiều dòng lên Python chỉ để cộng, đếm hoặc xếp hạng? | PostgreSQL nhóm, lọc và tính trên cả tập | Giảm số lần trao đổi và lượng dữ liệu phải nạp. |
| Kết quả đọc nhiều, tính tốn kém và được phép trễ? | Dùng `community_subject_stats` cho danh sách khoa và môn | Tiết kiệm phép tổng hợp ở mỗi lượt xem. Điểm và số lượng có thể cũ giữa hai lần làm mới. |
| Có phụ thuộc màn hình, định dạng hoặc mã lỗi? | Router FastAPI và schema Pydantic | Có thể đổi phản hồi HTTP mà không cần migration. |
| Ai khởi chạy công việc, ai chịu trách nhiệm dữ liệu? | APScheduler gọi hàm theo giờ. PostgreSQL giữ khóa và cập nhật dữ liệu. | Có thể chạy lại thủ công cùng một phép tính khi cần đối soát. |

**Phân biệt nơi viết với nơi thực thi.** Viết `select(func.count(...))` trong Python vẫn yêu cầu PostgreSQL đếm. Việc chuyển riêng dòng này vào hàm lưu trong DB chưa chắc tiết kiệm thời gian. Trong tác vụ thống kê, phần tốn kém là vòng lặp yêu cầu đọc từng tài liệu và các quan hệ kèm theo. Vì thế nhóm thử cả phương án SQL theo lô tại backend lẫn phương án lưu SQL trong DB.

## 2. Theo dấu một tài liệu từ lúc tải lên

Đường dẫn trong các bảng bên dưới được tính từ `backend/app/`. Hàm trong PostgreSQL được tạo bởi Alembic ở thư mục gốc.

| Bước | Hàm và nơi đọc mã | Tác dụng và kết quả quan sát được |
|---|---|---|
| 1. Nhận tệp | `routers/documents.py` → `upload_document`, `services/document_service.py` → `create_document_from_upload` | Kiểm tra đầu vào, liên hệ người dùng với tài liệu, tính mã kiểm tra và ghi thông tin tệp. `services/file_service.py` thực hiện thao tác với kho tệp. Cột `file_path` giúp truy cập nội dung gốc. |
| 2. Trích xuất | `_process_document_background` trong router và `services/file_processor.py` | `extract_text` đọc chữ. `_ocr_image` và `_ocr_pdf` nhận dạng chữ từ ảnh khi cần. `create_thumbnail` tạo ảnh xem trước, `generate_markdown` tạo bản văn bản có cấu trúc. Các thao tác phụ thuộc định dạng tệp và thư viện ngoài. |
| 3. Chuẩn bị tìm kiếm | `update_document_search_vector()` và `queue_document_index()` trong PostgreSQL | Hàm thứ nhất chuẩn hóa chữ để tìm từ khóa. Hàm thứ hai đưa tài liệu vào hàng chờ khi tạo mới hoặc khi nội dung nguồn thay đổi, đánh dấu lượt xử lý cũ đã lỗi thời. |
| 4. Nhận tác vụ | `services/index_worker.py` → `claim_run` | Chọn việc đến hạn bằng `FOR UPDATE SKIP LOCKED`. Worker thứ hai có thể lấy việc khác khi dòng đầu đã bị khóa. Backend đánh dấu người giữ việc và thời hạn giữ. |
| 5. Chia đoạn và tạo vector | `collect_and_store` gọi `chunking.collect`. `embed_pending_batches` gọi `embedding_gateway.embed_for_worker`. | Worker chia văn bản, xử lý từng lô và gọi mô hình bên ngoài. PostgreSQL giữ đoạn gốc, vị trí trích dẫn, vector và tiến độ. `publish_run` chỉ công bố kết quả phù hợp với phiên bản tài liệu. |
| 6. Tìm kiếm | `routers/search.py` → `full_text_search`, `services/search_service.py` và `services/evidence_search.py` | Chế độ từ khóa đi qua `SearchService.full_text_search`. Chế độ kết hợp hoặc có `match_fields` đi qua `evidence_search.search`. Khi người dùng chọn tìm theo nghĩa, `embed_for_search` tạo hoặc lấy lại vector truy vấn. |
| 7. Học tập và đọc tệp | `evidence_search.question`, `summary`, `chunks`, `routers/documents.py` → `get_document_file` | Chọn đoạn có căn cứ để trả lời, tóm tắt hoặc mở nguồn. Backend trả văn bản, trích dẫn hoặc nội dung tệp theo quyền. `log_activity` chuyển hoạt động cần ghi nhận đến PostgreSQL. |

Ví dụ, người học tìm “liên kết giữa hai bảng” trong tài liệu có đoạn “khóa ngoại tham chiếu khóa chính”. Khớp chữ có thể thiếu kết quả. Khi có vector tương thích, PostgreSQL tính khoảng cách cosine bằng `<=>`, ưu tiên khoảng cách nhỏ và lấy đoạn tốt nhất của mỗi tài liệu. Truy vấn kết hợp cộng điểm theo thứ hạng từng nguồn. Nếu dịch vụ tạo vector gặp lỗi, các nhánh từ khóa đã chọn vẫn có thể trả kết quả. Với chế độ chỉ tìm theo nghĩa, giao diện cần thông báo nhánh này không khả dụng.

**Hai bảng dùng chung** phục vụ các yêu cầu độc lập với tài liệu cụ thể. `embedding_query_cache` tra vector theo mã băm truy vấn và mô hình. `embedding_quota_windows` ghi hạn mức theo phạm vi dịch vụ và cửa sổ thời gian. Một truy vấn có thể tìm trên nhiều tài liệu, còn nhiều worker có thể dùng chung hạn mức. Gắn mỗi dòng với một `document_id` sẽ mô tả sai hai quan hệ đó.

## 3. Quyền đọc dùng chung và ngoại lệ

`get_current_user` trong `core/dependencies.py` gọi `decode_access_token` để nhận diện người dùng. API lấy ID từ danh tính đã xác thực. Đối với thống kê sở thích và tra cứu theo đoạn, SQL gọi `owned_or_group_documents(p_user_id)` trong chính câu lệnh đọc dữ liệu.

```sql
SELECT d.id, d.title
FROM owned_or_group_documents(42) AS d
WHERE NOT coalesce(d.is_public, false);
```

- `RETURNS SETOF documents` cho phép dùng kết quả như một bảng. Hàm loại tài liệu đã xóa, giữ tài liệu cá nhân của người đó và tài liệu của nhóm còn hoạt động mà họ sở hữu hoặc tham gia.
- `STABLE` cho phép đọc dữ liệu theo cùng ảnh chụp của câu lệnh. Lần gọi kế tiếp có thể trả khác khi tư cách thành viên thay đổi. `SECURITY INVOKER` sử dụng quyền PostgreSQL của bên gọi. [Tài liệu hàm PostgreSQL](https://www.postgresql.org/docs/18/sql-createfunction.html).
- `evidence_search._VISIBLE` bổ sung điều kiện loại tài liệu công khai như câu SQL trên. Hai truy vấn sở thích của `routers/stats.py` giữ phạm vi cũ, sau đó áp dụng điều kiện đã đọc và thẻ hợp lệ. Kho cộng đồng, tìm nhanh và quản trị khoa vẫn có quy tắc riêng.
- Hàm này hỗ trợ **lọc quyền đọc**. Một thành viên được xem vẫn cần kiểm tra quyền chỉnh sửa riêng. Tài khoản DB có quyền đọc trực tiếp bảng có thể bỏ qua hàm nếu tự viết truy vấn khác.

| Tình huống | Điều cần kiểm tra |
|---|---|
| An sở hữu tài liệu riêng, Bình biết ID tài liệu | An đọc được. Truy vấn đoạn của Bình trả về tập rỗng. |
| Bình có quyền xem tài liệu nhóm | Có thể đọc đoạn. Quyền xem chưa đủ để yêu cầu lập chỉ mục lại. |
| Bình bị xóa khỏi nhóm hoặc tài liệu bị xóa mềm | Truy vấn mới không được trả đoạn văn, kể cả khi đã có tóm tắt. |
| Tài liệu được công khai | Danh sách cộng đồng có thể hiển thị. Phạm vi bằng chứng cá nhân và nhóm loại tài liệu công khai. |

Kiểm thử nằm trong `backend/tests/test_postgresql_activity.py` và `backend/tests/test_phase6_local_permissions.py`.

## 4. Thử nghiệm phân quyền theo dòng (RLS)

Row-Level Security cho phép PostgreSQL áp điều kiện lọc khi một vai trò truy vấn bảng. Thử nghiệm `backend/tests/evaluation/rls_read_demo.sql` dùng bảng tạm chứa ba tài liệu và vai trò đọc riêng. Chạy bằng `psql` trên DB thử nghiệm được phép tạo vai trò.

```sh
psql "$PG_TEST_URL" -v ON_ERROR_STOP=1 -f backend/tests/evaluation/rls_read_demo.sql
```

```sql
CREATE POLICY owner_read ON demo_documents FOR SELECT
    USING (owner_id = nullif(current_setting('app.user_id', true), '')::integer);
```

`current_setting` lấy ID trong giao dịch. Nếu chưa gán hoặc chuỗi rỗng thì phép so sánh không cho phép đọc dòng nào. `set_config(..., true)` đặt giá trị tạm trong giao dịch. Kiểm thử xác nhận vai trò đọc thấy 0 dòng khi chưa có ID, thấy tài liệu 1 và 3 với ID 10 và chỉ thấy tài liệu 2 với ID 20. `ROLLBACK` thu hồi cả bảng và vai trò thử.

**Trạng thái bàn giao.** Ứng dụng dùng hàm lọc chung. Chính sách RLS chỉ được thử trên bảng tạm. Tài khoản sở hữu bảng và vai trò có `BYPASSRLS` có thể bỏ qua chính sách. Ngoài ra, tài khoản tự đặt được `app.user_id` chưa chứng minh được danh tính. [Cách PostgreSQL áp dụng RLS](https://www.postgresql.org/docs/18/ddl-rowsecurity.html).

Trước khi bật trên dữ liệu ứng dụng, cần tách vai trò API khỏi chủ bảng, truyền danh tính tin cậy theo giao dịch, xác minh không rò thông tin giữa hai lượt dùng chung kết nối, và thử cả đọc, ghi, xóa mềm, duyệt công khai, worker và tác vụ thống kê. Chính sách lọc theo chủ sở hữu trong ví dụ sẽ bỏ sót quyền nhóm nếu đưa nguyên mẫu này lên bảng thật.
