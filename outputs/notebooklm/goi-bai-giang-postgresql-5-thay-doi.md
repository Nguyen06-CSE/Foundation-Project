# Gói bài giảng NotebookLM
## Tối ưu PostgreSQL cho thư viện số: 5 thay đổi trong migration `d4e5f6a7b8c9`

> **Dành cho:** sinh viên năm 3 đang làm/bảo vệ đồ án cơ sở về thư viện số, cần hiểu sâu phần "đưa logic từ backend xuống PostgreSQL".
>
> **Cách dùng:** upload file này vào NotebookLM, dùng prompt ở mục 14 để tạo Audio Overview hoặc để NotebookLM dạy lại theo từng chặng. Tài liệu được viết để có thể nghe hiểu mà không cần mở code song song, nhưng vẫn giữ đủ SQL và số liệu để tra cứu.

---

## 0. Bản đồ nhanh

### 0.1. Năm thay đổi trong một câu

| # | Đối tượng được tách | Trước khi tách | Sau khi tách |
|---|---|---|---|
| 1 | Cột `download_logs.dedup_window` + ràng buộc `excl_activity_window` | Python tự `SELECT` kiểm tra rồi mới `INSERT`; hai request đồng thời cùng lọt | PostgreSQL dùng khoảng thời gian + GiST để từ chối hai khoảng giao nhau |
| 2 | Trigger `trg_document_activity` + hàm `apply_document_activity()` | Hai chỗ Python (`_do_log_activity`, `_record_share_log`) cùng sửa `document_stats` | Mỗi dòng `download_logs` được chèn vào thì trigger tự cộng bộ đếm |
| 3 | Hàm `refresh_document_stats(p_at)` | Vòng lặp Python N+1: 100 tài liệu = 601 câu SQL | Một câu SQL set-based, 1 round trip, có khóa và chống ghi đè |
| 4 | Hàm `owned_or_group_documents(p_user_id)` | Cùng một điều kiện "tài liệu cá nhân + tài liệu nhóm" bị chép ở 3 nơi | Một hàm SQL dùng chung, trả về tập tài liệu được đọc |
| 5 | Materialized view `community_subject_stats` + 2 endpoint khoa/môn | MV có sẵn nhưng không ai đọc; API tự aggregate mỗi request; công thức rating lệch | API đọc MV đã tính trước; công thức rating sửa theo trọng số phiếu |

### 0.2. Nếu chỉ có 5 phút

- **Trước:** logic thống kê nằm rải rác trong Python, vừa chậm (N+1) vừa có lỗi tranh chấp (hai request cùng ghi một lượt xem), vừa có hai công thức khác nhau.
- **Sau:** PostgreSQL giữ các quy tắc dữ liệu quan trọng: chống trùng, cộng bộ đếm, tính lại điểm, lọc quyền đọc cơ bản, tổng hợp khoa/môn.
- **Không phải "đưa tất cả xuống DB":** chỉ 5 nhóm đủ điều kiện; file I/O, gọi AI, phân trang động, quy trình nhiều bước vẫn ở Python.
- **Kết quả đo:** 100 tài liệu hoạt động, job cũ 218,6 ms (601 câu SQL) → hàm DB khoảng 8,3 ms; bản tích hợp 100 tài liệu khoảng 10 ms.
- **Bài học lớn:** phần thắng chính đến từ việc bỏ vòng lặp N+1, không phải từ việc "viết SQL trong DB" so với "viết SQL ở backend". Hàm DB thêm giá trị ở chỗ tập trung công thức và kiểm soát đồng thời.

---

## 1. Bối cảnh hệ thống

### 1.1. Kiến trúc

- **Backend:** FastAPI, SQLAlchemy 2.0 async, asyncpg.
- **CSDL:** PostgreSQL 15+ (chạy thử trên 18.7), có các extension `vector`, `unaccent`, `pg_trgm`, `btree_gist`.
- **Frontend:** React gọi API; không truy cập CSDL trực tiếp.
- **Tác vụ nền:** APScheduler chạy trong backend, gọi các job theo giờ.

### 1.2. Ba bảng trung tâm của bài giảng

| Bảng | Vai trò |
|---|---|
| `download_logs` | Nhật ký sự kiện: ai, xem/tải/lưu/chia sẻ tài liệu nào, lúc nào, trong ngữ cảnh nào. Đây là **nguồn sự thật** (source of truth). |
| `document_stats` | Bảng tổng hợp 1:1 với tài liệu: `view_count`, `download_count`, `save_count`, `share_count`, `unique_viewers`, `trending_score`, `last_activity_at`. Đây là **bản đọc nhanh** cho UI. |
| `community_subject_stats` | Materialized view tổng hợp theo môn: số tài liệu công khai, tổng lượt tải, điểm rating trung bình. Dùng cho danh sách khoa/môn. |

### 1.3. Một lượt xem đi qua hệ thống như thế nào?

```text
Người dùng mở tài liệu
        │
        ▼
API kiểm tra đăng nhập + quyền đọc
        │
        ▼
log_activity(...)  ──►  download_logs  ──►  trigger cộng document_stats
        │                                      │
        │                                      └─► UI thấy bộ đếm tăng gần như ngay
        │
        └─► mỗi giờ: refresh_document_stats() tính lại chính xác từ toàn bộ lịch sử
```

### 1.4. Ba bài toán lớn

1. **Đúng đắn khi có đồng thời:** hai request cùng lúc có thể cùng thấy "chưa có log" và cùng ghi; hai giao dịch cùng đọc `view_count = 10` rồi cùng ghi `11`.
2. **Hiệu năng:** job thống kê cũ đọc từng tài liệu, mỗi tài liệu kéo theo nhiều quan hệ → số câu SQL tăng tuyến tính.
3. **Nhất quán công thức:** cùng một quy tắc (điều kiện đọc, cách tính rating, cách đếm share) bị chép ở nhiều nơi, sửa một nơi quên nơi khác.

Ba bài toán này là lý do chính để đưa một phần logic xuống PostgreSQL.

---

## 2. Khung quyết định: tách cái gì lên DB?

### 2.1. Tiêu chí

Một logic chỉ nên chuyển thành function/trigger/view khi hội đủ phần lớn các tiêu chí sau:

| Tiêu chí | Câu hỏi kiểm tra | Vì sao quan trọng |
|---|---|---|
| **Đúng đắn** | Quy tắc có thể sai khi có đồng thời hoặc khi có nhiều đường ghi không? | DB là nơi cuối cùng mọi đường ghi đều đi qua; ràng buộc ở đây không bị "quên" như code Python. |
| **Hiệu năng** | Có phải kéo nhiều dòng lên Python chỉ để cộng, đếm, nhóm, xếp hạng? | PostgreSQL làm set-based tốt hơn vòng lặp round-trip. |
| **Tái sử dụng** | Cùng một quy tắc có đang bị chép ở ≥ 2 nơi? | Một định nghĩa giảm drift (lệch dần) giữa các endpoint. |
| **Tự chứa** | Logic có cần đọc file, gọi mạng, gọi LLM, chờ người dùng không? | Nếu có, để ở backend; DB không nên giữ transaction mở trong lúc chờ I/O. |
| **Kiểm chứng được** | Có thể test trên DB tạm, có migration tiến/lùi, có số liệu trước/sau? | Đồ án cần chứng minh, không chỉ nói "nhanh hơn". |
| **Rủi ro chấp nhận được** | Có làm đổi hợp đồng API không? Có khóa bảng lâu không? Có thể rollback không? | Migration trên DB thật là thao tác nguy hiểm; ưu tiên thay đổi nhỏ, rõ, lùi được. |

### 2.2. Vì sao đúng 5 nhóm này?

Năm nhóm không phải chọn ngẫu nhiên. Chúng tạo thành một **lát cắt dọc** (vertical slice) quanh hoạt động của tài liệu:

```text
download_logs ──► trigger ──► document_stats
      │                           ▲
      │                           │
      └──► refresh_document_stats ┘
      │
      ├──► owned_or_group_documents ──► stats + evidence search
      │
      └──► community_subject_stats ──► danh sách khoa/môn
```

Vì cùng dùng chung vài bảng, chúng có thể được:

- gói trong **một migration** duy nhất;
- kiểm chứng bằng **một bộ test tích hợp**;
- đo bằng **một bộ benchmark**;
- kể trong **một câu chuyện mạch lạc** khi bảo vệ.

Đây là lý do vì sao không tách thêm những thứ nằm ngoài lát cắt này, dù chúng cũng "có vẻ" là ứng viên.

### 2.3. Bảng quyết định đầy đủ

| Ứng viên | Vấn đề | Nếu tách lên DB | Rủi ro | Quyết định |
|---|---|---|---|---|
| `refresh_document_stats` | N+1, 601 câu SQL cho 100 tài liệu | Một hàm set-based, có khóa | SQL khó bảo trì hơn Python | **Chọn** |
| `_do_log_activity` (chống trùng) | Check-then-insert bị race | Exclusion constraint trên khoảng thời gian | Cần `btree_gist`, index GiST | **Chọn** |
| `_do_log_activity` + `_record_share_log` (cập nhật stats) | Hai đường ghi, lost update, công thức lệch | Một trigger duy nhất | Trigger ẩn, khó debug | **Chọn** |
| `_VISIBLE` trong `evidence_search` | Điều kiện đọc bị chép | Hàm `owned_or_group_documents` | Không phải RLS, chỉ là lớp lọc ứng dụng | **Chọn** |
| CTE `visible` trong `stats.py` (2 chỗ) | Chép cùng điều kiện | Dùng lại hàm trên | Cần kiểm tra quyền execute | **Chọn** |
| `community_subject_stats` + 2 endpoint khoa/môn | MV không ai đọc; API aggregate mỗi request; rating lệch | Đọc MV, sửa công thức | MV trễ 1 giờ, refresh tốn tài nguyên | **Chọn** |
| `list_received_shares` | Phân trang trước khi lọc tài liệu đã xóa → thiếu kết quả | Có thể viết view, nhưng phải đổi thứ tự query và test pagination | Đổi hành vi API, dễ vỡ hợp đồng | **Hoãn** — sửa ở tầng query/API trước |
| `list_pending_shares`, `list_sent_shares` | Ghi dữ liệu trong GET (side effect) | Trigger/job có thể xử lý | Đây là vấn đề thiết kế API, không phải SQL | **Hoãn** — tách endpoint/job |
| `get_dashboard_summary` | 4 câu SQL phức tạp, nhiều bộ lọc | MV hoặc function | Tần suất thấp, yêu cầu real-time chưa rõ | **Hoãn** — đo trước |
| `query_documents` | Filter/sort động, nhiều tổ hợp | Function khó linh hoạt | Mất khả năng compose của SQLAlchemy | **Không chọn** |
| `approve_submission` / `reject_submission` | Nhiều bước: đổi trạng thái, publish, thông báo | Chỉ có thể đưa một phần nhỏ vào DB | Orchestration thuộc service | **Không chọn** |
| `accept_share` / `_copy_doc_to_user` / clone | Copy file + transaction + quyền | Không thể đưa file I/O vào DB | DB không đọc/ghi file | **Không chọn** |
| `get_folders_with_stats`, `list_groups`, `list_tags_with_stats` | Aggregate nhỏ | View/function nhỏ | Lợi ích thấp, thêm bề mặt bảo trì | **Hoãn** |
| `get_document`, `get_group_document` | CRUD + kiểm tra quyền đơn giản | Function | Không đáng đổi độ phức tạp | **Không chọn** |
| `remind_due_todos` | Quét todo, tạo notification | Job Python | Cần gửi thông báo, không phải SQL thuần | **Không chọn** |
| Evidence search fusion | Xếp hạng, trộn nhiều nguồn, phụ thuộc embedding | Giữ ở service | Cần thay đổi thuật toán linh hoạt | **Không chọn** |
| `retry_index` | Kiểm tra quyền + đánh dấu job | Orchestration | Không phải bài toán set-based | **Không chọn** |
| RLS (Row-Level Security) | Cách ly dữ liệu ở tầng bảng | Chính sách DB | Cần tách role, truyền identity, test toàn bộ đường đọc/ghi | **Hoãn** — chỉ demo |
| File I/O, upload/download, OCR, gọi LLM | Tác vụ ngoài DB | Không | Transaction dài, dễ timeout | **Không bao giờ** |
| Auth/JWT, format response, Pydantic | Tầng ứng dụng | Không | Không phải dữ liệu | **Không bao giờ** |
| Xây filter/sort động | Tùy màn hình, tùy tham số | Không | SQL động khó test, dễ injection | **Không bao giờ** |

### 2.4. Câu thần chú

> **DB giữ luật dữ liệu. Python giữ luật ứng dụng.**
>
> Luật dữ liệu: "một người không được tính hai lượt xem trong 30 phút", "tổng điểm phải bằng công thức", "chỉ chủ sở hữu hoặc thành viên nhóm được đọc".
>
> Luật ứng dụng: "trả JSON gì", "file nằm ở đâu", "gọi model nào", "thứ tự các bước trong quy trình duyệt".

---

## 3. Thay đổi 1 — Chống trùng lượt xem bằng khoảng thời gian

### 3.1. Trước khi tách: kiểm tra rồi mới ghi

Đoạn cũ trong `backend/app/services/document_service.py`:

```python
if deduplicate_window_minutes > 0:
    cutoff = datetime.now(UTC) - timedelta(minutes=deduplicate_window_minutes)
    existing = await session.execute(
        select(DownloadLog.id)
        .where(
            DownloadLog.document_id == document_id,
            DownloadLog.user_id == user_id,
            DownloadLog.action == action,
            DownloadLog.created_at > cutoff,
        )
        .limit(1)
    )
    if existing.scalar_one_or_none() is not None:
        return

session.add(DownloadLog(
    document_id=document_id,
    user_id=user_id,
    action=action,
    workspace_context=workspace_context,
    workspace_id=workspace_id,
    extra_data=extra_data or {},
))
```

### 3.2. Vấn đề: khe hở giữa `SELECT` và `INSERT`

Đây là mẫu **check-then-act** kinh điển. Hai request có thể cùng chạy theo thứ tự:

| Thời điểm | Request A | Request B | Điều DB thấy |
|---|---|---|---|
| 10:00.000 | `SELECT` → không có log | | 0 dòng |
| 10:00.005 | | `SELECT` → không có log | 0 dòng |
| 10:00.010 | `INSERT` | | 1 dòng |
| 10:00.020 | | `INSERT` | **2 dòng** |

Kết quả: người dùng bấm mở tài liệu hai lần (hoặc hai tab) trong cùng một khoảnh khắc, hệ thống cộng hai lượt xem dù quy tắc là "30 phút chỉ tính một lần".

Các vấn đề phụ:

- Không có ràng buộc nào ở DB; bất kỳ script nào ghi thẳng vào `download_logs` cũng có thể tạo bản ghi trùng.
- Các dòng cũ (trước khi có cơ chế) không có thông tin khoảng thời gian, nên chỉ kiểm tra lịch sử mới bắt được.
- Logic chống trùng nằm trong Python, mỗi luồng phải nhớ gọi đúng tham số.

### 3.3. Câu hỏi thiết kế

> Làm sao để **chính PostgreSQL** từ chối hai bản ghi được xem là trùng, kể cả khi hai transaction chạy đồng thời, mà không cần khóa toàn bảng?

Câu trả lời: biểu diễn "30 phút chống trùng" thành một **khoảng thời gian** (`tstzrange`) và dùng **ràng buộc loại trừ** (exclusion constraint) để cấm hai khoảng giao nhau trên cùng bộ khóa `(document_id, user_id, action)`.

### 3.4. SQL sau khi tách

```sql
CREATE EXTENSION IF NOT EXISTS btree_gist;

ALTER TABLE download_logs ADD COLUMN dedup_window tstzrange;

ALTER TABLE download_logs ADD CONSTRAINT excl_activity_window
EXCLUDE USING gist (
    document_id WITH =,
    user_id     WITH =,
    action      WITH =,
    dedup_window WITH &&
)
WHERE (dedup_window IS NOT NULL);
```

### 3.5. Giải thích từng mệnh đề

| Thành phần | Ý nghĩa |
|---|---|
| `tstzrange` | Kiểu "khoảng thời gian có múi giờ", lưu hai đầu `[start, stop)`. |
| `[start, stop)` | Đầu được tính, cuối không tính. `[10:00, 10:30)` cộng với `[10:30, 11:00)` là **không** giao nhau. |
| `btree_gist` | Cho phép dùng phép `=` trên cột số/chuỗi bên trong chỉ mục GiST. Không có extension này, `EXCLUDE USING gist` với `document_id` kiểu integer sẽ báo lỗi. |
| `EXCLUDE USING gist` | Ràng buộc "không được tồn tại hai dòng thỏa điều kiện này". |
| `document_id WITH =` | Hai dòng phải cùng tài liệu. |
| `user_id WITH =` | Cùng người dùng. |
| `action WITH =` | Cùng hành động (xem, tải, lưu...). |
| `dedup_window WITH &&` | Hai khoảng thời gian **giao nhau** thì bị coi là trùng. |
| `WHERE (dedup_window IS NOT NULL)` | Ràng buộc chỉ áp dụng cho dòng có khoảng. Dòng window = 0 có `NULL` nên không bị chặn. |

Cơ chế "một trong hai thắng" đến từ chính PostgreSQL: khi hai transaction cùng chèn khoảng giao nhau, một transaction sẽ chờ; sau khi transaction đầu commit, transaction sau thấy xung đột và bị từ chối (hoặc `ON CONFLICT DO NOTHING` bỏ qua). Không cần khóa bảng, không cần Redis.

### 3.6. Luồng ghi mới

```text
_do_log_activity(window=30)
        │
        ├─ 1. Pre-check lịch sử (để bắt dòng cũ không có dedup_window)
        │      Nếu đã có log trong 30 phút → return
        │
        ├─ 2. INSERT download_logs
        │      dedup_window = [now, now + 30 phút)
        │      ON CONFLICT ON CONSTRAINT excl_activity_window DO NOTHING
        │
        ├─ 3. Nếu INSERT thật sự xảy ra → trigger cộng document_stats
        │
        └─ 4. Commit
```

Mã hiện tại:

```python
if deduplicate_window_minutes > 0:
    now = datetime.now(UTC)
    duration = timedelta(minutes=deduplicate_window_minutes)

    recent = await session.scalar(
        select(DownloadLog.id).where(
            DownloadLog.document_id == document_id,
            DownloadLog.user_id == user_id,
            DownloadLog.action == action,
            DownloadLog.created_at > now - duration,
        ).limit(1)
    )
    if recent is not None:
        return

    await session.execute(
        insert(DownloadLog)
        .values(**values, created_at=now, dedup_window=Range(now, now + duration))
        .on_conflict_do_nothing(constraint="excl_activity_window")
    )
else:
    session.add(DownloadLog(**values))
```

### 3.7. Ví dụ số

Giả sử người dùng mở tài liệu lúc 10:00, rồi mở lại:

| Lần mở | Khoảng được ghi | Kết quả | Lý do |
|---|---|---|---|
| 10:00 | `[10:00, 10:30)` | Nhận | Chưa có gì. |
| 10:15 | `[10:15, 10:45)` | Từ chối | Giao với khoảng 10:00. |
| 10:30 | `[10:30, 11:00)` | Nhận | Chỉ **tiếp giáp** khoảng đầu, không giao. |
| 10:30 (đồng thời) | Hai transaction cùng `[10:30, 11:00)` | Một nhận, một bỏ qua | Transaction thứ hai chờ rồi thấy xung đột. |

Với luồng không chống trùng (`window = 0`):

| Lần mở | `dedup_window` | Kết quả |
|---|---|---|
| 10:00 | `NULL` | Nhận |
| 10:00 | `NULL` | Nhận (không có ràng buộc) |

Đây là lý do phải nói rõ: **không phải mọi màn hình đều chống trùng 30 phút**. Chỉ luồng học liệu cộng đồng và xem nội dung tệp mới truyền window = 30; kho cá nhân, nhóm, tải tệp truyền 0.

### 3.8. Ưu điểm

- **Đúng khi đồng thời:** ràng buộc DB là trọng tài cuối cùng, không phụ thuộc thời điểm `SELECT`.
- **Khai báo, không phải mẹo:** quy tắc nằm trong schema; ai đọc migration cũng hiểu.
- **Áp dụng cho mọi writer:** API, script seed, job tương lai đều đi qua cùng ràng buộc.
- **Không khóa toàn bảng:** chỉ các dòng có cùng khóa mới cạnh tranh; GiST index hỗ trợ.
- **Tương thích ngược:** dòng cũ không có `dedup_window` vẫn tồn tại; pre-check Python bắt chúng.

### 3.9. Nhược điểm / giá phải trả

- **Cần `btree_gist`:** một số môi trường managed DB không cho `CREATE EXTENSION`; phải xin quyền hoặc dùng cách khác.
- **Thêm index GiST:** tốn dung lượng và chi phí ghi; với bảng log lớn, cần theo dõi.
- **Chỉ bảo vệ dòng có khoảng:** request window = 0 vẫn có thể tạo bản ghi trùng với request window = 30 nếu đến cùng lúc. Đây là giới hạn có chủ đích, không phải bug.
- **NULL user_id:** PostgreSQL coi các giá trị `NULL` là không xác định trong ràng buộc loại trừ; log khách vãng lai (`user_id = NULL`) có thể không được chống trùng. Nếu cần, phải chuẩn hóa hoặc cấm guest.
- **Pre-check vẫn còn:** vì dữ liệu cũ; tốn thêm một câu `SELECT` cho mỗi lần ghi có bảo vệ.
- **Migration có khóa:** thêm cột và xây index/constraint trên bảng lớn cần cửa sổ bảo trì.
- **Không sửa dữ liệu cũ:** constraint chỉ áp dụng cho dòng mới; muốn dọn dữ liệu trùng cũ phải làm migration riêng.

### 3.10. Kiểm thử chứng minh

`backend/tests/test_postgresql_activity.py`:

- `test_guarded_and_unrestricted_views`: ghi các cửa sổ 30, 30, 0, 0 phút → `view_count = 3` (một lượt 30 phút đầu, hai lượt window = 0), và chỉ có **một** dòng có `dedup_window`.
- `test_overlap_boundary_and_concurrent_refresh`: dùng hai kết nối thật:
  - transaction thứ hai **chờ** transaction thứ nhất (kiểm tra bằng `pg_blocking_pids`);
  - khoảng bắt đầu cùng 10:00 → một dòng;
  - bắt đầu 10:15 → bị từ chối;
  - bắt đầu 10:30 → được nhận.

### 3.11. Câu hỏi hội đồng thường gặp

**Hỏi: Sao không dùng unique index cho nhanh?**
Đáp: Unique index chỉ so sánh **bằng nhau**. Bài toán là "hai khoảng thời gian có giao nhau không", không phải "hai giá trị bằng nhau". Cần exclusion constraint với toán tử `&&`.

**Hỏi: Sao không dùng Redis để chống trùng?**
Đáp: Redis có thể làm lớp cache tốc độ cao, nhưng không thể đảm bảo tính nguyên tử với việc ghi log vào PostgreSQL. DB constraint là "hàng rào cuối" cho mọi writer. Nếu dùng Redis, vẫn nên giữ ràng buộc DB để chống mất đồng bộ.

**Hỏi: Hai request cùng lúc có bị chặn lâu không?**
Đáp: Chỉ request thứ hai **cùng khóa** phải chờ transaction đầu; nếu transaction đầu commit nhanh, thời gian chờ rất ngắn. Các tài liệu/người dùng khác không bị ảnh hưởng.

**Hỏi: Vì sao vẫn giữ pre-check trong Python?**
Đáp: Để bắt các dòng cũ chưa có `dedup_window` (dữ liệu trước migration) và các trường hợp không đi qua ràng buộc. Nó là lớp bổ sung, không thay thế ràng buộc.

---

## 4. Thay đổi 2 — Trigger cập nhật thống kê tức thời

### 4.1. Trước khi tách: hai nơi cùng sửa `document_stats`

**Đường 1 — `_do_log_activity` (xem, tải, lưu):**

```python
now_utc = datetime.now(UTC)
is_view = action in (ActivityAction.VIEWED, "view")
is_download = action in (ActivityAction.DOWNLOADED, "download")
is_save = action == ActivityAction.SAVED
is_share = action in (ActivityAction.SHARED, ActivityAction.CONTRIBUTED)

stats = await session.get(DocumentStats, document_id)
if not stats:
    stats = DocumentStats(
        document_id=document_id,
        view_count=1 if is_view else 0,
        download_count=1 if is_download else 0,
        save_count=1 if is_save else 0,
        share_count=1 if is_share else 0,
        unique_viewers=1 if is_view else 0,
        trending_score=1.0 if is_view else (3.0 if is_download else (5.0 if is_save else 2.0)),
        last_activity_at=now_utc,
        updated_at=now_utc,
    )
    session.add(stats)
else:
    if is_view:
        stats.view_count += 1
    elif is_download:
        stats.download_count += 1
    elif is_save:
        stats.save_count += 1
    elif is_share:
        stats.share_count += 1
    stats.last_activity_at = now_utc
    bump = 1.0 if is_view else (3.0 if is_download else (5.0 if is_save else 2.0))
    stats.trending_score = (stats.trending_score or 0.0) + bump
    stats.updated_at = now_utc
```

**Đường 2 — `_record_share_log` (chia sẻ):**

```python
db.add(DownloadLog(...))

now_utc = datetime.now(timezone.utc)
is_share = action == ActivityAction.SHARED

stats_stmt = (
    pg_insert(DocumentStats)
    .values(
        document_id=document_id,
        view_count=0,
        download_count=0,
        save_count=0,
        share_count=1 if is_share else 0,
        unique_viewers=0,
        trending_score=2.0,
        last_activity_at=now_utc,
        updated_at=now_utc,
    )
    .on_conflict_do_update(
        index_elements=[DocumentStats.document_id],
        set_={
            "share_count": DocumentStats.share_count + (1 if is_share else 0),
            "trending_score": func.coalesce(DocumentStats.trending_score, 0.0) + 2.0,
            "last_activity_at": now_utc,
            "updated_at": now_utc,
        },
    )
)
await db.execute(stats_stmt)
```

### 4.2. Vấn đề

**(a) Lost update ở đường xem.**

Hai transaction cùng đọc `view_count = 10`:

```text
T1: SELECT stats → view_count = 10
T2: SELECT stats → view_count = 10
T1: UPDATE stats SET view_count = 11
T2: UPDATE stats SET view_count = 11   ← đáng lẽ phải là 12
```

Cả hai đều "đọc rồi cộng trong Python", nên một lượt bị mất. PostgreSQL có khóa dòng khi UPDATE, nhưng giá trị `11` đã được tính từ trước; khóa không giúp tính lại.

**(b) Hai đường ghi, hai cách làm.**

- Đường xem: đọc-sửa-ghi, có thể mất lượt.
- Đường chia sẻ: `INSERT ... ON CONFLICT DO UPDATE`, atomic hơn.
- Hai đoạn code phải được sửa đồng bộ mỗi khi thêm hành động mới.

**(c) Công thức không nhất quán.**

- `_do_log_activity` tính `is_share = action in (SHARED, CONTRIBUTED)`.
- `_record_share_log` tính `is_share = action == SHARED`.
- Scheduler cũ chỉ đếm `SHARED`, không đếm `CONTRIBUTED`.

Hệ quả: một đóng góp có thể được cộng vào `share_count` lúc ghi, rồi bị **giảm** khi job tính lại; hoặc ngược lại. Đây là lỗi dữ liệu tinh vi, rất khó thấy nếu chỉ nhìn một hàm.

**(d) Không có "một nguồn sự thật".**

Bất kỳ script nào ghi `download_logs` (seed, backfill, job) đều phải nhớ cập nhật `document_stats`. Nếu quên, bộ đếm lệch.

### 4.3. Ý tưởng

> Mỗi dòng `download_logs` được chèn vào là một sự kiện. Hãy để PostgreSQL tự cộng sự kiện đó vào `document_stats` bằng trigger, thay vì bắt từng đoạn Python nhớ làm.

### 4.4. SQL sau khi tách

**Hàm trigger:**

```sql
CREATE FUNCTION apply_document_activity() RETURNS trigger LANGUAGE plpgsql AS $$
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
                    WHEN action = 'DOCUMENT_SAVED' THEN 5
                    ELSE 2 END),
           max(created_at), now()
    FROM new_activity
    GROUP BY document_id
    ORDER BY document_id
    ON CONFLICT (document_id) DO UPDATE SET
        view_count      = ds.view_count      + excluded.view_count,
        download_count  = ds.download_count  + excluded.download_count,
        save_count      = ds.save_count      + excluded.save_count,
        share_count     = ds.share_count     + excluded.share_count,
        trending_score  = ds.trending_score  + excluded.trending_score,
        last_activity_at = greatest(ds.last_activity_at, excluded.last_activity_at),
        updated_at      = now();
    RETURN NULL;
END $$
```

**Trigger:**

```sql
CREATE TRIGGER trg_document_activity
AFTER INSERT ON download_logs
REFERENCING NEW TABLE AS new_activity
FOR EACH STATEMENT
EXECUTE FUNCTION apply_document_activity();
```

### 4.5. Giải thích từng phần

| Thành phần | Ý nghĩa |
|---|---|
| `AFTER INSERT` | Chạy sau khi dòng đã được chèn; nếu trigger lỗi, cả transaction bị hủy. |
| `REFERENCING NEW TABLE AS new_activity` | Cho trigger thấy **toàn bộ các dòng vừa chèn** trong một câu lệnh, như một bảng tạm. |
| `FOR EACH STATEMENT` | Gọi hàm **một lần cho cả lô**, không phải từng dòng. Chèn 100 log = 1 lần tính. |
| `GROUP BY document_id` | Nếu lô có nhiều tài liệu, mỗi tài liệu được tổng hợp riêng. |
| `FILTER (WHERE ...)` | Đếm có điều kiện, gọn hơn `SUM(CASE WHEN ...)`. |
| `ON CONFLICT (document_id) DO UPDATE` | Nếu tài liệu đã có dòng stats thì cộng dồn; nếu chưa thì tạo mới. |
| `ds` | Alias của dòng **đang có** trong `document_stats`. |
| `excluded` | Dòng **đề xuất** từ lô mới. |
| `greatest(...)` | Giữ mốc hoạt động lớn hơn; PostgreSQL bỏ qua `NULL` khi so sánh. |
| `RETURN NULL` | Trigger statement-level không dùng giá trị trả về. |

### 4.6. Luồng mới

```text
API xem tài liệu
      │
      ▼
_do_log_activity / _record_share_log
      │  chỉ thêm một dòng DownloadLog
      ▼
INSERT download_logs
      │
      ▼
trg_document_activity (một lần cho cả lô)
      │
      ▼
apply_document_activity()
      │  cộng view/download/save/share + điểm tạm
      ▼
document_stats
```

### 4.7. Ví dụ số

Một lô có 5 sự kiện:

| Sự kiện | `view_count` | `download_count` | `save_count` | `share_count` | Điểm cộng |
|---|---:|---:|---:|---:|---:|
| 2 × `DOCUMENT_VIEWED` | +2 | 0 | 0 | 0 | +2 |
| 1 × `DOCUMENT_DOWNLOADED` | 0 | +1 | 0 | 0 | +3 |
| 1 × `DOCUMENT_SAVED` | 0 | 0 | +1 | 0 | +5 |
| 1 × `DOCUMENT_CONTRIBUTED` | 0 | 0 | 0 | +1 | +2 |
| **Tổng** | **2** | **1** | **1** | **1** | **12** |

Sau đó ghi thêm một `DOCUMENT_SHARED`:

- `share_count` thành 2.
- `trending_score` thành 14.
- Đây là điểm **tạm thời**; job refresh hằng giờ sẽ thay bằng công thức đầy đủ.

Kiểm thử `test_batch_and_refresh` xác nhận đúng chuỗi `(2, 1, 1, 1, 1, 12)` và sau khi thêm share là `(2, 1, 1, 2, 1, 14)`.

### 4.8. Ưu điểm

- **Một nguồn sự thật:** mọi đường ghi đều đi qua `download_logs`; trigger lo phần cộng.
- **Atomic:** trigger chạy trong cùng transaction với INSERT; nếu INSERT thành công thì stats cũng thành công.
- **Không lost update:** `ON CONFLICT DO UPDATE` cộng trên giá trị hiện tại của dòng, không đọc-sửa-ghi trong Python.
- **Hiệu quả cho lô:** statement-level trigger xử lý cả lô một lần.
- **Nhất quán:** `SHARED` và `CONTRIBUTED` được đếm giống nhau ở trigger và job refresh.
- **Áp dụng cho mọi writer:** seed, script, job đều được cập nhật đúng.

### 4.9. Nhược điểm / giá phải trả

- **Logic ẩn trong DB:** người đọc code Python không thấy việc cộng stats; phải biết tìm migration/trigger.
- **Khó debug hơn:** lỗi trigger làm hỏng transaction; log lỗi nằm ở DB, không phải traceback Python.
- **`unique_viewers` không chính xác tức thời:** khi đã có dòng stats, trigger không biết user trong lô mới đã từng xem chưa, nên không cộng. Số đúng chỉ có sau job refresh.
- **Bulk insert bị ảnh hưởng:** seed/backfill phải tính đến trigger; nếu muốn nạp số liệu minh họa, phải ghi đè sau khi trigger chạy (như `seed_activity_heat.py` đã sửa).
- **Deploy phải dừng writer cũ:** nếu backend cũ vẫn chạy và tự cộng stats trong khi trigger mới cũng cộng, sẽ **double count**.
- **Không xử lý UPDATE/DELETE:** sửa hoặc xóa log thủ công không tự trừ stats; phải chạy refresh cho tài liệu bị ảnh hưởng.
- **Phụ thuộc PostgreSQL:** transition table, PL/pgSQL, `FILTER` không portable sang MySQL/SQLite.

### 4.10. Kiểm thử chứng minh

- `test_batch_and_refresh`: một lệnh chèn nhiều dòng; trigger cộng đúng; ghi share không cộng hai lần; xóa stats rồi refresh tạo lại đúng; chạy refresh hai lần cho cùng kết quả.
- `test_guarded_and_unrestricted_views`: trigger chỉ cộng khi INSERT thật sự xảy ra; dòng bị `ON CONFLICT DO NOTHING` không cộng.
- `test_overlap_boundary_and_concurrent_refresh`: trong lúc refresh, một lượt xem mới được chèn; refresh không ghi đè làm mất lượt đó.

### 4.11. Câu hỏi hội đồng thường gặp

**Hỏi: Trigger có làm chậm INSERT không?**
Đáp: Trigger statement-level chỉ chạy một lần cho cả lô, không phải từng dòng. Chi phí chính là một lần upsert vào `document_stats` cho mỗi tài liệu trong lô. Với luồng một lượt xem, đó là một phép ghi thêm — đổi lại là bộ đếm luôn đúng và không cần code Python.

**Hỏi: Vì sao không cộng `unique_viewers` trong trigger?**
Đáp: Khi đã có dòng stats, muốn biết một user trong lô mới có phải người xem mới hay không phải tra lịch sử hoặc dùng bảng phụ. Việc đó đắt và phức tạp hơn nhiều so với tính lại mỗi giờ. Vì vậy `unique_viewers` được xem là chỉ số "đối soát theo giờ", không phải real-time.

**Hỏi: Nếu trigger lỗi thì sao?**
Đáp: INSERT vào `download_logs` bị hủy theo transaction. API có thể đã trả thành công trước đó (nếu ghi log chạy nền), nên cần log lỗi và giám sát. Đây là đánh đổi của việc đặt logic trong DB: lỗi không im lặng, nhưng khó thấy hơn ở Python.

**Hỏi: Vì sao không dùng trigger cho cả UPDATE/DELETE?**
Đáp: Nhu cầu hiện tại chỉ là "sự kiện mới". Sửa/xóa log là thao tác hiếm, thường để đối soát thủ công; nếu thêm trigger UPDATE/DELETE sẽ phức tạp và dễ sai. Cách an toàn hơn là chạy lại `refresh_document_stats` cho tài liệu bị ảnh hưởng.

---

## 5. Thay đổi 3 — Hàm `refresh_document_stats` thay vòng lặp N+1

### 5.1. Trước khi tách: vòng lặp Python

Toàn bộ hàm cũ trong `backend/app/jobs/scheduler.py`:

```python
async def refresh_document_stats() -> None:
    """
    Chạy mỗi giờ: tính lại view_count, download_count, save_count,
    share_count, unique_viewers, trending_score cho tất cả document
    có activity trong 48h gần nhất (để không scan toàn bảng).
    """
    async with AsyncSessionLocal() as db:
        now_utc = datetime.now(timezone.utc)
        cutoff = now_utc - timedelta(hours=48)
        result = await db.execute(
            select(DownloadLog.document_id)
            .where(DownloadLog.created_at > cutoff)
            .distinct()
        )
        doc_ids = [row[0] for row in result.all()]

        for doc_id in doc_ids:
            counts = await db.execute(
                select(
                    func.count().filter(DownloadLog.action == ActivityAction.VIEWED).label("views"),
                    func.count().filter(DownloadLog.action == ActivityAction.DOWNLOADED).label("downloads"),
                    func.count().filter(DownloadLog.action == ActivityAction.SAVED).label("saves"),
                    func.count().filter(DownloadLog.action == ActivityAction.SHARED).label("shares"),
                    func.count(func.distinct(DownloadLog.user_id)).filter(
                        DownloadLog.action == ActivityAction.VIEWED
                    ).label("unique_viewers"),
                    func.max(DownloadLog.created_at).label("last_activity"),
                ).where(DownloadLog.document_id == doc_id)
            )
            row = counts.one()

            doc = await db.get(Document, doc_id)
            if not doc:
                continue

            doc_created_at = doc.created_at
            if doc_created_at.tzinfo is None:
                doc_created_at = doc_created_at.replace(tzinfo=timezone.utc)

            age_hours = max((now_utc - doc_created_at).total_seconds() / 3600, 0.001)

            views = row.views or 0
            downloads = row.downloads or 0
            saves = row.saves or 0
            shares = row.shares or 0
            unique_viewers = row.unique_viewers or 0
            last_activity = row.last_activity
            if last_activity and last_activity.tzinfo is None:
                last_activity = last_activity.replace(tzinfo=timezone.utc)

            weighted = views * 1 + downloads * 2 + saves * 3 + shares * 2
            recency = 1.5 if (
                last_activity
                and last_activity > now_utc - timedelta(hours=24)
            ) else 1.0
            score = (weighted / ((age_hours + 2) ** 1.5)) * recency

            stmt = insert(DocumentStats).values(
                document_id=doc_id,
                view_count=views,
                download_count=downloads,
                save_count=saves,
                share_count=shares,
                unique_viewers=unique_viewers,
                trending_score=score,
                last_activity_at=last_activity,
                updated_at=now_utc,
            ).on_conflict_do_update(
                index_elements=["document_id"],
                set_=dict(
                    view_count=views,
                    download_count=downloads,
                    save_count=saves,
                    share_count=shares,
                    unique_viewers=unique_viewers,
                    trending_score=score,
                    last_activity_at=last_activity,
                    updated_at=now_utc,
                ),
            )
            await db.execute(stmt)

        await db.commit()
```

### 5.2. Vấn đề: N+1 và công thức bị chép

**(a) Số câu SQL tăng tuyến tính.**

Với mỗi tài liệu, vòng lặp chạy:

1. Một câu đếm lịch sử.
2. `db.get(Document)` — đọc tài liệu.
3. Các quan hệ `lazy="selectin"` kéo theo: chủ sở hữu, thẻ, đánh giá...
4. Một câu upsert `document_stats`.

Thực đo: **6 câu/tài liệu**. Công thức:

```text
1 câu lấy danh sách + 6 × N câu cho N tài liệu
N = 100  → 601 câu
N = 400  → 2.401 câu
```

**(b) Thời gian tăng gần tuyến tính.**

| Số tài liệu hoạt động | Thời gian trung vị (ms) | Số câu SQL |
|---:|---:|---:|
| 10 | 21,2 | 61 |
| 100 | 218,6 | 601 |
| 400 | 848,1 | 2.401 |

**(c) Công thức nằm trong Python, dễ lệch.**

- Job đếm `shares` chỉ với `DOCUMENT_SHARED`, bỏ sót `DOCUMENT_CONTRIBUTED`.
- Trigger/near-real-time lại đếm cả `CONTRIBUTED`.
- Hệ quả: sau mỗi lần refresh, `share_count` có thể **giảm** so với trước.
- Tuổi tài liệu, múi giờ, hệ số gần đây đều tính trong Python; muốn kiểm chứng phải chạy cả job.

**(d) Khó chạy lại/đối soát.**

Muốn kiểm tra một tài liệu, phải chạy cả vòng lặp hoặc viết script riêng. Không có "một câu" để gọi lại.

### 5.3. Ý tưởng

> Chuyển toàn bộ phép tính thành **một câu SQL set-based**: chọn tập tài liệu cần cập nhật, tính tổng theo từng tài liệu, ghi đè bằng `INSERT ... ON CONFLICT`. Thêm khóa để hai job không chạy chồng, và một phép so sánh phiên bản để không ghi đè lượt vừa phát sinh.

### 5.4. SQL sau khi tách

```sql
CREATE FUNCTION refresh_document_stats(p_at timestamptz DEFAULT now())
RETURNS bigint LANGUAGE plpgsql AS $$
DECLARE affected bigint;
BEGIN
    IF NOT pg_try_advisory_xact_lock(748291038593) THEN
        RETURN NULL;
    END IF;

    WITH active AS (
        SELECT DISTINCT document_id
        FROM download_logs
        WHERE created_at > p_at - interval '48 hours'
    ), totals AS (
        SELECT l.document_id,
               count(*) FILTER (WHERE action = 'DOCUMENT_VIEWED')     AS views,
               count(*) FILTER (WHERE action = 'DOCUMENT_DOWNLOADED') AS downloads,
               count(*) FILTER (WHERE action = 'DOCUMENT_SAVED')      AS saves,
               count(*) FILTER (WHERE action IN ('DOCUMENT_SHARED', 'DOCUMENT_CONTRIBUTED')) AS shares,
               count(DISTINCT user_id) FILTER (WHERE action = 'DOCUMENT_VIEWED') AS viewers,
               max(created_at) AS last_at
        FROM download_logs l
        JOIN active a ON a.document_id = l.document_id
        GROUP BY l.document_id
    )
    INSERT INTO document_stats AS ds
        (document_id, view_count, download_count, save_count, share_count,
         unique_viewers, trending_score, last_activity_at, updated_at)
    SELECT t.document_id, views, downloads, saves, shares, viewers,
           (views + 2*downloads + 3*saves + 2*shares)::float8
           / power(
               greatest(
                   extract(epoch FROM (p_at - d.created_at))::float8 / 3600,
                   0.001
               ) + 2,
               1.5::float8
             )
           * CASE WHEN last_at > p_at - interval '24 hours' THEN 1.5 ELSE 1 END,
           last_at, p_at
    FROM totals t
    JOIN documents d ON d.id = t.document_id
    ORDER BY t.document_id
    ON CONFLICT (document_id) DO UPDATE SET
        view_count       = excluded.view_count,
        download_count   = excluded.download_count,
        save_count       = excluded.save_count,
        share_count      = excluded.share_count,
        unique_viewers   = excluded.unique_viewers,
        trending_score   = excluded.trending_score,
        last_activity_at = excluded.last_activity_at,
        updated_at       = excluded.updated_at
    WHERE ds.xmin = (
        SELECT old.xmin
        FROM document_stats old
        WHERE old.document_id = excluded.document_id
    );

    GET DIAGNOSTICS affected = ROW_COUNT;
    RETURN affected;
END $$
```

Python chỉ còn:

```python
async def refresh_document_stats() -> None:
    async with engine.begin() as conn:
        count = await conn.scalar(text("SELECT refresh_document_stats()"))
    if count is None:
        logger.info("Bỏ qua thống kê tài liệu vì tiến trình khác đang chạy.")
    else:
        logger.info("Đã cập nhật thống kê cho %s tài liệu.", count)
```

### 5.5. Giải thích từng phần

**(a) `active` — chọn tài liệu cần cập nhật.**

```sql
SELECT DISTINCT document_id
FROM download_logs
WHERE created_at > p_at - interval '48 hours'
```

Chỉ tài liệu có hoạt động **mới hơn 48 giờ** mới vào lô. Tài liệu không có hoạt động mới giữ nguyên stats cũ; khi có hoạt động trở lại, nó tự vào lô và được tính lại từ **toàn bộ lịch sử**.

**(b) `totals` — đếm toàn bộ lịch sử của các tài liệu trong lô.**

```sql
FROM download_logs l
JOIN active a ON a.document_id = l.document_id
GROUP BY l.document_id
```

Điểm quan trọng: `active` chỉ dùng để **chọn tài liệu**, không giới hạn phạm vi đếm. Khi một tài liệu đã được chọn, mọi log cũ của nó đều được tính. Vì vậy một tài liệu 3 năm tuổi vẫn có `view_count` đầy đủ, không phải chỉ 48 giờ.

**(c) Công thức điểm.**

```text
Tổng = views + 2 × downloads + 3 × saves + 2 × shares
Tuổi = (p_at - documents.created_at) / 3600 giây, tối thiểu 0,001
Điểm = Tổng × recency / (Tuổi + 2)^1,5
recency = 1,5 nếu hoạt động cuối trong 24 giờ, ngược lại 1
```

Ví dụ: tài liệu 2 giờ tuổi, có 4 view, 1 download, 2 save:

```text
Tổng = 4 + 2×1 + 3×2 = 12
Điểm = 12 × 1,5 / (2 + 2)^1,5 = 18 / 8 = 2,25
```

**(d) `pg_try_advisory_xact_lock(748291038593)` — chống chạy chồng.**

- Đây là khóa **theo transaction**, tự nhả khi commit/rollback.
- `try` nghĩa là không chờ: nếu job khác đang giữ, hàm trả `NULL` ngay.
- Python phân biệt `NULL` (bỏ qua vì bận) với `0` (chạy xong, không có tài liệu nào).
- Số `748291038593` là một khóa cố định, khác với khóa `748291038592` dùng cho refresh MV.

**(e) `WHERE ds.xmin = (SELECT old.xmin ...)` — không ghi đè lượt mới.**

`xmin` là mã transaction đã tạo ra phiên bản hiện tại của dòng. Có thể hình dung nó như "số phiên bản" (version stamp).

- Khi refresh bắt đầu, nó đọc một ảnh chụp (snapshot) của `document_stats`.
- Trong lúc tính, trigger có thể đã cộng thêm một lượt xem vào cùng dòng → `xmin` đổi.
- Câu `WHERE` so sánh `xmin` hiện tại với `xmin` trong ảnh chụp. Nếu khác, **bỏ qua dòng đó** thay vì ghi đè bằng số cũ.
- Dòng bị bỏ qua sẽ được tính lại ở lần refresh sau (nếu vẫn còn hoạt động trong 48 giờ).

Đây là một dạng **compare-and-swap**: chỉ ghi nếu dòng chưa bị người khác sửa.

**(f) `GET DIAGNOSTICS affected = ROW_COUNT`.**

Trả về số dòng đã được insert/update. Dùng để log và quan sát. Nếu `WHERE` bỏ qua tất cả, kết quả là `0`, không phải lỗi.

### 5.6. Luồng mới

```text
APScheduler (phút 0 mỗi giờ)
        │
        ▼
SELECT refresh_document_stats()
        │
        ├─ Lấy advisory lock. Nếu bận → NULL → bỏ qua
        │
        ├─ active: tài liệu có log < 48h
        ├─ totals: đếm toàn bộ lịch sử của các tài liệu đó
        ├─ tính điểm theo tuổi + recency
        ├─ INSERT ... ON CONFLICT
        │     └─ WHERE xmin khớp → chỉ ghi nếu dòng chưa đổi
        │
        └─ trả về số dòng đã ghi
```

### 5.7. Ví dụ và số liệu

**Ví dụ đối chiếu một dòng trong benchmark tích hợp:**

Mỗi tài liệu có:

- 20 lần xem từ 10 người;
- 20 lần tải;
- 20 lần lưu;
- 20 lần chia sẻ;
- 20 lần đóng góp.

Tính:

```text
share_count = 20 + 20 = 40
Tổng = 20 + 2×20 + 3×20 + 2×40 = 200
Tuổi = 240 giờ
Điểm = 200 × 1,5 / (240 + 2)^1,5 = 300 / 242^1,5
```

Tài liệu ngoài lô phải giữ điểm tạm 260. Chương trình kiểm tra cả hai trước khi ghi số đo.

**So sánh ba cách (ngày 19/12):**

| Cách | Mô tả | 100 tài liệu (ms) | Số câu SQL |
|---|---|---:|---:|
| A | Vòng lặp Python cũ | 218,6 | 601 |
| B | Một câu SQL theo lô, gửi từ backend | 8,23 | 1 |
| C | Gọi hàm PostgreSQL | 8,28 | 1 |

Điểm rất quan trọng để trả lời hội đồng:

> **96,2% thời gian tiết kiệm là so với vòng lặp Python cũ (A → C), không phải so với "SQL gửi từ backend" (B → C).**
>
> B và C gần như bằng nhau. Giá trị thật của C không phải tốc độ thô, mà là:
> - công thức nằm một chỗ;
> - khóa và chống ghi đè nằm trong DB;
> - có thể gọi lại bằng một câu SQL để đối soát.

### 5.8. Ưu điểm

- **Một round trip:** 1 câu thay vì 601.
- **Set-based:** PostgreSQL nhóm, đếm, tính toán trên cả tập; không kéo dữ liệu lên Python.
- **Công thức tập trung:** sửa một chỗ, mọi lần chạy dùng chung.
- **Có khóa:** không chạy chồng; trả `NULL` rõ ràng khi bận.
- **Chống ghi đè:** `xmin` bảo vệ lượt mới phát sinh trong lúc refresh.
- **Có thể chạy tay:** `SELECT refresh_document_stats();` để đối soát.
- **Giảm tải backend:** Python không giữ danh sách tài liệu, không kéo quan hệ.

### 5.9. Nhược điểm / giá phải trả

- **SQL/PLpgSQL khó bảo trì hơn Python:** người mới phải đọc migration, không thấy trong code service.
- **`xmin` là kỹ thuật tinh vi:** nếu không hiểu, rất dễ sửa sai; cần test đồng thời.
- **Trễ tối đa một chu kỳ:** dòng bị bỏ qua do `xmin` đổi chỉ được cập nhật ở lần sau (tối đa 1 giờ).
- **Cửa sổ 48 giờ:** tài liệu không có hoạt động mới không được tính lại. Nếu đổi công thức, cần backfill một lần cho toàn bộ.
- **Khóa toàn cục:** nếu một lần refresh chạy lâu, lần kế tiếp bị bỏ qua; không có hàng đợi.
- **Deploy cặp:** migration tạo hàm mới, nhưng code scheduler cũng phải đổi; rollback phải lùi cả hai.
- **Không thay thế hoàn toàn trigger:** trigger cho số gần đúng tức thời; refresh cho số chính xác theo giờ. Hai lớp này bổ sung nhau.

### 5.10. Kiểm thử chứng minh

- `test_batch_and_refresh`:
  - tạo 5 log cũ/mới; trigger cho `(2,1,1,1,1,12)`;
  - thêm share → `(2,1,1,2,1,14)`;
  - xóa stats, gọi refresh hai lần → cùng kết quả `(2,1,1,2,1)`;
  - log 3 ngày tuổi vẫn được giữ;
  - log đúng biên 48 giờ bị loại.
- `test_overlap_boundary_and_concurrent_refresh`:
  - một kết nối giữ advisory lock; kết nối khác gọi refresh → `NULL`;
  - trong lúc refresh, chèn thêm một view; refresh không ghi đè; `view_count` cuối cùng là 3.

### 5.11. Câu hỏi hội đồng thường gặp

**Hỏi: 96% là nhờ hàm DB à?**
Đáp: Không hẳn. Phần lớn là nhờ bỏ vòng lặp N+1. Một câu SQL theo lô gửi từ backend (B) cũng đạt ~8,2 ms, gần bằng hàm DB (C). Hàm DB thêm giá trị ở tính nhất quán và kiểm soát đồng thời, không phải tốc độ thô.

**Hỏi: Vì sao không tính lại toàn bộ mỗi giờ?**
Đáp: Bảng log có thể rất lớn; quét toàn bộ mỗi giờ tốn I/O và khóa. Cửa sổ 48 giờ chọn đúng tập tài liệu "đang nóng"; tài liệu nguội không thay đổi nên không cần tính lại.

**Hỏi: Nếu tài liệu không có hoạt động trong 49 giờ thì sao?**
Đáp: Nó không vào lô, stats giữ nguyên. Khi có hoạt động mới, nó vào lô và được tính lại từ toàn bộ lịch sử, nên không mất dữ liệu cũ.

**Hỏi: `xmin` có phải là cách chuẩn để chống ghi đè?**
Đáp: Đây là một kỹ thuật compare-and-swap dựa trên phiên bản dòng, phù hợp với bài toán "chỉ ghi nếu dòng chưa đổi". Nó không phải API chính thức cho mọi trường hợp, nhưng được kiểm chứng bằng test đồng thời. Cách khác là `SELECT ... FOR UPDATE` hoặc mức cô lập cao hơn, nhưng sẽ khóa lâu hơn.

**Hỏi: Nếu refresh chạy lâu quá 1 giờ thì sao?**
Đáp: Lần kế tiếp sẽ thấy advisory lock đang bận và bỏ qua. Dữ liệu vẫn an toàn; chỉ trễ thêm. Cần giám sát thời gian chạy và tối ưu index nếu cần.

---

## 6. Thay đổi 4 — Hàm `owned_or_group_documents` dùng chung điều kiện đọc

### 6.1. Trước khi tách: ba bản sao của cùng một quy tắc

**Bản 1 — `backend/app/services/evidence_search.py`:**

```sql
SELECT d.id, d.title, d.content, d.workspace_id, d.checksum, d.search_vector
FROM documents d
WHERE NOT d.is_deleted AND NOT coalesce(d.is_public,false) AND (
  (d.workspace_id IS NULL AND d.owner_id=:uid)
  OR EXISTS (SELECT 1 FROM workspaces w WHERE w.id=d.workspace_id
    AND w.type='group' AND NOT w.is_deleted AND (w.owner_id=:uid OR EXISTS (
      SELECT 1 FROM workspace_members m WHERE m.workspace_id=w.id AND m.user_id=:uid))))
```

**Bản 2 — CTE `visible` trong `get_my_stats` (nhóm theo khoa):**

```sql
WITH visible AS (
  SELECT d.id,d.subject_id,d.owner_id,d.workspace_id
  FROM documents d WHERE NOT d.is_deleted
    AND ((d.workspace_id IS NULL AND d.owner_id=:uid)
      OR EXISTS (SELECT 1 FROM workspaces w WHERE w.id=d.workspace_id
        AND w.type='group' AND NOT w.is_deleted AND
        (w.owner_id=:uid OR EXISTS (SELECT 1 FROM workspace_members m
          WHERE m.workspace_id=w.id AND m.user_id=:uid))))
), ...
```

**Bản 3 — CTE `visible` trong `get_my_stats` (nhóm theo thẻ):**

```sql
WITH visible AS (
  SELECT d.id,d.owner_id,d.workspace_id
  FROM documents d WHERE NOT d.is_deleted AND
    ((d.workspace_id IS NULL AND d.owner_id=:uid)
      OR EXISTS (SELECT 1 FROM workspaces w WHERE w.id=d.workspace_id
        AND w.type='group' AND NOT w.is_deleted AND
        (w.owner_id=:uid OR EXISTS (SELECT 1 FROM workspace_members m
          WHERE m.workspace_id=w.id AND m.user_id=:uid))))
), ...
```

### 6.2. Vấn đề

- **Drift:** muốn thêm điều kiện (ví dụ workspace đang giải thể, thành viên bị khóa), phải sửa 3 nơi. Quên một nơi → một endpoint thấy dữ liệu mà endpoint khác không thấy.
- **Khó đọc:** cùng một khối SQL dài lặp lại làm query chính khó hiểu.
- **Test mong manh:** test cũ kiểm tra chuỗi SQL có chứa `"w.type='group'"`... Nếu ai đổi cách viết nhưng logic vẫn đúng, test vỡ; ngược lại, nếu một bản sao bị sửa sai, test có thể vẫn qua.
- **Không có "một định nghĩa" để giải thích:** khi bảo vệ, rất khó nói "quy tắc đọc của hệ thống là gì" nếu nó nằm rải rác.

### 6.3. Ý tưởng

> Gom phần **lọc quyền đọc cơ bản** thành một hàm SQL nhận `user_id`, trả về tập tài liệu mà người đó được đọc. Các luồng khác nhau dùng lại hàm rồi thêm bộ lọc riêng của mình (ví dụ loại tài liệu công khai khi tìm bằng chứng).

### 6.4. SQL sau khi tách

```sql
CREATE FUNCTION owned_or_group_documents(p_user_id integer)
RETURNS SETOF documents
LANGUAGE sql
STABLE
SECURITY INVOKER
AS $$
    SELECT d.*
    FROM documents d
    WHERE NOT d.is_deleted
      AND (
          (d.workspace_id IS NULL AND d.owner_id = p_user_id)
          OR EXISTS (
              SELECT 1
              FROM workspaces w
              WHERE w.id = d.workspace_id
                AND w.type = 'group'
                AND NOT w.is_deleted
                AND (
                    w.owner_id = p_user_id
                    OR EXISTS (
                        SELECT 1
                        FROM workspace_members m
                        WHERE m.workspace_id = w.id
                          AND m.user_id = p_user_id
                    )
                )
          )
      )
$$
```

Cách dùng:

```sql
-- Thay cho CTE visible trong stats.py
WITH visible AS (
    SELECT d.id, d.subject_id, d.owner_id, d.workspace_id
    FROM owned_or_group_documents(:uid) d
), ...

-- Thay cho _VISIBLE trong evidence_search.py
SELECT d.id, d.title, d.content, d.workspace_id, d.checksum, d.search_vector
FROM owned_or_group_documents(:uid) d
WHERE NOT coalesce(d.is_public, false)
```

### 6.5. Giải thích từng phần

| Thành phần | Ý nghĩa |
|---|---|
| `RETURNS SETOF documents` | Trả về một tập dòng có cùng cấu trúc bảng `documents`; dùng được trong `FROM`. |
| `LANGUAGE sql` | Hàm viết bằng SQL thuần, không cần PL/pgSQL; dễ đọc, có thể được planner xử lý tốt. |
| `STABLE` | Hàm chỉ đọc, không ghi; trong một câu lệnh, kết quả nhất quán theo snapshot. Không dùng `VOLATILE` vì sẽ cản optimizer. |
| `SECURITY INVOKER` | Chạy bằng quyền của người gọi, không phải quyền của người tạo hàm. An toàn hơn, tránh leo thang quyền. |
| `NOT d.is_deleted` | Loại tài liệu đã xóa mềm. |
| `d.workspace_id IS NULL AND d.owner_id = p_user_id` | Tài liệu cá nhân. |
| `w.type = 'group' AND NOT w.is_deleted` | Chỉ workspace nhóm còn hoạt động. |
| `w.owner_id = p_user_id` | Chủ nhóm. |
| `EXISTS (... workspace_members ...)` | Thành viên nhóm. |

**Phạm vi trả về:** hàm chỉ lọc **quyền đọc cơ bản**. Nó không biết tài liệu công khai, không biết vai trò admin, không biết quy tắc của kho cộng đồng. Các luồng gọi phải tự thêm:

- `evidence_search`: thêm `NOT coalesce(d.is_public, false)` để chỉ tìm trong tài liệu riêng/nhóm.
- `stats.py`: giữ nguyên phạm vi cũ (không thêm điều kiện public).
- Các endpoint khác như `search_service`, `library`, `dashboard` vẫn có quy tắc riêng vì chúng phục vụ tập dữ liệu khác (công khai, cộng đồng, quản trị).

### 6.6. Ví dụ

Giả sử:

- An (id 42) có 2 tài liệu cá nhân: A1, A2.
- An là thành viên nhóm G, nhóm có tài liệu G1.
- Nhóm H có tài liệu H1 nhưng An không phải thành viên.
- Tài liệu P là công khai, không thuộc ai.

Kết quả `owned_or_group_documents(42)`:

| Tài liệu | Có trong kết quả? | Lý do |
|---|---|---|
| A1, A2 | Có | Cá nhân, chưa xóa. |
| G1 | Có | Nhóm G còn hoạt động, An là thành viên. |
| H1 | Không | An không thuộc nhóm H. |
| P | **Có** | Hàm không loại công khai; caller phải tự loại nếu cần. |
| Tài liệu đã xóa | Không | `NOT d.is_deleted`. |

Với `evidence_search`, P bị loại bởi `NOT coalesce(d.is_public,false)`. Với `stats`, P có thể vẫn nằm trong phạm vi nếu An là chủ sở hữu — đúng như hành vi cũ.

### 6.7. Ưu điểm

- **Một định nghĩa:** sửa quy tắc một lần, mọi caller hưởng.
- **Dễ đọc:** query chính ngắn hơn nhiều.
- **Tái sử dụng:** `stats.py` và `evidence_search.py` dùng chung.
- **An toàn:** `SECURITY INVOKER` + `STABLE`, không ghi, không leo thang quyền.
- **Dễ test:** chỉ cần tạo user/nhóm/tài liệu và kiểm tra tập trả về.

### 6.8. Nhược điểm / giá phải trả

- **Không phải RLS:** đây chỉ là lớp lọc ứng dụng. Ai có quyền SQL trực tiếp vẫn đọc được bảng nếu tự viết query khác. Không được quảng cáo là "bảo mật tuyệt đối".
- **Trả về tất cả cột:** `SETOF documents` kéo theo mọi cột; nếu chỉ cần `id`, `title` thì hơi thừa. Planner có thể xử lý, nhưng không phải lúc nào cũng hoàn hảo.
- **Ước lượng số dòng:** hàm SQL có thể bị planner ước lượng mặc định (thường 1000 dòng), ảnh hưởng kế hoạch khi join lớn. Có thể thêm `ROWS` hoặc chuyển sang view nếu cần.
- **Quyền execute:** role ứng dụng cần được `GRANT EXECUTE`; nếu dùng role hạn chế, cần cấp quyền đọc các bảng bên trong.
- **Không bao phủ toàn bộ:** các endpoint cộng đồng/công khai vẫn có quy tắc riêng; nếu không hiểu, dễ tưởng "đã thống nhất tất cả".
- **Phụ thuộc schema:** nếu thêm loại workspace mới hoặc đổi quy tắc thành viên, phải sửa hàm và migration.

### 6.9. Kiểm thử chứng minh

- `test_community_and_visibility`:
  - chủ sở hữu thấy tài liệu;
  - người khác (`uid = -1`) không thấy;
  - tài liệu bị xóa mềm không thấy;
  - tài liệu công khai không thấy trong `_VISIBLE` (vì caller loại public).
- `test_personal_stats_and_semantic_search_share_visibility`:
  - `get_my_stats` đếm đúng lượt xem từ tìm kiếm;
  - tìm kiếm ngữ nghĩa trả tài liệu cho chủ sở hữu, rỗng cho người ngoài.
- `test_phase6_evidence_visibility_and_retry_permissions`:
  - chủ nhóm, thành viên, người bị thu hồi, người ngoài — đúng quyền.

### 6.10. Câu hỏi hội đồng thường gặp

**Hỏi: Sao không dùng RLS cho chuẩn?**
Đáp: RLS là đích đến tốt, nhưng cần tách role API khỏi chủ bảng, truyền identity đáng tin qua transaction, kiểm tra rò rỉ qua connection pool, và test toàn bộ đường đọc/ghi. Đồ án mới demo RLS trên bảng tạm; đưa lên bảng thật là một dự án riêng. Hàm này là bước đầu: gom quy tắc, không phải hàng rào bảo mật cuối.

**Hỏi: Hàm trả `SETOF documents` có chậm không?**
Đáp: Với dữ liệu vừa phải, không đáng kể. Điểm cần lưu ý là nó trả tất cả cột và planner có thể ước lượng sai số dòng. Nếu đo thấy chậm, có thể đổi sang `RETURNS TABLE(id, ...)` hoặc một view. Hiện tại ưu tiên đơn giản và tái sử dụng.

**Hỏi: Vì sao không thay tất cả các query bằng hàm này?**
Đáp: Vì các query khác có quy tắc khác: kho cộng đồng cần tài liệu công khai, admin cần thấy nhiều hơn, dashboard có bộ lọc riêng. Hàm chỉ là **phần chung tối thiểu**; ép tất cả vào một hàm sẽ làm nó phình to và khó hiểu.

**Hỏi: `SECURITY INVOKER` khác `SECURITY DEFINER` thế nào?**
Đáp: `INVOKER` chạy bằng quyền người gọi; `DEFINER` chạy bằng quyền người tạo hàm. `DEFINER` có thể hữu ích cho API nội bộ nhưng nguy hiểm nếu không kiểm soát, vì nó có thể bỏ qua quyền của caller. Ở đây chọn `INVOKER` để an toàn.

---

## 7. Thay đổi 5 — Materialized view `community_subject_stats` và hai endpoint khoa/môn

### 7.1. Trước khi tách: MV có sẵn nhưng không ai đọc

Migration `b3c4d5e6f7a8` đã tạo MV:

```sql
CREATE MATERIALIZED VIEW community_subject_stats AS
SELECT
    s.id AS subject_id,
    s.faculty_id,
    count(DISTINCT d.id) AS document_count,
    COALESCE(sum(dl.download_count), 0::numeric) AS total_downloads,
    COALESCE(avg(dr.avg_stars), 0::numeric) AS avg_rating
FROM subjects s
LEFT JOIN documents d
  ON d.subject_id = s.id
 AND d.is_public = true
 AND d.is_deleted = false
LEFT JOIN (
    SELECT download_logs.document_id, count(*) AS download_count
    FROM download_logs
    WHERE download_logs.action = 'DOCUMENT_DOWNLOADED'
    GROUP BY download_logs.document_id
) dl ON dl.document_id = d.id
LEFT JOIN (
    SELECT document_ratings.document_id, avg(document_ratings.stars) AS avg_stars
    FROM document_ratings
    GROUP BY document_ratings.document_id
) dr ON dr.document_id = d.id
GROUP BY s.id, s.faculty_id;
```

Nhưng trong code backend, **không endpoint nào đọc MV này**. Nó chỉ được refresh mỗi giờ bởi scheduler. Nói cách khác: một bảng tổng hợp được tính tốn và làm mới đều đặn nhưng không phục vụ ai — "dead weight".

Trong khi đó, hai endpoint tự aggregate mỗi request.

**`get_faculties` cũ:**

```python
query = (
    select(
        Faculty.id,
        Faculty.code,
        Faculty.name,
        func.count(func.distinct(Subject.id)).label("subject_count"),
        func.count(func.distinct(Document.id)).label("document_count"),
    )
    .outerjoin(Subject, Subject.faculty_id == Faculty.id)
    .outerjoin(
        Document,
        and_(
            Document.subject_id == Subject.id,
            Document.is_public == True,
            Document.is_deleted == False,
        ),
    )
    .group_by(Faculty.id)
    .order_by(Faculty.name.asc())
)
```

**`get_subjects_by_faculty` cũ:**

```python
ratings_sq = (
    select(
        Document.subject_id,
        func.avg(DocumentRating.stars).label("avg_rating"),
    )
    .join(DocumentRating, DocumentRating.document_id == Document.id)
    .where(Document.is_public == True, Document.is_deleted == False)
    .group_by(Document.subject_id)
    .subquery()
)

query = (
    select(
        Subject,
        func.count(func.distinct(Document.id)).label("document_count"),
        func.coalesce(ratings_sq.c.avg_rating, 0.0).label("avg_rating"),
    )
    .outerjoin(
        Document,
        and_(
            Document.subject_id == Subject.id,
            Document.is_public == True,
            Document.is_deleted == False,
        ),
    )
    .outerjoin(ratings_sq, ratings_sq.c.subject_id == Subject.id)
    .where(Subject.faculty_id == faculty_id)
    .group_by(Subject.id, ratings_sq.c.avg_rating)
    .order_by(Subject.name.asc())
)
```

### 7.2. Vấn đề: MV và API nói hai chuyện khác nhau

**(a) Công thức `avg_rating` lệch.**

- MV cũ: `avg(dr.avg_stars)` — lấy trung bình của **trung bình từng tài liệu**.
- API cũ: `avg(DocumentRating.stars)` trên toàn bộ phiếu — lấy trung bình theo **từng phiếu**.

Ví dụ:

| Tài liệu | Số phiếu | Điểm mỗi phiếu | Trung bình tài liệu |
|---|---:|---:|---:|
| A | 1 | 5 | 5,0 |
| B | 9 | 1 | 1,0 |

- MV cũ: `(5,0 + 1,0) / 2 = 3,0`.
- API cũ: `(5 + 9×1) / 10 = 1,4`.

Hai con số khác nhau. Vì API không đọc MV, người dùng thấy 1,4; nhưng nếu ai đó sửa endpoint để đọc MV, sẽ thấy 3,0 — sai theo cách tính "mỗi phiếu một trọng số".

**(b) API aggregate lại mỗi request.**

Mỗi lần mở trang khoa/môn, PostgreSQL phải join `faculties → subjects → documents`, rồi join subquery rating. Với dữ liệu lớn, đây là công việc lặp lại không cần thiết.

**(c) MV không được dùng nên không ai kiểm chứng công thức.**

Vì không endpoint nào đọc, lỗi `avg(avg_stars)` không bao giờ lộ ra trong test UI. Đây là ví dụ "dead code" nguy hiểm: nó vẫn chạy, vẫn tốn tài nguyên refresh, nhưng không được kiểm chứng bởi người dùng.

### 7.3. Ý tưởng

> Sửa công thức MV cho đúng **trọng số theo phiếu**, rồi cho hai endpoint đọc MV. Việc tổng hợp nặng chạy một lần mỗi giờ; người đọc chỉ nhận kết quả đã tính.

### 7.4. SQL sau khi tách

```sql
DROP MATERIALIZED VIEW community_subject_stats;

CREATE MATERIALIZED VIEW community_subject_stats AS
SELECT s.id AS subject_id,
       s.faculty_id,
       count(d.id) AS document_count,
       coalesce(sum(l.downloads), 0) AS total_downloads,
       coalesce(
           sum(r.stars_sum) / nullif(sum(r.votes), 0),
           0
       ) AS avg_rating
FROM subjects s
LEFT JOIN documents d
       ON d.subject_id = s.id
      AND d.is_public
      AND NOT d.is_deleted
LEFT JOIN (
    SELECT document_id, count(*) AS downloads
    FROM download_logs
    WHERE action = 'DOCUMENT_DOWNLOADED'
    GROUP BY document_id
) l ON l.document_id = d.id
LEFT JOIN (
    SELECT document_id,
           avg(stars)  AS avg_stars,
           sum(stars)  AS stars_sum,
           count(*)    AS votes
    FROM document_ratings
    GROUP BY document_id
) r ON r.document_id = d.id
GROUP BY s.id, s.faculty_id;

CREATE UNIQUE INDEX uq_community_subject_stats_subject_id
ON community_subject_stats (subject_id);
```

Hai endpoint mới:

```sql
-- get_faculties
SELECT f.id, f.code, f.name, count(s.id) AS subject_count,
       coalesce(sum(cs.document_count), 0) AS document_count
FROM faculties f
LEFT JOIN subjects s ON s.faculty_id = f.id
LEFT JOIN community_subject_stats cs ON cs.subject_id = s.id
GROUP BY f.id
ORDER BY f.name;
```

```sql
-- get_subjects_by_faculty
SELECT s.id, s.faculty_id, s.code, s.name, s.description, s.created_at,
       coalesce(cs.document_count, 0) AS document_count,
       coalesce(cs.avg_rating, 0) AS avg_rating
FROM subjects s
LEFT JOIN community_subject_stats cs ON cs.subject_id = s.id
WHERE s.faculty_id = :faculty_id
ORDER BY s.name;
```

### 7.5. Giải thích từng phần

**(a) Vì sao `sum(stars_sum) / sum(votes)` là đúng?**

Subquery `r` tính cho **từng tài liệu**:

- `avg_stars`: trung bình tài liệu (không dùng để tính tổng).
- `stars_sum`: tổng số sao của tài liệu.
- `votes`: số phiếu của tài liệu.

Ở tầng ngoài, cộng tất cả `stars_sum` và chia cho tổng `votes`:

```text
(5 + 9×1) / (1 + 9) = 14 / 10 = 1,4
```

Đây là trung bình có trọng số theo số phiếu, đúng với cách API cũ và cách người dùng cảm nhận.

**(b) `nullif(sum(r.votes), 0)` để làm gì?**

Nếu môn chưa có đánh giá nào, `sum(votes)` là `NULL` hoặc 0. `nullif(..., 0)` biến 0 thành `NULL`, tránh chia cho 0. `coalesce(..., 0)` trả 0 khi không có dữ liệu.

**(c) Vì sao tách subquery downloads và ratings?**

Nếu join trực tiếp cả `download_logs` và `document_ratings` vào `documents`, một tài liệu có 2 lượt tải và 3 phiếu sẽ tạo 6 dòng — `sum(downloads)` bị nhân lên 3, `sum(stars)` bị nhân lên 2. Tách hai subquery rồi join theo `document_id` đảm bảo mỗi tài liệu chỉ có một dòng downloads và một dòng ratings.

MV cũ cũng đã tách subquery, nên lỗi thật của nó là `avg(avg_stars)`, không phải nhân chéo. Cách viết mới giữ nguyên nguyên tắc tách và làm rõ lý do trong comment migration.

**(d) `count(d.id)` hay `count(DISTINCT d.id)`?**

Vì `d` đã được join với các subquery đã nhóm theo `document_id`, mỗi tài liệu chỉ xuất hiện một lần. `count(d.id)` là đủ. Nếu sau này thêm join khác có thể nhân dòng, phải quay lại dùng `DISTINCT` hoặc tách subquery.

**(e) `LEFT JOIN` giữ khoa/môn rỗng.**

Nếu một khoa chưa có môn, hoặc môn chưa có tài liệu, `LEFT JOIN` vẫn trả dòng với `document_count = 0`. Điều này cần cho UI: không được làm mất khoa/môn mới.

**(f) `REFRESH MATERIALIZED VIEW CONCURRENTLY`.**

Scheduler gọi mỗi giờ:

```python
async with engine.begin() as conn:
    if not pg_try_advisory_xact_lock(748291038592):
        return False
    await conn.execute(text("REFRESH MATERIALIZED VIEW CONCURRENTLY community_subject_stats"))
```

- `CONCURRENTLY` cho phép người đọc tiếp tục đọc bản cũ trong lúc refresh.
- Điều kiện bắt buộc: MV phải có **unique index** trên một cột (ở đây `subject_id`).
- Khóa `748291038592` ngăn hai job refresh chồng nhau.
- Sau refresh, dữ liệu mới nhất mới hiển thị; trước đó có thể trễ một chu kỳ.

### 7.6. Luồng mới

```text
Người dùng mở trang khoa/môn
        │
        ▼
get_faculties / get_subjects_by_faculty
        │
        ▼
SELECT ... FROM ... LEFT JOIN community_subject_stats
        │
        ▼
Trả JSON (không join documents/ratings)

Mỗi giờ:
scheduler → refresh_community_subject_stats()
        → advisory lock
        → REFRESH MATERIALIZED VIEW CONCURRENTLY
```

### 7.7. Ví dụ và số liệu

**Ví dụ rating:**

| Tài liệu | Phiếu | Điểm |
|---|---:|---:|
| A | 1 | 5 |
| B | 9 | 1 |

- MV mới: `(5 + 9) / 10 = 1,4`.
- MV cũ: `(5 + 1) / 2 = 3,0`.
- Test `test_community_and_visibility` kiểm tra đúng `1,4`.

**Ví dụ downloads:**

Tài liệu B có 2 lượt tải và 9 phiếu đánh giá (tài liệu A không có lượt tải nào):

- Nếu join trực tiếp: `sum(downloads)` của B thành 2 × 9 = 18 (sai).
- Với subquery tách: `total_downloads = 2` (đúng). Test kiểm tra `2`.

**Độ trễ:**

- Một người đánh giá 5 sao lúc 10:05.
- MV refresh lúc 11:00.
- Trang môn có thể vẫn hiển thị điểm cũ đến 11:00.
- Đây là đánh đổi có chủ đích cho một màn hình duyệt thư viện, không phải giao dịch tài chính.

### 7.8. Ưu điểm

- **Đọc nhanh:** endpoint chỉ join vài bảng nhỏ, không aggregate `documents`/`ratings` mỗi request.
- **Công thức thống nhất:** một định nghĩa cho cả UI và báo cáo.
- **Đúng trọng số:** `sum(stars)/sum(votes)` thay vì trung bình của trung bình.
- **Không nhân chéo:** downloads và ratings được nhóm riêng.
- **Refresh không chặn đọc:** `CONCURRENTLY` + unique index.
- **Giữ khoa/môn rỗng:** `LEFT JOIN` từ bảng gốc.

### 7.9. Nhược điểm / giá phải trả

- **Trễ tối đa một chu kỳ:** dữ liệu có thể cũ đến 1 giờ (hoặc lâu hơn nếu job lỗi).
- **Refresh tốn tài nguyên:** mỗi giờ phải quét documents/ratings/downloads; với dữ liệu lớn cần theo dõi.
- **`CONCURRENTLY` chậm hơn refresh thường:** đổi lại không chặn người đọc.
- **Cần unique index:** nếu thiếu, `CONCURRENTLY` báo lỗi.
- **Drop/recreate trong migration khóa bảng:** có thể mất quyền (grants) trên MV; phải cấp lại.
- **Không real-time:** rating/download mới chỉ hiện sau refresh.
- **`total_downloads` hiện chưa được endpoint nào dùng:** vẫn phải duy trì; nếu không cần, có thể bỏ để giảm chi phí.
- **Phụ thuộc quy ước `DOCUMENT_DOWNLOADED`:** nếu còn dữ liệu cũ `'download'`, phải chuẩn hóa trước (migration `e0f1a2b3c4d5` đã làm).

### 7.10. Kiểm thử chứng minh

`test_community_and_visibility`:

- Tạo 2 tài liệu công khai trong cùng môn.
- Tài liệu A: 1 phiếu 5 sao.
- Tài liệu B: 9 phiếu 1 sao + 2 lượt tải + 1 lượt xem.
- Gọi `REFRESH MATERIALIZED VIEW CONCURRENTLY`.
- Kiểm tra:
  - `document_count = 2`;
  - `avg_rating = 1,4`;
  - `total_downloads = 2`;
  - `get_faculties` trả `document_count = 2`.

Test cũng kiểm tra tài liệu đã xóa hoặc công khai bị loại khỏi `_VISIBLE` — đảm bảo MV và visibility không mâu thuẫn.

### 7.11. Câu hỏi hội đồng thường gặp

**Hỏi: Sao không dùng bảng thường + trigger thay MV?**
Đáp: Bảng thường + trigger cho dữ liệu real-time nhưng phải cộng/trừ mỗi khi rating/download thay đổi, phức tạp và dễ sai. MV phù hợp với dữ liệu đọc nhiều, chấp nhận trễ; refresh một lần mỗi giờ đơn giản hơn.

**Hỏi: Vì sao không refresh mỗi lần có rating mới?**
Đáp: Refresh MV khá đắt; rating/download có thể đến liên tục. Làm mỗi lần sẽ biến một thao tác nhẹ thành một cuộc aggregate lớn. Chu kỳ 1 giờ là đánh đổi hợp lý cho màn hình duyệt.

**Hỏi: MV trễ 1 giờ có chấp nhận được không?**
Đáp: Với danh sách khoa/môn và điểm trung bình, có. Người dùng không cần thấy ngay từng phiếu. Nếu cần real-time, phải dùng bảng + trigger hoặc refresh theo sự kiện, đổi lại chi phí ghi cao hơn.

**Hỏi: Vì sao `count(d.id)` không phải `count(DISTINCT d.id)`?**
Đáp: Vì các subquery đã nhóm theo `document_id`, mỗi tài liệu chỉ còn một dòng. Nếu viết thêm join có thể nhân dòng, phải dùng `DISTINCT` hoặc tách subquery. Đây là chi tiết nhỏ nhưng dễ sai khi bảo trì.

---

## 8. Tổng hợp ưu/nhược của cả 5 thay đổi

| Thay đổi | Điểm mạnh chính | Giá phải trả chính | Nên dùng khi | Không nên dùng khi |
|---|---|---|---|---|
| **1. Dedup range + exclusion** | Đúng khi đồng thời; mọi writer đi qua cùng luật | Cần `btree_gist`; index GiST; chỉ bảo vệ dòng có range | Có quy tắc "trong X phút chỉ tính một lần" và nhiều request đồng thời | Cần dedup phân tán nhiều DB; hoặc không được cài extension |
| **2. Trigger stats** | Một nguồn sự thật; atomic; batch hiệu quả | Logic ẩn; `unique_viewers` tạm; deploy phải dừng writer cũ | Có bảng log + bảng tổng hợp, nhiều đường ghi | Cần audit từng bước trong Python; hoặc DB không hỗ trợ trigger |
| **3. Refresh function** | 1 round trip; set-based; khóa + chống ghi đè | SQL khó bảo trì; trễ 1 chu kỳ; 48h window | Job định kỳ, tập tài liệu "nóng" rõ ràng | Cần tính real-time từng sự kiện; hoặc logic quá phức tạp |
| **4. Visibility function** | Một định nghĩa; tái sử dụng; dễ test | Không phải RLS; trả cả cột; không phủ mọi endpoint | Cùng một quy tắc đọc cơ bản ở nhiều query | Cần bảo mật ở tầng bảng cho mọi kết nối |
| **5. MV community stats** | Đọc nhanh; công thức đúng; refresh không chặn | Trễ 1 giờ; refresh tốn; grants/unique index | Dữ liệu đọc nhiều, chấp nhận trễ | Cần số liệu real-time tuyệt đối |

### 8.1. Một câu cho mỗi thay đổi

1. **Dedup:** "PostgreSQL giữ khoảng thời gian, không phải Python giữ biến kiểm tra."
2. **Trigger:** "Mỗi sự kiện được ghi là một lần cộng, không ai phải nhớ cộng."
3. **Refresh:** "Một câu SQL thay 601 câu, nhưng phần thắng lớn nhất là bỏ vòng lặp."
4. **Visibility:** "Một luật đọc, một hàm, ba nơi dùng."
5. **MV:** "Tính một lần mỗi giờ, đọc nhiều lần mỗi phút."

### 8.2. Những hiểu lầm thường gặp

| Hiểu lầm | Thực tế |
|---|---|
| "Trigger thay thế hoàn toàn job refresh" | Không. Trigger cho số gần đúng tức thời; refresh cho số chính xác theo giờ. |
| "MV là real-time" | Không. MV trễ ít nhất một chu kỳ refresh. |
| "Hàm visibility là RLS" | Không. Đây là lớp lọc ứng dụng; RLS là cơ chế bảo mật ở tầng bảng, cần role/identity. |
| "96% là tốc độ API" | Không. Đây là job nền; API không chạy hàm này mỗi request. |
| "96% là nhờ viết SQL trong DB" | Không hẳn. B (SQL theo lô từ backend) gần bằng C (hàm DB). Phần thắng là bỏ N+1. |
| "Dedup 30 phút áp dụng mọi nơi" | Không. Chỉ luồng truyền window > 0; window = 0 vẫn ghi mỗi lượt. |
| "`share_count` chỉ là chia sẻ" | Không. Bao gồm cả `DOCUMENT_CONTRIBUTED`. |
| "`unique_viewers` tăng ngay" | Không. Chỉ chính xác sau refresh; trigger không cộng khi đã có dòng. |
| "Trigger chạy từng dòng" | Không. Đây là statement-level, chạy một lần cho cả lô. |
| "MV cũ nhân chéo downloads × ratings" | Không. MV cũ đã tách subquery; lỗi chính là `avg(avg_stars)`. Cách viết mới vẫn tách để tránh nhân chéo nếu ai viết lại trực tiếp. |

---

## 9. Vì sao không tách thêm? Chi tiết các ứng viên bị hoãn

Phần này giúp bạn trả lời câu hỏi khó: "Tại sao chỉ làm 5 cái? Còn những chỗ khác thì sao?"

### 9.1. `list_received_shares` — phân trang trước khi lọc

**Vấn đề:** query lấy `LIMIT/OFFSET` trước, sau đó mới loại các tài liệu đã xóa. Nếu trong trang có tài liệu bị xóa, trang bị thiếu kết quả; trang sau có thể bỏ sót.

**Vì sao chưa tách:** đây là lỗi **thứ tự query**, không phải logic set-based phức tạp. Cách đúng là lọc trước rồi mới phân trang, hoặc dùng `WHERE NOT EXISTS` trong query. Việc này cần test pagination và có thể đổi hành vi API; làm trong một migration DB không giải quyết gốc.

**Hướng xử lý:** sửa query/service, thêm test "trang 1 vẫn đủ sau khi lọc", rồi mới cân nhắc view nếu cần.

### 9.2. `list_pending_shares` / `list_sent_shares` — ghi trong GET

**Vấn đề:** endpoint GET lại cập nhật trạng thái (ví dụ hết hạn) — GET có side effect, không idempotent, khó cache.

**Vì sao chưa tách:** đây là vấn đề **thiết kế API**, không phải SQL. Cách đúng là tách job/endpoint xử lý hết hạn, hoặc chấp nhận rằng GET có side effect và ghi rõ.

**Hướng xử lý:** job định kỳ hoặc endpoint `POST /shares/expire`; GET chỉ đọc.

### 9.3. `get_dashboard_summary` — 4 câu SQL phức tạp

**Vấn đề:** nhiều bộ lọc, nhiều chỉ số, có thể chậm khi dữ liệu lớn.

**Vì sao chưa tách:** tần suất gọi thấp; yêu cầu "real-time" chưa rõ; mỗi chỉ số có thể cần công thức riêng. Đưa vào một hàm khổng lồ sẽ khó bảo trì.

**Hướng xử lý:** đo trước; nếu đúng là bottleneck, tách từng chỉ số thành view/MV nhỏ, không làm một hàm lớn.

### 9.4. `query_documents` — filter/sort động

**Vấn đề:** người dùng chọn nhiều tổ hợp filter/sort; query được xây bằng SQLAlchemy.

**Vì sao chưa tách:** SQL động trong function khó test, khó tối ưu, dễ injection nếu không cẩn thận. SQLAlchemy compose tốt hơn cho trường hợp này.

**Hướng xử lý:** giữ ở service; chỉ tách những đoạn con ổn định (ví dụ preview chunk) nếu đo thấy nóng.

### 9.5. `approve_submission` / `reject_submission` — quy trình nhiều bước

**Vấn đề:** đổi trạng thái submission, publish tài liệu, gửi thông báo, có thể đụng file.

**Vì sao chưa tách:** đây là **orchestration**, không phải một phép tính. DB có thể giữ ràng buộc trạng thái, nhưng không nên giữ toàn bộ quy trình.

**Hướng xử lý:** giữ ở service; dùng transaction + outbox/job cho thông báo nếu cần.

### 9.6. `accept_share` / `_copy_doc_to_user` / clone — file I/O

**Vấn đề:** copy file, tạo bản ghi, cập nhật metadata, ghi log.

**Vì sao chưa tách:** DB không đọc/ghi file. Transaction sẽ mở lâu, dễ timeout, khó rollback file.

**Hướng xử lý:** giữ ở service; đảm bảo idempotency và dọn file nếu lỗi.

### 9.7. `get_folders_with_stats`, `list_groups`, `list_tags_with_stats`

**Vấn đề:** aggregate nhỏ, lặp lại.

**Vì sao chưa tách:** lợi ích thấp so với chi phí thêm view/function; dữ liệu nhỏ. Có thể làm sau nếu đo thấy chậm.

### 9.8. RLS

**Vấn đề:** muốn cách ly dữ liệu ở tầng bảng.

**Vì sao chưa tách:** cần tách role API khỏi chủ bảng, truyền identity đáng tin, kiểm tra connection pool, test mọi đường đọc/ghi/xóa mềm/worker. Đây là dự án kiến trúc, không phải một migration nhỏ.

**Hiện trạng:** chỉ demo trên bảng tạm (`rls_read_demo.sql`), chưa bật cho bảng thật.

### 9.9. Evidence search fusion

**Vấn đề:** trộn kết quả từ khóa và vector, xếp hạng.

**Vì sao chưa tách:** phụ thuộc model embedding, trọng số có thể đổi; giữ ở service để linh hoạt.

### 9.10. Những thứ không bao giờ đưa vào DB

- Upload/download/OCR/thumbnail: file I/O.
- Gọi LLM/embedding: network, chờ lâu.
- Auth/JWT: tầng ứng dụng.
- Format JSON/Pydantic/URL: tầng trình bày.
- Xây filter/sort động: tùy màn hình, khó test.

---

## 10. Benchmark và kiểm thử

### 10.1. Benchmark nguyên mẫu ngày 19/12/2026

**Môi trường:** PostgreSQL 18.6 cục bộ qua Unix socket, SQLAlchemy 2.0.31, asyncpg 0.29.0; bản `cd084d76`; tạo bảng từ mô hình ORM (chưa áp toàn bộ Alembic).

**Dữ liệu:**

- 500 tài liệu.
- 50 người dùng.
- 50.000 sự kiện giả.
- 90% tài liệu đã có dòng stats; 10% cần thêm mới.
- Mỗi mức đo tạo lại dữ liệu; 1 lượt làm nóng + 9 lượt đo; đổi thứ tự A/B/C giữa các lượt; lấy trung vị.

**Ba cách:**

| Cách | Phía backend | Phía PostgreSQL |
|---|---|---|
| A | Hàm Python cũ; lặp từng tài liệu, tính tuổi và điểm | Đếm, ghi từng tài liệu |
| B | Một câu SQL xử lý lô, gửi từ backend | Chọn, nhóm, đếm, tính, cập nhật cả tập |
| C | Gọi hàm SQL `refresh_document_stats()` | Chạy cùng nội dung như B |

**Kết quả (trung vị, ms):**

| Tài liệu hoạt động | A (ms) | B (ms) | C (ms) | Số câu SQL A / B / C |
|---:|---:|---:|---:|---|
| 10 | 21,234 | 3,948 | 4,144 | 61 / 1 / 1 |
| 100 | 218,611 | 8,227 | 8,277 | 601 / 1 / 1 |
| 400 | 848,063 | 21,747 | 21,385 | 2.401 / 1 / 1 |

**Cách tính 96,2%:**

```text
(218,611 − 8,277) / 218,611 × 100 = 96,2%
```

Đây là mức giảm của A so với C trên bộ thử này.

**Cách giải thích 601 câu:**

- 1 câu lấy danh sách tài liệu.
- 6 câu/tài liệu: đếm lịch sử, đọc tài liệu, đọc chủ sở hữu, đọc thẻ, đọc đánh giá, ghi thống kê.
- `1 + 6 × 100 = 601`.
- Con số này không tính các lệnh điều khiển giao dịch của driver và có thể đổi theo dữ liệu/phiên bản ORM.

**Điểm cần nhấn mạnh:** B và C gần như tương đương. Ở mức 400 tài liệu, C còn nhỉnh hơn B một chút. Vì vậy không được kết luận "hàm DB nhanh hơn SQL theo lô"; kết luận đúng là **bỏ vòng lặp N+1 là yếu tố quyết định**.

### 10.2. Benchmark bản tích hợp ngày 20/12/2026

**Môi trường:** PostgreSQL 18.7 + pgvector, Alembic `d4e5f6a7b8c9`, chạy trong container qua localhost; đo bằng psycopg2 từ ngay trước `SELECT refresh_document_stats()` đến khi đọc được kết quả. **Không** cộng thời gian tạo mẫu, đối chiếu, hoàn tác hoặc commit.

**Dữ liệu:** 500 tài liệu, 50 người dùng, 50.000 dòng log; mỗi tài liệu 100 sự kiện (20 xem, 20 tải, 20 lưu, 20 chia sẻ, 20 đóng góp). Dữ liệu được chèn qua trigger thật.

**Kiểm tra trước khi đo:**

- Đủ 500 dòng stats.
- Tổng `view_count` = 10.000.
- Tổng `share_count` = 20.000 (vì 500 × 40).
- Tài liệu trong lô: `(20, 20, 20, 40, 10)`, điểm `200 × 1,5 / 242^1,5`.
- Tài liệu ngoài lô: điểm tạm 260.
- Mỗi lượt dùng `SAVEPOINT` rồi `ROLLBACK TO SAVEPOINT` để trả về cùng trạng thái; sequence có thể tăng nhưng dữ liệu không đổi.

**Kết quả (ms):**

| Tài liệu trong lô | Nhỏ nhất | Trung vị | Lớn nhất |
|---:|---:|---:|---:|
| 10 | 4,069 | 4,445 | 4,978 |
| 100 | 9,183 | 9,966 | 12,041 |
| 400 | 28,010 | 28,916 | 36,233 |

Tổng cộng 27 lần đo (3 mức × 9). CSV đầy đủ: `docs/04-co-so-du-lieu/benchmark-tich-hop.csv`.

### 10.3. Cách đọc số liệu cho đúng

| Điều nên nói | Điều không nên nói |
|---|---|
| Trên bộ thử 19/12, A chậm hơn C khoảng 96,2% thời gian. | "Hàm PostgreSQL nhanh hơn 96% so với SQL ở backend." |
| B và C gần nhau; lợi ích chính của C là tập trung công thức, khóa, chống ghi đè. | "Chỉ có hàm DB mới giải quyết được N+1." |
| Bản tích hợp 20/12 đo riêng, môi trường và dữ liệu khác bản nguyên mẫu. | Lấy số ngày 19 chia cho số ngày 20 để công bố mức tăng tốc. |
| Thời gian đo là thời gian chạy hàm trong job nền. | "Trang tài liệu mở nhanh hơn 96%." |
| Số liệu chứng minh cho bộ thử này; không đo throughput tối đa. | "Hệ thống chịu được bao nhiêu người dùng đồng thời." |
| Bản nguyên mẫu tính cả commit; bản tích hợp không tính commit. | So sánh tuyệt đối hai con số giữa hai ngày như cùng điều kiện. |

### 10.4. Ma trận kiểm thử

| Kiểm thử | Điều được chứng minh |
|---|---|
| `test_batch_and_refresh` | Trigger cộng đúng cho lô nhiều dòng; share không cộng hai lần; refresh tạo lại dòng bị thiếu; chạy lại cho cùng kết quả; giữ lịch sử 3 ngày; loại đúng biên 48 giờ. |
| `test_guarded_and_unrestricted_views` | Cửa sổ 30, 30, 0, 0 phút cho 3 lượt; chỉ một dòng có `dedup_window`. |
| `test_overlap_boundary_and_concurrent_refresh` | Hai transaction thật chờ nhau; biên 10:00/10:15/10:30; advisory lock; refresh không ghi đè lượt mới. |
| `test_community_and_visibility` | Chủ sở hữu thấy, người ngoài không; tài liệu xóa/công khai bị loại khỏi tầm nhìn cá nhân; rating 1,4; downloads không bị nhân; faculty đếm đúng. |
| `test_personal_stats_and_semantic_search_share_visibility` | Lượt xem từ nguồn tìm kiếm được tính; tìm kiếm vector trả đúng chủ sở hữu, rỗng với người ngoài. |
| `test_phase6_evidence_visibility_and_retry_permissions` | Chủ nhóm, thành viên, người bị thu hồi, người ngoài; quyền xem/retry. |
| `test_migration_clean_chain` | Chuỗi 24 revision chạy từ DB trống; có `vector`, `btree_gist`; `refresh_document_stats()` trả 0; `owned_or_group_documents(1)` trả 0 dòng. |
| `seed_activity_heat.py` chạy hai lần | Bốn mức 2, 7, 14, 25 lượt xem; số log khớp stats sau lần chạy thứ hai. |

**Ghi chú về 278 bài pass:**
- 278 bài trong một container tạm có dữ liệu nạp sẵn (khoa, môn, 5 tài liệu công khai, nhóm, thành viên, thẻ) vì một số test cũ đòi ID cố định (ví dụ tài liệu 50, nhóm 10, thẻ 39).
- Trên DB trống, không chạy được toàn bộ bộ cũ theo cùng cách.
- 3 bài trong `test_phase6_local_insights.py` cần mock embedding để chạy ngoại tuyến; vector đều là `[1, 0]` nên chỉ kiểm tra luồng quyền/truy vấn, không chứng minh chất lượng xếp hạng mô hình.

### 10.5. Lệnh chạy lại

```sh
export STATS_TEST_DATABASE_URL='postgresql+asyncpg://user:password@127.0.0.1:55432/test_db'
export PG_TEST_URL='postgresql://user:password@127.0.0.1:55432/test_db'
export DATABASE_URL="$STATS_TEST_DATABASE_URL"
export TEST_DATABASE_URL="$STATS_TEST_DATABASE_URL"
export PHASE6_LOCAL_DATABASE_URL="$STATS_TEST_DATABASE_URL"
export PYTHONPATH=backend

backend/.venv/bin/python -m alembic upgrade head

# Chạy trên DB trống, chương trình từ chối nếu đã có user/document
backend/.venv/bin/python backend/tests/evaluation/benchmark_document_stats.py \
  > /tmp/benchmark-stats.csv

backend/.venv/bin/python -m pytest -q \
  backend/tests/test_postgresql_activity.py \
  backend/tests/test_phase6_local_permissions.py

psql "$PG_TEST_URL" -v ON_ERROR_STOP=1 \
  -f backend/tests/evaluation/rls_read_demo.sql
```

Lưu ý:
- Benchmark chỉ chạy trên localhost và DB trống.
- `rls_read_demo.sql` cần quyền tạo role; file tự `ROLLBACK`.
- Không trỏ các lệnh này vào DB sản xuất.

---

## 11. Migration, triển khai và quay lui

### 11.1. Điều kiện trước khi chạy

- **Sao lưu** DB hoặc xác nhận cơ chế khôi phục.
- **Đúng revision:** kiểm tra `alembic current`; migration này nối từ `b7d8e9f0a1b2`.
- **Extension:** PostgreSQL có sẵn `vector`, `unaccent`, `pg_trgm`, `btree_gist` và quyền cài phần mở rộng còn thiếu.
- **Quyền:** role chạy migration đủ quyền tạo function, trigger, materialized view, index, extension.
- **Quyền đọc MV:** nếu role API/read-only được cấp riêng, phải cấp lại sau khi tạo lại view.
- **Cửa sổ bảo trì:** thêm cột + constraint GiST + drop/create MV sẽ khóa bảng; dự trù thời gian.
- **Dừng writer cũ:** tạm dừng backend/scheduler cũ để tránh double count (backend cũ tự cộng stats + trigger mới cũng cộng).

### 11.2. Các bước triển khai

1. Dừng backend và scheduler cũ.
2. Chạy từ gốc dự án với `DATABASE_URL` đúng:

   ```sh
   backend/.venv/bin/python -m alembic upgrade head
   backend/.venv/bin/python -m alembic current
   ```

   Phải thấy `d4e5f6a7b8c9` (head).
3. Kiểm tra đối tượng mới:

   ```sql
   SELECT proname FROM pg_proc
   WHERE proname IN ('apply_document_activity', 'refresh_document_stats',
                     'owned_or_group_documents');

   SELECT tgname FROM pg_trigger
   WHERE tgname = 'trg_document_activity';

   SELECT indexname FROM pg_indexes
   WHERE tablename = 'community_subject_stats';
   ```

4. Khởi động backend phiên bản mới.
5. Chạy smoke test: một lượt xem, một chia sẻ, kiểm tra `document_stats`; gọi `SELECT refresh_document_stats();`; kiểm tra danh sách khoa/môn.
6. Cấp lại quyền đọc MV nếu cần.
7. Chạy `SELECT refresh_document_stats();` một lần để đối soát (tùy dữ liệu hiện có; chỉ tài liệu có log trong 48h được tính lại).

### 11.3. Quay lui

```sh
backend/.venv/bin/python -m alembic downgrade b7d8e9f0a1b2
```

Sau đó chạy lại backend phiên bản cũ.

**Những gì downgrade làm:**

- Khôi phục công thức MV cũ (`avg(avg_stars)`).
- Xóa `refresh_document_stats`, `owned_or_group_documents`, `apply_document_activity`.
- Xóa trigger, constraint, cột `dedup_window`.
- Giữ extension `btree_gist` (có thể nơi khác đang dùng; không drop để an toàn).

**Những gì downgrade không thể hoàn tác:**

- Dữ liệu `dedup_window` đã mất.
- Các bộ đếm đã cập nhật không tự trở về giá trị cũ.
- Dữ liệu lịch sử ngoài 48 giờ không tự được tính lại.
- Nếu đã chạy backend mới ghi log, log vẫn còn nhưng logic cũ có thể tính khác.

### 11.4. Giám sát sau triển khai

- **Job refresh:** log số tài liệu cập nhật; cảnh báo nếu `NULL` (bận) liên tục hoặc thời gian chạy tăng.
- **Trigger:** theo dõi lỗi transaction trên `download_logs`.
- **MV:** theo dõi thời gian refresh, lỗi `CONCURRENTLY`, độ trễ dữ liệu.
- **Lệch số liệu:** so sánh `document_stats` với `download_logs` định kỳ bằng câu đối soát.
- **Đếm trùng:** kiểm tra hai dòng `download_logs` có khoảng giao nhau (constraint không cho phép, nhưng dữ liệu cũ có thể còn).
- **Double count:** kiểm tra ngay sau deploy xem `view_count` có tăng gấp đôi so với số log không.

### 11.5. Checklist dán vào ghi chú bảo vệ

- [ ] Đã sao lưu / có phương án khôi phục.
- [ ] Đã xác nhận revision hiện tại và head mới.
- [ ] Đã có extension `btree_gist` và quyền.
- [ ] Đã dừng writer cũ.
- [ ] Đã chạy migration và `alembic current` đúng.
- [ ] Đã kiểm tra trigger, function, MV, unique index.
- [ ] Đã chạy smoke test xem/tải/chia sẻ/rating.
- [ ] Đã biết lệnh downgrade và giới hạn của nó.
- [ ] Đã phân công người theo dõi job/trigger/MV sau deploy.

---

## 12. Thuật ngữ

| Thuật ngữ | Giải thích ngắn |
|---|---|
| **N+1** | Lỗi hiệu năng: 1 câu lấy danh sách rồi N câu nữa cho từng phần tử; số câu SQL tăng theo N. |
| **Set-based** | Xử lý cả tập dữ liệu trong một câu SQL (JOIN, GROUP BY, FILTER) thay vì lặp từng dòng. |
| **Race condition** | Hai tiến trình/transaction cùng đọc trạng thái rồi cùng ghi, kết quả phụ thuộc thứ tự. |
| **Lost update** | Hai transaction cùng đọc một giá trị, cùng ghi đè; một cập nhật bị mất. |
| **Idempotent** | Chạy lại nhiều lần cho cùng kết quả (ví dụ `ON CONFLICT DO NOTHING`). |
| **UPSERT** | Insert nếu chưa có, update nếu đã có (`INSERT ... ON CONFLICT DO UPDATE`). |
| **`FILTER (WHERE ...)`** | Cổng lọc cho aggregate: chỉ đếm/tính các dòng thỏa điều kiện. |
| **Trigger** | Hàm PostgreSQL tự chạy khi có sự kiện trên bảng (INSERT/UPDATE/DELETE). |
| **Statement-level trigger** | Trigger chạy một lần cho cả câu lệnh, không phải từng dòng. |
| **Transition table** | Bảng tạm `new_activity` chứa các dòng vừa chèn, dùng trong trigger statement-level. |
| **PL/pgSQL** | Ngôn ngữ thủ tục của PostgreSQL, dùng để viết function/trigger. |
| **Exclusion constraint** | Ràng buộc cấm hai dòng thỏa một điều kiện (ví dụ hai khoảng giao nhau). |
| **`tstzrange`** | Kiểu dữ liệu khoảng thời gian có múi giờ, ví dụ `[10:00, 10:30)`. |
| **`[start, stop)`** | Nửa mở: gồm đầu, không gồm cuối. |
| **GiST** | Nhóm chỉ mục tổng quát, hỗ trợ tìm kiếm khoảng, hình học, văn bản... |
| **`btree_gist`** | Extension giúp GiST so sánh bằng (`=`) trên kiểu số/chuỗi. |
| **Partial constraint/index** | Ràng buộc/index chỉ áp dụng cho các dòng thỏa `WHERE`. |
| **Advisory lock** | Khóa do ứng dụng tự đặt tên/số, không khóa bảng; dùng để ngăn job chạy chồng. |
| **`pg_try_advisory_xact_lock`** | Thử lấy khóa; không chờ; tự nhả khi transaction kết thúc. |
| **`xmin`** | Cột hệ thống: mã transaction đã tạo phiên bản hiện tại của dòng. |
| **Compare-and-swap** | Chỉ ghi nếu giá trị/phiên bản chưa bị thay đổi kể từ lúc đọc. |
| **Materialized view (MV)** | View có lưu kết quả vật lý; đọc nhanh nhưng phải refresh để cập nhật. |
| **`REFRESH ... CONCURRENTLY`** | Làm mới MV mà không chặn người đọc; cần unique index. |
| **Unique index** | Chỉ mục duy nhất; `CONCURRENTLY` dựa vào nó để nhận diện dòng. |
| **`STABLE`** | Hàm chỉ đọc, kết quả nhất quán trong một câu lệnh. |
| **`SECURITY INVOKER`** | Hàm chạy bằng quyền của người gọi. |
| **`SECURITY DEFINER`** | Hàm chạy bằng quyền của người tạo; có thể bỏ qua quyền caller. |
| **`SETOF documents`** | Hàm trả về một tập dòng có cấu trúc như bảng `documents`. |
| **RLS** | Row-Level Security: PostgreSQL tự lọc dòng theo chính sách, cần role/identity. |
| **MVCC / READ COMMITTED** | Cơ chế đa phiên bản; mỗi transaction thấy ảnh chụp dữ liệu theo mức cô lập. |
| **Source of truth** | Nguồn dữ liệu gốc đáng tin nhất; ở đây là `download_logs`. |
| **Backfill** | Nạp/tính bù dữ liệu lịch sử còn thiếu. |
| **Double counting** | Một sự kiện bị cộng hai lần (ví dụ backend cũ + trigger mới). |
| **Grant** | Quyền truy cập đối tượng DB (SELECT, EXECUTE, ...). |
| **Vertical slice** | Một nhóm thay đổi cùng phục vụ một luồng, dễ test và kể chuyện chung. |

---

## 13. Lộ trình học và tự kiểm tra

### 13.1. Lộ trình 90 phút

| Phút | Nội dung |
|---:|---|
| 0–10 | Đọc mục 0–2: bối cảnh, ba bài toán, tiêu chí chọn. |
| 10–25 | Thay đổi 1 (chống trùng): hiểu race, GiST, khoảng thời gian, ví dụ 10:00/10:15/10:30. |
| 25–40 | Thay đổi 2 (trigger): hiểu lost update, statement-level, `new_activity`, `unique_viewers`. |
| 40–55 | Thay đổi 3 (refresh): hiểu N+1, cửa sổ 48h, advisory lock, `xmin`. |
| 55–70 | Thay đổi 4 (visibility): hiểu đa bản sao, `SECURITY INVOKER`, phạm vi hàm. |
| 70–80 | Thay đổi 5 (MV): hiểu công thức 1,4, `REFRESH CONCURRENTLY`, đánh đổi trễ. |
| 80–90 | Đọc mục 8–10: tổng hợp, hiểu lầm, benchmark, cách trả lời hội đồng. |

### 13.2. Mười câu tự kiểm tra (có đáp án)

**1. Vì sao đoạn check-then-insert cũ bị trùng lượt xem?**
Vì hai transaction cùng chạy `SELECT` trước khi một trong hai kịp `INSERT`, nên cùng thấy "chưa có"; sau đó cả hai `INSERT`.

**2. Hai khoảng `[10:00, 10:30)` và `[10:30, 11:00)` có bị coi là trùng không?**
Không. Chúng chỉ tiếp giáp; `&&` không đúng vì không có điểm chung.

**3. Vì sao cần `btree_gist`?**
Vì `EXCLUDE USING gist` so sánh `document_id`, `user_id`, `action` bằng `=`; GiST cần extension này để hiểu phép bằng trên kiểu số/chuỗi.

**4. Trigger chạy bao nhiêu lần khi chèn 100 log?**
Một lần cho cả câu lệnh (statement-level), với `new_activity` chứa cả 100 dòng; hàm nhóm theo `document_id`.

**5. Vì sao `unique_viewers` không tăng ngay khi có người xem mới?**
Vì trigger không kiểm tra lịch sử người đó đã xem chưa; khi đã có dòng stats, nó không biết đó có phải người mới. Số chính xác có sau refresh.

**6. Cửa sổ 48 giờ trong refresh để làm gì?**
Để chọn tài liệu "đang hoạt động" cần cập nhật. Khi đã chọn, hàm đếm toàn bộ lịch sử của tài liệu, không chỉ 48 giờ.

**7. `WHERE ds.xmin = (...)` bảo vệ điều gì?**
Nếu dòng `document_stats` đã bị trigger cập nhật trong lúc refresh đang chạy, `xmin` đổi; refresh bỏ qua dòng đó để không ghi đè lượt mới.

**8. Vì sao 96,2% không chứng minh hàm DB nhanh hơn SQL theo lô?**
Vì 96,2% là A (vòng lặp Python) so với C (hàm DB). B (SQL theo lô từ backend) cũng đạt ~8,2 ms, gần bằng C. Phần thắng chủ yếu là bỏ N+1.

**9. Hàm `owned_or_group_documents` có phải RLS không?**
Không. Nó là hàm lọc ứng dụng; ai có quyền SQL trực tiếp vẫn có thể viết query khác. RLS cần role/identity và chính sách ở tầng bảng.

**10. Vì sao MV cho 1,4 thay vì 3,0?**
Vì tính theo từng phiếu: `(5 + 9×1) / (1 + 9) = 1,4`. Công thức cũ lấy trung bình của hai tài liệu `(5 + 1) / 2 = 3,0`.

### 13.3. Năm câu bẫy nên chuẩn bị

**1. "Vậy sao không đưa toàn bộ xuống DB?"**
Vì file I/O, gọi AI, phân trang động, quy trình nhiều bước không phù hợp; đưa hết sẽ tạo "fat database" khó test, khó rollback.

**2. "Nếu deploy lên DB đang chạy thì sao?"**
Phải dừng writer cũ để tránh double count; sao lưu; chấp nhận khóa bảng khi thêm constraint/MV; có kế hoạch downgrade và biết mất gì.

**3. "Trigger có làm chậm ghi không?"**
Statement-level vài lệnh cho cả lô, không phải từng dòng; đổi lại là bộ đếm luôn đúng và không cần code Python.

**4. "MV trễ 1 giờ có sao không?"**
Với màn hình duyệt khoa/môn, chấp nhận được; không dùng cho số liệu real-time. Nếu cần real-time, đổi sang bảng + trigger và chịu chi phí ghi cao hơn.

**5. "Vì sao chọn `xmin` mà không dùng khóa dòng?"**
`xmin` cho phép phát hiện dòng đã đổi mà không giữ khóa lâu; là compare-and-swap. Khóa dòng (`SELECT FOR UPDATE`) sẽ chặn trigger/ghi trong suốt lúc refresh, lâu hơn.

---

## 14. Prompt cho NotebookLM

### 14.1. Prompt dán vào "Customize" của Audio Overview

```text
Tạo một tập audio bằng tiếng Việt, dài 15–20 phút, để dạy lại tài liệu này cho sinh viên năm 3 đang bảo vệ đồ án cơ sở về thư viện số.

Hãy kể như một câu chuyện: bắt đầu từ một lượt xem tài liệu, chỉ ra lỗi cũ, rồi giải thích 5 thay đổi trong migration d4e5f6a7b8c9. Với mỗi thay đổi, nêu rõ: (1) trước khi tách làm gì, (2) vì sao sai hoặc chậm, (3) sau khi tách làm gì, (4) đánh đổi.

Dùng đúng các ví dụ trong tài liệu:
- 10:00 / 10:15 / 10:30 cho chống trùng;
- 1 phiếu 5 sao + 9 phiếu 1 sao cho rating 1,4 so với 3,0;
- 601 câu SQL so với 1 câu, 218,6 ms so với khoảng 8,3 ms;
- nhấn mạnh 96,2% là nhờ bỏ vòng lặp N+1, không phải vì hàm DB nhanh hơn SQL theo lô.

Giải thích thuật ngữ mới bằng lời thường: trigger, materialized view, advisory lock, xmin, GiST, exclusion constraint, SECURITY INVOKER. Không đọc code nguyên văn, không bịa số liệu ngoài tài liệu. Sau mỗi phần tóm tắt 3 ý; cuối tập đặt 5 câu hỏi tự kiểm tra. Giọng gần gũi, có nhịp, tránh quảng cáo.
```

### 14.2. Prompt dán vào chat để NotebookLM dạy theo chặng

```text
Bạn là gia sư cơ sở dữ liệu. Chỉ dùng tài liệu nguồn, không bịa thêm.

Hãy dạy tôi theo 5 chặng, mỗi lần chỉ một chặng:
1. Bối cảnh + vì sao chọn đúng 5 thay đổi.
2. Chống trùng lượt xem (dedup_window + exclusion constraint).
3. Trigger cập nhật thống kê + hàm refresh_document_stats.
4. Hàm owned_or_group_documents.
5. Materialized view community_subject_stats + benchmark + đánh đổi.

Ở mỗi chặng: giải thích bằng ẩn dụ, trình bày trước/sau, đưa một ví dụ số; sau đó hỏi tôi đúng 1 câu kiểm tra và chờ tôi trả lời. Nếu tôi sai, chỉ ra lỗi và trích mục tài liệu; chỉ sang chặng tiếp khi tôi hiểu. Không đưa đáp án trước.

Khi tôi hỏi "tại sao", trả lời theo 3 tầng: 1 câu ngắn — 1 đoạn — ví dụ số hoặc đoạn SQL liên quan.

Cuối khóa, cho tôi 10 câu trắc nghiệm + 3 câu tự luận, chấm điểm và giải thích, ghi rõ mục tài liệu cho từng câu.
```

### 14.3. Prompt tạo bộ câu hỏi ôn tập

```text
Tạo 20 câu hỏi ôn tập chỉ từ tài liệu nguồn:
- 12 câu trắc nghiệm (4 lựa chọn);
- 4 câu đúng/sai, yêu cầu giải thích vì sao;
- 4 câu tự luận ngắn.

Mỗi câu ghi mức độ dễ / trung bình / khó và trích mục tài liệu. Để đáp án ở cuối, kèm giải thích ngắn.

Tập trung vào: race condition, exclusion constraint, trigger statement-level, unique_viewers, N+1, xmin, advisory lock, SECURITY INVOKER, materialized view, REFRESH CONCURRENTLY, đánh đổi và giới hạn của từng thay đổi.
```

### 14.4. Prompt đóng vai hội đồng phản biện

```text
Đóng vai hội đồng phản biện đồ án cơ sở ngành Cơ sở dữ liệu. Hỏi tôi 12 câu khó, mỗi câu tiếp nối câu trước. Ưu tiên các câu:

- Vì sao chỉ chọn 5 thay đổi?
- Vì sao không dùng RLS?
- 96,2% có đáng tin không?
- Trigger có làm chậm ghi không?
- Materialized view trễ 1 giờ có chấp nhận được không?
- Nếu deploy lên DB đang chạy thì sao?
- Downgrade mất những gì?
- Vì sao không dùng unique index hoặc Redis để chống trùng?
- Vì sao hàm trả về SETOF documents?
- Vì sao dùng count(d.id) thay vì count(DISTINCT d.id)?

Sau khi tôi trả lời, cho điểm 1–5, chỉ ra điểm yếu, gợi ý câu trả lời chuẩn dựa trên tài liệu. Không bịa thêm số liệu ngoài tài liệu.
```

### 14.5. Prompt đào sâu một mục

```text
Chỉ dùng tài liệu nguồn. Hãy đào sâu riêng mục [điền số mục, ví dụ 5 - hàm refresh_document_stats].

Giải thích như thể tôi chưa biết SQL nâng cao:
1. Vẽ luồng bằng chữ.
2. Giải thích từng mệnh đề SQL liên quan.
3. Nêu 3 ưu điểm và 3 nhược điểm.
4. Đưa một ví dụ số.
5. Đặt một câu hỏi bẫy hội đồng và hướng trả lời.
```

### 14.6. Lưu ý khi upload

- File này là Markdown. Nếu NotebookLM không nhận `.md`, đổi tên thành `.txt`, paste vào Google Docs rồi upload, hoặc xuất PDF.
- Nên upload **file này** làm nguồn chính. Có thể thêm các file gốc để đối chiếu:
  - `alembic/versions/d4e5f6a7b8c9_document_activity.py`
  - `docs/04-co-so-du-lieu/thong-ke-va-tuong-tac.md`
  - `docs/04-co-so-du-lieu/thu-nghiem-thong-ke.md`
  - `docs/04-co-so-du-lieu/phan-chia-backend-postgresql.md`
  - `backend/tests/test_postgresql_activity.py`
- Để tạo Audio Overview: vào notebook → Sources → chọn file này → Audio Overview → Customize → dán prompt 14.1.
- Để NotebookLM dạy từng bước: mở Chat → dán prompt 14.2.
- Để kiểm tra lại trước khi bảo vệ: dùng prompt 14.3 và 14.4.

---

## 15. Tóm tắt một trang

- **5 thay đổi:** chống trùng bằng khoảng thời gian; trigger cộng stats; hàm refresh thay N+1; hàm visibility dùng chung; MV khoa/môn đúng công thức.
- **Vì sao chọn 5:** tạo thành một lát cắt dọc quanh `download_logs → document_stats → visibility → community stats`; đúng đắn/đồng thời, hiệu năng, tái sử dụng đều rõ; test và rollback được; không đụng file I/O hay orchestration.
- **Kết quả chính:** 100 tài liệu: 218,6 ms → ~8,3 ms; 601 câu → 1 câu. Bản tích hợp: 10 / 100 / 400 tài liệu tương ứng ~4,4 / 10,0 / 28,9 ms.
- **Điều đáng nhớ nhất:** phần thắng lớn đến từ bỏ N+1, không phải từ việc đặt SQL trong DB. Hàm DB thêm giá trị ở tập trung công thức, khóa và chống ghi đè.
- **Giá phải trả:** trigger ẩn logic, `unique_viewers` trễ, refresh trễ 1 giờ, MV trễ 1 giờ, cần `btree_gist`, cần dừng writer cũ khi deploy, rollback không khôi phục bộ đếm.
- **Câu chốt:** "DB giữ luật dữ liệu, Python giữ luật ứng dụng."

