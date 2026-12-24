---
title: Cải tiến chức năng xóa vĩnh viễn tài liệu và giải tán nhóm
sidebar_label: Xóa vĩnh viễn và giải tán nhóm
sidebar_position: 11
---

# Cải tiến chức năng xóa vĩnh viễn tài liệu và giải tán nhóm

**Tóm tắt.** Trong phiên bản cũ, khi một thành viên lưu tài liệu nhóm về kho cá nhân để sử dụng sau này, tác vụ giải tán lại có thể đưa chính bản đã lưu vào thùng rác. Một rủi ro khác xuất hiện trong quá trình xóa vĩnh viễn. Backend có thể gỡ tệp trước khi PostgreSQL xác nhận xóa bản ghi. Nếu giao dịch thất bại, người dùng vẫn nhìn thấy tài liệu nhưng có thể không mở được nội dung.

Giải pháp tách ba quyết định. **Bản nào được giữ? Ai còn quyền mở bản đó? Khi nào có thể gỡ tệp dùng chung?** PostgreSQL xử lý trạng thái, thời hạn, quan hệ phụ thuộc và phân loại tài liệu trong giao dịch. FastAPI xác thực người dùng, cấp nội dung theo quyền và điều phối việc dọn tệp sau khi giao dịch thành công. Thiết kế dùng lại các bảng và quan hệ hiện có.

Báo cáo đối chiếu mã cũ tại Git `cd084d76` với mã trong workspace có migration `e5f6a7b8c9d0`. Các tình huống minh họa dùng tên và dữ liệu giả định. Phần kiểm thử ghi riêng kết quả đã quan sát trong môi trường thử nghiệm. Chưa có bằng chứng để kết luận từng xảy ra mất tệp trên môi trường thật.

- [Đặc tả nghiệp vụ, phân quyền và các ví dụ có mốc giờ](../05-tinh-nang/09-thung-rac-va-giai-tan-nhom.md)
- [Đề cương slide, lời trình bày, kịch bản demo và câu hỏi phản biện](./de-cuong-slide-xoa-va-giai-tan.md)

## 1. Bối cảnh và bài toán

### 1.1. Một tệp có thể có nhiều bản tài liệu

An tải `CSDL.pdf` vào nhóm Ôn thi. Bình lưu tài liệu về kho cá nhân. Sau đó, một bản được duyệt để công bố trên thư viện cộng đồng. Để minh họa, giả sử hệ thống dùng chung tệp vật lý cho cả ba bản.

```mermaid
flowchart LR
    G["G101 · Bản nhóm do An tải lên"] -->|Bình lưu| P["P202 · Bản cá nhân của Bình"]
    G -->|Được duyệt| C["C303 · Bản công khai"]
    G -.-> K[("Tệp K trên kho lưu trữ")]
    P -.-> K
    C -.-> K
    V["V4 · Phiên bản của tài liệu khác"] -.-> K
```

Mũi tên liền mô tả nguồn gốc nghiệp vụ. Mũi tên đứt mô tả nơi lưu nội dung. Các ký hiệu G, P, C và V chỉ dùng để dễ đọc. Khóa chính trong hệ thống là số nguyên. Việc một phiên bản khác cũng trỏ tới K là tình huống dùng để kiểm tra an toàn khi dọn tệp.

| Đối tượng | Dữ liệu quyết định | Câu hỏi cần trả lời khi xóa G101 |
|---|---|---|
| Bản tài liệu | `documents.id`, `workspace_id`, `owner_id`, `is_public` | Xóa ID nào, giữ bản của ai? |
| Nguồn gốc | `source_document_id`, hồ sơ `community_submissions` | Khi mất nguồn, bản đã lưu và bản được duyệt có tiếp tục tồn tại? |
| Quyền truy cập | Trạng thái xóa, phạm vi URL, thành viên và quyền hiện tại | Liên kết cũ của nhóm có còn trả nội dung? |
| Dữ liệu lưu trữ | `file_path`, `thumbnail_path`, `markdown_path`, `document_versions.file_path` | Có bản hay phiên bản nào còn sử dụng từng tệp? |

Sau khi giải tán, Bình phải tiếp tục mở được P202, độc giả vẫn xem được C303, còn đường dẫn của G101 phải ngừng phục vụ. Nếu xóa tệp K ngay khi xóa G101, cả ba yêu cầu không thể đồng thời được đáp ứng. Nếu chỉ ẩn G101 trên giao diện nhưng vẫn phục vụ K qua URL công khai, người giữ đường dẫn cũ vẫn có thể lấy nội dung.

### 1.2. Phạm vi khảo sát

Luồng được lần theo từ thao tác trên giao diện, router FastAPI, service, tác vụ APScheduler, mô hình SQLAlchemy đến khóa ngoại và tệp trên máy chủ cục bộ (hoặc kho lưu trữ backup/R2 trong phương án minh hoạ triển khai thực tế sau này). Đồ thị Graphify giúp xác định các điểm gọi chung giữa xóa thủ công và xóa theo lịch. Điều kiện lọc, thứ tự `commit` và hành vi khi lỗi được đối chiếu lại từ mã nguồn, migration và kiểm thử.

Báo cáo tập trung vào thùng rác cá nhân, thùng rác nhóm, giải tán nhóm, các bản liên quan và thu hồi đường dẫn. Việc xóa tài khoản, chính sách lưu bản sao lưu hạ tầng và xóa tất cả bản sao trên thiết bị người dùng nằm ngoài luồng này.

## 2. Hệ thống cũ hoạt động ra sao và gặp vấn đề gì?

### 2.1. Xóa tệp trước khi biết kết quả giao dịch

Trong `backend/app/services/document_service.py`, hàm cũ `permanently_delete_document` tập hợp tài liệu và tệp con, rồi gọi `remove_file_if_unreferenced` cho các đường dẫn. Router gọi `db.commit()` sau khi hàm hoàn tất. Tác vụ `cleanup_deleted_documents` trong `backend/app/jobs/scheduler.py` cũng thực hiện thao tác với tệp trước khi xác nhận giao dịch.

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant A as FastAPI cũ
    participant S as Kho tệp
    participant D as PostgreSQL
    U->>A: Xóa vĩnh viễn
    A->>D: Kiểm tra đường dẫn ở các tài liệu khác
    D-->>A: Không thấy bản khác trong phạm vi truy vấn
    A->>S: Gỡ tệp K
    S-->>A: Đã gỡ
    A->>D: Xóa dữ liệu và xác nhận giao dịch
    D-->>A: Một ràng buộc chặn thao tác
    A->>D: Rollback
    Note over S,D: Bản ghi trở lại, kho tệp không tự phục hồi K
```

Đây là **kịch bản lỗi có thể xảy ra**. PostgreSQL có thể hoàn tác lệnh xóa các dòng trong cùng giao dịch. Lệnh gỡ tệp trên ổ đĩa hoặc qua API kho đối tượng thuộc một hệ thống khác. Hai chiều sai lệch đều gây hậu quả.

| Tình huống | Kết quả có thể thấy | Hậu quả |
|---|---|---|
| Gỡ tệp thành công, xóa dữ liệu thất bại | Bản ghi còn, tệp đã mất | Khôi phục tài liệu từ thùng rác cũng không lấy lại được nội dung |
| Gỡ tệp thất bại, lỗi bị bỏ qua, DB xóa thành công | Mất bản ghi dùng để tìm đường dẫn cần dọn | Tệp chiếm dung lượng, việc thử lại thiếu đầu mối |
| Truy vấn không xét đường dẫn của phiên bản | Tệp hiện tại ít được tham chiếu nhưng lịch sử còn dùng | Có thể gỡ nhầm nội dung lịch sử, hoặc bỏ sót tệp chỉ xuất hiện trong lịch sử |
| Đường dẫn vẫn được phục vụ công khai | ID đã mất nhưng URL trực tiếp còn dùng được | Quyền truy cập có thể kéo dài ngoài thời hạn mong muốn |

**Bằng chứng về giới hạn của rollback.** [Thử nghiệm PA3](./kiem-thu-pa3-xoa-tai-lieu.md) trên schema cũ dựng một tài liệu có năm phiên bản và một lượt yêu thích. Hàm thử xóa năm phiên bản, sau đó khóa ngoại của lượt yêu thích chặn lệnh xóa tài liệu. Sau rollback, số hàng phiên bản trở về năm. Thử nghiệm chỉ quan sát PostgreSQL, sử dụng dữ liệu mẫu và hàm thử riêng. Nó chứng minh khả năng hoàn tác các hàng trong DB, chưa kiểm chứng việc phục hồi tệp thật.

### 2.2. Hạn khôi phục phụ thuộc vào lần chạy tác vụ

Luồng khôi phục cũ kiểm tra tài liệu đang nằm trong thùng rác rồi đặt lại `is_deleted` và `deleted_at`. Tác vụ chạy lúc 00:10 mới tìm các dòng có ngày xóa cũ hơn ngưỡng 30 ngày. Hai điểm kiểm tra không cùng trả lời câu hỏi tài liệu có còn được phép khôi phục tại thời điểm yêu cầu hay không.

Giả sử tài liệu vào thùng rác lúc **10:00 ngày 01/03**, dùng cùng múi giờ UTC trong toàn bộ ví dụ. Hạn 720 giờ rơi vào **10:00 ngày 31/03**.

| Mốc | Luồng cũ | Yêu cầu mới |
|---|---|---|
| 31/03 lúc 00:10 | Tác vụ chưa chọn tài liệu vì chưa đủ 30 ngày | Vẫn có quyền khôi phục |
| 31/03 lúc 09:59 | Bản ghi còn trong thùng rác | Có thể khôi phục |
| 31/03 lúc 10:00 | Bản ghi còn, thao tác cũ có thể thành công | Từ chối ngay tại mốc hết hạn |
| 31/03 lúc 15:00 | Người dùng có thể tận dụng khoảng trễ của tác vụ | Vẫn từ chối, kể cả khi tác vụ đang dừng |
| 01/04 lúc 00:10 | Lượt quét kế tiếp mới có thể dọn | Dọn các dòng đủ điều kiện nếu tác vụ chạy thành công |

Trong ví dụ này khoảng trễ là 14 giờ 10 phút. Đây là phép tính từ lịch giả định, không phải số liệu đo độ trễ của hệ thống.

### 2.3. Khi nhóm giải tán, bản được lưu lại có thể bị xóa mềm

Hàm cũ `dissolve_workspace` trong `backend/app/jobs/scheduler.py` chỉ lấy các tài liệu nhóm có `is_deleted = false`. Với mỗi tài liệu G, hàm tìm những dòng có `workspace_id IS NULL` và `source_document_id = G.id`.

1. Nếu có kết quả, hàm đặt `is_deleted = true` và ghi lại ngày xóa trên **các bản tìm được**. Bản cá nhân đã lưu bị chuyển vào thùng rác. Một bản vốn đã ở đó có thể bị tính lại thời hạn. Điều kiện tìm kiếm cũng thiếu bước loại bản công khai.
2. Nếu không có kết quả, hàm thử tạo bản tại `storage/orphaned/{workspace_id}` và đánh dấu `is_orphaned`. Tác vụ riêng xử lý các bản mồ côi sau 10 ngày. Người tải lên chưa có đường dẫn nghiệp vụ rõ ràng để lấy lại bản chưa lưu trong thùng rác cá nhân.
3. Hàm đánh dấu xóa tài liệu nhóm, dọn thành viên và lời mời, sau đó đánh dấu xóa nhóm. Các tài liệu đã nằm trong thùng rác nhóm bị bỏ qua ngay ở bước chọn ban đầu.

Ví dụ An chia sẻ tài liệu từ kho cá nhân vào nhóm. Quan hệ lúc này là `G.source_document_id = P.id`. Truy vấn cũ tìm theo chiều ngược lại nên có thể kết luận chưa có bản cá nhân. So sánh theo tên hoặc mã băm cũng không chứng minh được một tài liệu là bản đã lưu của chính G.

### 2.4. Khoảng chờ 24 giờ chưa bảo vệ đủ dữ liệu

| Điểm khảo sát ở bản cũ | Vấn đề | Tình huống minh họa |
|---|---|---|
| Router yêu cầu giải tán gán lại thời điểm hiện tại cộng 24 giờ | Gửi lặp có thể đẩy lùi hạn và gửi lại thông báo | Mạng chậm, chủ nhóm bấm lần thứ hai |
| Chưa có luồng hủy và cơ chế khóa ghi thống nhất | Thành viên khó dự đoán dữ liệu nào sẽ được bàn giao | Một người sửa gói trong khi người khác chuẩn bị lưu |
| Lưu vào kho cá nhân chỉ yêu cầu là thành viên | Quyền chỉ xem có thể tạo bản riêng | Thành viên gọi API trực tiếp dù giao diện có ẩn nút |
| Lưu gói chưa sao chép đủ các tệp con | Có thể tồn tại vỏ gói mà thiếu nội dung | Tiêu đề xuất hiện trong kho cá nhân nhưng không mở được các tệp |
| Kiểm tra người tải lên trước khi xét tư cách thành viên ở đường đọc | Danh tính người đăng có thể bị hiểu thành quyền truy cập lâu dài | An đã rời nhóm nhưng tên An vẫn nằm ở `owner_id` |
| Phục vụ trực tiếp `/storage` hoặc đường dẫn đối tượng | Kiểm tra quyền theo ID có thể bị bỏ qua | Người dùng lưu URL từ trước khi bị thu hồi quyền |

### 2.5. Nguyên nhân gốc

Các thao tác cùng làm thay đổi vòng đời tài liệu lại đi qua nhiều đoạn xử lý độc lập. Router khôi phục dựa vào cờ xóa, tác vụ định kỳ dựa vào thời gian, luồng giải tán dựa vào liên kết nguồn một chiều, còn luồng dọn tệp dựa vào một phần các đường dẫn. Từng đoạn có thể cho kết quả hợp lý khi xét riêng. Sai lệch xuất hiện khi một tài liệu đồng thời có bản cá nhân, bản công khai, tệp con, phiên bản cũ và thời hạn khôi phục riêng.

## 3. Ý tưởng cải tiến và lựa chọn kiến trúc

### 3.1. Mục tiêu có thể kiểm chứng

| Mã | Điều kiện phải giữ | Dấu hiệu kiểm tra |
|---|---|---|
| M1 | Chỉ xóa đúng bản thuộc phạm vi và trạng thái cho phép | Một ID sai trong danh sách thao tác thủ công làm cả yêu cầu thất bại |
| M2 | Quyền khôi phục kết thúc sau đúng 720 giờ | API và lệnh cập nhật trực tiếp đều từ chối bản đã hết hạn |
| M3 | Yêu cầu giải tán có một hạn 24 giờ cố định, chủ nhóm được hủy trước hạn | Gửi lặp giữ nguyên hạn, tác vụ cũ không xử lý lịch mới |
| M4 | Bảo toàn bản cá nhân, bản công khai và hạn cũ của tệp đã xóa | So sánh từng ID, người sở hữu, phạm vi và `deleted_at` trước và sau |
| M5 | Không gỡ tệp trước khi giao dịch thành công hoặc trong lúc còn tham chiếu đã biết | Mô phỏng lỗi commit, đường dẫn dùng chung, phiên bản còn tồn tại và khóa đang bận |
| M6 | Lỗi kho tệp không cản trở việc thu hồi bản đã xóa | URL cũ bị từ chối sau commit, lần đối soát sau nhận diện được tệp còn dư |
| M7 | Không tạo bảng hay quan hệ mới | So sánh bảng, cột, chỉ mục và hai đầu của các khóa ngoại trước và sau migration |

### 3.2. Các phương án đã cân nhắc

| Phương án | Lợi ích | Hạn chế và quyết định |
|---|---|---|
| Dồn điều kiện vào một service Python | Dễ áp dụng cho các router hiện có | Một tác vụ mới hoặc câu lệnh cập nhật trực tiếp có thể bỏ qua điều kiện. Dùng service để điều phối và đưa các ràng buộc dữ liệu quan trọng vào DB |
| Gọi kho tệp ngay bên trong giao dịch | Biết kết quả gỡ tệp trước khi trả lời | Lỗi mạng giữ giao dịch lâu, rollback SQL vẫn không phục hồi được tệp. Loại phương án này |
| Ghi nhiệm vụ dọn tệp vào một bảng hàng đợi cùng giao dịch | Theo dõi lần thử, lỗi và tuổi từng nhiệm vụ, giảm nhu cầu quét toàn kho | Cần nơi lưu nhiệm vụ bền vững. Phương án thêm bảng vượt giới hạn đã chốt |
| Sau commit, thử dọn theo đường dẫn vừa thu được và định kỳ đối soát kho với DB | Không thêm bảng, xử lý được cả trường hợp tiến trình dừng sau commit | Chọn phương án này. Phải trả chi phí liệt kê đối tượng, truy vấn tham chiếu và vận hành tác vụ định kỳ |

Việc đổi thứ tự chấp nhận một sai lệch có thể sửa được. Khi kho tệp lỗi, hệ thống có thể tạm thời giữ dư một tệp mà ứng dụng đã ngừng cấp quyền. Lần quét sau có thể phát hiện lại tệp đó. Ngược lại, nếu tệp cần thiết đã bị gỡ trước rollback, việc tái tạo nội dung có thể phải dựa vào bản sao lưu.

### 3.3. Ranh giới giữa quy tắc dữ liệu và quy tắc ứng dụng

| Thành phần | Trách nhiệm trong luồng mới | Lý do |
|---|---|---|
| PostgreSQL | Kiểm tra dòng thuộc kho nào, vai trò theo dữ liệu thành viên, trạng thái xóa, hạn, con của gói, nguồn và dữ liệu phụ thuộc. Khóa và cập nhật trong một giao dịch | Các điều kiện cần được xét trên cùng dữ liệu tại thời điểm thay đổi, dù bên gọi là API hay scheduler |
| FastAPI và service | Xác thực danh tính, lấy ID người dùng từ phiên đăng nhập, kiểm tra truy cập, kiểm tra payload, gọi hàm DB, tạo thông báo, commit, ánh xạ lỗi HTTP | Đây là hợp đồng với người dùng và các dịch vụ bên ngoài |
| APScheduler và dịch vụ lưu trữ | Chọn thời điểm chạy, chia lô, gọi DB kiểm tra lại, đọc và gỡ tệp, ghi log, quét lại khi cần | Thao tác mạng và ổ đĩa có thể chậm hoặc thất bại độc lập với SQL |
| Giao diện | Hiển thị hạn từ máy chủ, trạng thái chờ, quyền thao tác và kết quả | Hỗ trợ người dùng ra quyết định. Yêu cầu cũ hoặc gọi API ngoài giao diện vẫn phải được kiểm tra |

Ví dụ, FastAPI biết người gửi là Bình nhờ xác thực. PostgreSQL kiểm tra Bình còn là thành viên có quyền `full` trên đúng nhóm tại lúc lưu. Sau đó backend tạo bản cá nhân trong giao dịch đang giữ khóa nhóm. Giao diện nhận kết quả và hiển thị “Đã lưu”.

**Giới hạn bảo vệ.** Backend cung cấp `actor` sau khi xác thực. Xóa vĩnh viễn cá nhân dùng `foundation_purge_api` gọi hàm `SECURITY DEFINER` là `personal_apply_trash`. Role này chỉ dành cho backend tin cậy. Không thể dựa vào tham số `actor` để chứng minh danh tính của người có quyền tùy ý chạy SQL. Xem [kiểm thử tích hợp PA3](./kiem-thu-pa3-xoa-tai-lieu.md).

## 4. Triển khai trong PostgreSQL

### 4.1. Thay đổi nhỏ về cấu trúc, thay đổi rõ về hành vi

Migration `alembic/versions/e5f6a7b8c9d0_document_lifecycle.py` nối sau `d4e5f6a7b8c9`. Migration sửa hai khóa ngoại hiện hữu, cho phép một cột nguồn nhận `NULL`, bổ sung 11 hàm và 15 trigger tính theo từng bảng được gắn. Không thêm bảng, cột, chỉ mục hay cặp quan hệ mới.

| Cột tham chiếu | Trước | Sau | Kết quả khi xóa nguồn |
|---|---|---|---|
| `documents.source_document_id → documents.id` | `NO ACTION` | `ON DELETE SET NULL` | Bản đã lưu được giữ lại và mất liên kết tới ID đã xóa |
| `community_submissions.source_document_id → documents.id` | `NOT NULL` và `ON DELETE CASCADE` | Cho phép `NULL` và `ON DELETE SET NULL` | Hồ sơ đóng góp còn tồn tại, vẫn có thể trỏ tới bản đã xuất bản qua `published_document_id` |

Migration tìm ràng buộc hiện tại rồi gỡ và tạo lại ràng buộc trên đúng cặp cột. Việc này thay đổi hành vi khi xóa nguồn. Vì thế, nhận định “không tạo quan hệ mới” vẫn đi cùng yêu cầu phải chạy migration. Các model ORM được cập nhật tương ứng.

Trong `backend/app/routers/library.py`, truy vấn hồ sơ cho phép nguồn bị thiếu. Khi cần hiển thị tiêu đề, hệ thống có thể dùng tiêu đề bản đã xuất bản hoặc giá trị thay thế. Hồ sơ chờ duyệt thiếu nguồn không còn là ứng viên duyệt hợp lệ. Vì liên kết cũ có thể trở thành `NULL`, hệ thống không thể tái dựng đầy đủ lịch sử nguồn chỉ từ hai khóa ngoại này.

### 4.2. Các hàm và trigger phối hợp như thế nào?

| Hàm PostgreSQL | Nhiệm vụ |
|---|---|
| `trash_deadline` | Cộng 720 giờ vào thời điểm vào thùng rác, cung cấp cùng một cách tính cho API và lịch dọn |
| `guard_restore` | Trigger `protect_restore` trên `documents` chặn khôi phục quá hạn, ngăn thay mốc đã có khi bản vẫn nằm trong thùng rác |
| `guard_workspace` | Trigger `protect_workspace` kiểm tra việc đổi trạng thái và thuộc tính của nhóm đang chờ |
| `guard_group_write` | Trigger `protect_pending_group` kiểm tra cả nhóm trước và sau thay đổi, kể cả khi ghi qua bảng phụ thuộc |
| `group_transition` | Khóa nhóm, xử lý yêu cầu, hủy và kiểm tra quyền lưu |
| `apply_trash` | Thực thi `trash`, `restore`, `purge` và `expire` theo phạm vi, tập ID và trạng thái |
| `purge_document_rows` | Kiểm tra tập bản sẽ mất, thu đường dẫn, xử lý phụ thuộc rồi xóa bản ghi |
| `finish_dissolution` | Kiểm tra lịch còn hiệu lực, phân loại tệp, chuyển hoặc xóa, kết thúc nhóm |
| `document_file_key` | Chuẩn hóa khóa lưu trữ để so sánh đường dẫn có tiền tố, tham số hoặc phần sau dấu `#` |
| `document_file_used` | Tìm tham chiếu từ tài liệu và phiên bản, kể cả bản đã xóa mềm và bản công khai |
| `lock_document_files` | Trigger `protect_storage` trên `documents` và `document_versions` lấy khóa theo đường dẫn khi ghi |

`protect_pending_group` được gắn trên 11 bảng gồm `documents`, `workspace_members`, `workspace_invitations`, `workspace_tags`, `tags`, `folders`, `document_tags`, `folder_tags`, `document_versions`, `notes` và `favorites`. Một ngoại lệ có chủ đích cho phép khóa ngoại xóa liên kết nguồn bằng `SET NULL` khi bản nằm nguyên trong nhóm. Nhờ vậy, xóa nguồn cá nhân không buộc phải xóa bản nhóm đang được giữ.

### 4.3. Luồng thùng rác thống nhất

1. Backend xác định người gửi, phạm vi cá nhân hoặc mã nhóm, danh sách ID và hành động. Danh sách rỗng bị từ chối. Chỉ luồng dọn toàn bộ mới dùng `requested = NULL` với `purge`.
2. `apply_trash` khóa nhóm nếu có, kiểm tra quyền, loại bản công khai, lọc đúng chủ hoặc nhóm và đúng cờ xóa. Các dòng được khóa theo thứ tự ID. Danh sách thủ công được so với số ID **phân biệt** để tránh bỏ qua mục sai phạm vi.
3. Hàm khóa các tệp con, tách tệp đã bị xóa riêng từ trước, loại ID trùng khi người dùng chọn cả cha và con. Một tệp xử lý riêng được tách khỏi gói và kích thước cha được tính lại.
4. Xóa mềm dùng cùng một mốc cho cả đợt. Khôi phục bỏ cờ xóa, ngày xóa và thông tin thùng rác do giải tán. Trigger kiểm tra thời gian thực của DB khi cập nhật từng dòng. Một dòng hết hạn khiến cả giao dịch khôi phục thất bại.
5. Xóa vĩnh viễn thủ công được phép trước khi đủ 30 ngày nếu đúng quyền và tài liệu đã vào thùng rác. Tác vụ `expire` chỉ nhận các dòng đã hết hạn tại lúc xử lý, có thể bỏ qua dòng vừa được khôi phục sau khi scheduler lập danh sách.

Điều kiện thời gian có thể đọc như sau. Đây là biểu thức minh họa cho một dòng đã ở trong thùng rác.

```sql
SELECT id,
       deleted_at,
       trash_deadline(deleted_at) AS purge_at,
       deleted_at IS NOT NULL
         AND clock_timestamp() < trash_deadline(deleted_at) AS con_quyen_khoi_phuc
FROM documents
WHERE is_deleted AND NOT is_public;
```

`purge_at` là kết quả tính khi truy vấn. Không cần thêm cột lưu hạn. Dùng `clock_timestamp()` giúp xét thời gian thực sau khi chờ khóa. Việc mở giao dịch từ trước hạn không tự giữ quyền khôi phục đến lúc cập nhật.

### 4.4. Xử lý dữ liệu phụ thuộc khi xóa vĩnh viễn

`purge_document_rows` chỉ được gọi sau khi xác định tập ID. Hàm chặn trường hợp chuẩn bị xóa cha nhưng còn con chưa phân loại, vì khóa ngoại xóa dây chuyền có thể làm mất cả con. Một bản đang hoạt động chỉ được đưa vào nhánh xóa này khi thuộc nhóm đã được đánh dấu xóa trong giao dịch giải tán.

| Dữ liệu | Xử lý | Lý do |
|---|---|---|
| Tệp gốc, ảnh, Markdown, tệp của các phiên bản | Thu đường dẫn phân biệt trước khi xóa hàng, loại chuỗi rỗng và `__bundle__` | Sau khi xóa, không còn các dòng để tra lại đường dẫn ngay |
| `document_shares` đang chờ | Chuyển sang `withdrawn` và ghi thời điểm phản hồi | Tránh tiếp tục chấp nhận chia sẻ từ một nguồn đã bị thu hồi |
| `notifications` | Bỏ ID và liên kết đến tài liệu bị xóa | Thông báo cũ không tiếp tục dẫn tới nội dung đã mất |
| `document_versions` | Thu đường dẫn rồi xóa lịch sử trong giao dịch | Nếu FK chặn xóa cha thì lịch sử được hoàn tác |
| `favorites`, `notes`, `download_logs` | Giữ lượt yêu thích và ghi chú của tài liệu gốc cá nhân đơn. Giữ thêm nhật ký nếu tài liệu này có lịch sử phiên bản. Các trường hợp khác vẫn dọn theo tập ID | Tham chiếu được giữ có thể khiến cả yêu cầu xóa trả 409 |
| Nhãn liên kết, thống kê, đánh giá và dữ liệu lập chỉ mục gắn với bản bị xóa | Dùng các quy tắc xóa dây chuyền sẵn có | Giải phóng dữ liệu chỉ thuộc bản bị xóa |
| Bản cá nhân và hồ sơ đóng góp có nguồn bị xóa | Đặt liên kết nguồn thành `NULL` | Bản độc lập và hồ sơ duyệt tiếp tục tồn tại |

Với một gói nguồn đã được duyệt, nếu bản công khai là `__bundle__` nhưng thiếu tệp con công khai độc lập, hàm từ chối xóa nguồn bằng `P4090`. Đây là cơ chế dừng để kiểm tra dữ liệu cũ. Cần xác minh nội dung công khai trước khi xử lý lại. Cơ chế này không tự tái tạo tệp đã thiếu.

## 5. Giải tán nhóm trong một giao dịch

### 5.1. Yêu cầu, lưu, hủy và xử lý lịch cũ

`group_transition` lấy khóa `FOR UPDATE` trên dòng nhóm. Lần yêu cầu đầu tiên đặt `is_dissolving = true` và `dissolve_at = thời điểm DB + 24 giờ`. Gửi lại cùng yêu cầu trả về mốc cũ. Service chỉ tạo thông báo khi kết quả có `changed = true`. Chủ nhóm được hủy trước hạn. Các bản cá nhân đã lưu trong khoảng chờ được giữ khi hủy.

```mermaid
stateDiagram-v2
    [*] --> Active
    Active --> Pending: Chủ nhóm đặt lịch
    Pending --> Pending: Gửi lặp giữ nguyên hạn
    Pending --> Active: Chủ nhóm hủy trước hạn
    Pending --> Due: Đủ 24 giờ
    Due --> Due: Chờ tác vụ hoặc thử lại sau lỗi
    Due --> Closed: Giao dịch giải tán thành công
    Closed --> [*]
```

`Due` mô tả trường hợp đã đến `dissolve_at` nhưng tác vụ chưa hoàn tất. Nó được suy ra từ thời gian và cờ hiện có. Từ thời điểm đó, thao tác lưu và hủy bị chặn. Khả năng xem nội dung hiện hữu còn phụ thuộc trạng thái nhóm, tư cách thành viên và thời điểm giao dịch giải tán hoàn tất.

Khi lưu, `save_to_personal` kiểm tra quyền trước và sau khi khóa tài liệu nguồn. Lần kiểm tra thứ hai xử lý tình huống đã qua hạn trong lúc chờ khóa. Nếu người dùng đã có bản cá nhân đang hoạt động cùng nguồn trực tiếp, cùng loại và ở cấp ngoài cùng, hàm trả lại bản đó. Nếu cần tạo gói, hàm tạo cha cá nhân, sao chép các dòng con đang hoạt động và tính tổng kích thước. Gói không có tệp hợp lệ bị từ chối. Một bản cũ trong thùng rác không tự được khôi phục khi người dùng lưu lại.

**Ví dụ tác vụ lỗi thời.** Scheduler lấy cặp `(nhóm 7, hạn A)`. Trước lúc tác vụ xử lý, chủ nhóm đã hủy lịch A rồi đặt lịch B. Hàm `finish_dissolution(7, A)` yêu cầu cả ID và mốc thời gian trùng khớp, nên không áp dụng lên lịch B. Nếu một giao dịch khác đang giữ khóa, `FOR UPDATE SKIP LOCKED` cho phép bỏ qua để vòng sau xét lại.

### 5.2. Quyết định giữ hoặc xóa từng tệp

Hàm khóa các tài liệu trong nhóm, nguồn và bản liên quan trực tiếp theo thứ tự ID. Nếu có mục đã xóa nhưng thiếu ngày xóa, giao dịch dừng để kiểm tra. Sau đó hàm xác định người còn trong nhóm trước khi dọn danh sách thành viên.

```mermaid
flowchart TD
    A["Từng tệp của nhóm, kể cả tệp con"] --> B{"Người tải lên còn là thành viên hoặc chủ nhóm?"}
    B -->|Không| X["Xóa vĩnh viễn bản nhóm"]
    B -->|Có| C{"Đã ở thùng rác nhóm?"}
    C -->|Có| D{"Còn hạn từ ngày xóa cũ?"}
    D -->|Có| E["Trả về thùng rác người tải lên, giữ ngày cũ"]
    D -->|Không| X
    C -->|Không| F{"Có bản cá nhân trực tiếp còn tồn tại?"}
    F -->|Có| X
    F -->|Không| H{"Còn trong 720 giờ từ hạn giải tán?"}
    H -->|Có| I["Trả về thùng rác người tải lên, lấy hạn giải tán làm ngày xóa"]
    H -->|Không| X
```

Một bản P được tính là bản cá nhân của G khi `P.workspace_id IS NULL`, `P.is_public = false` và thỏa ít nhất một trong hai chiều liên kết sau.

- `P.source_document_id = G.id`. Bất kỳ người nào đã lưu trực tiếp từ G đều được tính.
- `G.source_document_id = P.id` và `P.owner_id = G.owner_id`. Đây là bản gốc của người chia sẻ từ kho cá nhân vào nhóm.

P vẫn được tính khi đã vào thùng rác, miễn dòng đó chưa bị xóa vĩnh viễn. Một bản công khai duy nhất không làm mất quyền nhận lại tài liệu chưa lưu của người tải lên. Tên giống nhau, nội dung trùng mã băm hoặc cùng đường dẫn tệp cũng không thay thế quan hệ nguồn.

### 5.3. Cập nhật dữ liệu và kết thúc nhóm

1. Hàm chia tệp thành tập cần chuyển và tập cần xóa. Với gói, tách các con khác người sở hữu, khác kho, khác trạng thái hoặc khác mốc xóa. Chỉ giữ cha nếu còn con thuộc tập chuyển và gắn với cha.
2. Trong cùng giao dịch, nhóm được đánh dấu `is_deleted = true`, `deleted_at` lấy từ hạn giải tán, `is_dissolving = false` và `dissolve_at = NULL`. Bản ghi nhóm vẫn tồn tại để thể hiện trạng thái đã kết thúc.
3. Với bản chuyển, hàm giữ ID và người tải lên, đặt `workspace_id = NULL`, `is_deleted = true`, `trash_source = 'group_dissolved'`, ghi tên nhóm và xóa dấu mồ côi. Nếu đã ở thùng rác, giữ nguyên ngày cũ. Nếu đang hoạt động, dùng thời điểm hết 24 giờ.
4. Hàm thu hồi chia sẻ đang chờ liên quan, gỡ liên kết thông báo và việc cần làm, xóa ghi chú, yêu thích và nhãn gắn với bản chuyển. Như vậy dữ liệu tương tác trong nhóm không đi theo tệp sang kho riêng.
5. Tập còn lại đi qua `purge_document_rows`. Hàm tính lại kích thước gói được giữ, dọn thư mục, liên kết nhãn, các nhãn đủ điều kiện, lời mời và thành viên. Backend xác nhận giao dịch rồi mới chuyển các đường dẫn ứng viên sang bước dọn tệp.

Thứ tự trên mô tả các trách nhiệm trong một giao dịch. Trong mã SQL, nhóm được đánh dấu xóa ngay sau bước phân loại tệp đơn, trước khi tách con và chốt danh sách cha. Các phiên khác không quan sát được trạng thái trung gian chưa commit. Nếu một bước thất bại, tác vụ ghi lỗi và có thể xử lý lại cả nhóm ở lượt sau.

## 6. Triển khai ở backend, giao diện và kho tệp

### 6.1. Ranh giới giao dịch

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant A as FastAPI
    participant D as PostgreSQL
    participant W as Tác vụ dọn tệp
    participant S as Kho tệp
    U->>A: Xóa các ID đã chọn
    A->>D: apply_trash theo người dùng và kho
    D->>D: Khóa, kiểm tra, xử lý phụ thuộc
    D-->>A: ID đã xử lý và đường dẫn ứng viên
    A->>D: COMMIT
    alt Giao dịch lỗi
        A-->>U: Trả lỗi, không đăng ký dọn tệp
    else Giao dịch thành công
        A-->>U: Xác nhận xóa khỏi thư viện
        A->>W: Xử lý sau commit nếu đã bật
        W->>D: Thử lấy khóa, đọc lại tham chiếu
        alt Khóa bận hoặc còn được dùng
            W->>W: Bỏ qua tệp
        else Không còn tham chiếu
            W->>S: Gỡ đúng khóa lưu trữ
            opt Gặp lỗi lưu trữ
                W->>W: Ghi lỗi, lần quét sau xét lại
            end
        end
    end
```

Trong `backend/app/services/document_lifecycle.py`, service nhận `ids` và `paths` từ PostgreSQL. `await db.commit()` phải hoàn tất trước khi đưa đường dẫn vào `BackgroundTasks`. Với tác vụ theo lịch, backend gọi hàm dọn sau commit ngay trong tác vụ. Client chỉ nhận trạng thái hoặc số bản ghi đã xử lý. Mảng đường dẫn nội bộ không được dùng làm danh sách URL cấp cho người dùng.

Nếu tiến trình chết giữa commit và bước đăng ký dọn, danh sách trong bộ nhớ có thể mất. Vì vậy vẫn cần đối soát độc lập ngay cả khi không có log báo lỗi xóa.

### 6.2. Vì sao đường dẫn cũ bị thu hồi dù tệp còn tồn tại?

Ứng dụng bỏ cách phục vụ tĩnh trực tiếp `/storage`. Đường đọc nội dung qua `GET` hoặc `HEAD /documents/{document_id}/content/{scope}/{asset}`. Với tài liệu nhóm, `scope` là ID nhóm. Với bản không thuộc nhóm, bao gồm bản công khai, giá trị là `personal`. Quyền công khai được quyết định bằng `is_public`.

| Bước | Kiểm tra tại API | Kết quả |
|---|---|---|
| 1 | ID tồn tại, chưa xóa, phạm vi URL khớp `workspace_id` hiện tại | Sai điều kiện trả `404`, kể cả khi tài liệu vừa chuyển sang kho cá nhân |
| 2 | Với bản riêng, kiểm tra đăng nhập, tư cách thành viên hoặc chủ sở hữu cá nhân | Chưa đăng nhập trả `401`, người không có quyền bị từ chối |
| 3 | Kiểm tra loại nội dung `file`, `thumbnail`, `markdown`, `version` và `version_id` nếu cần | Không cho lấy phiên bản của tài liệu khác bằng cách đổi tham số |
| 4 | Nếu nhóm đang chờ giải tán, chặn yêu cầu tải xuống và lấy phiên bản | Vẫn phục vụ thao tác xem được phép |
| 5 | Trả nội dung có `Cache-Control: private, no-store` và hỗ trợ đọc theo khoảng byte | Trình xem có thể nhận `206` khi yêu cầu một phần, khoảng không hợp lệ bị từ chối bằng `416` |

Quay lại ví dụ ở mục 1. Sau khi G101 bị xóa, một yêu cầu mới tới `/documents/101/content/7/file` bị từ chối. Bình vẫn có thể mở `/documents/202/content/personal/file` khi P202 còn hoạt động. Nếu G101 được chuyển sang thùng rác rồi khôi phục ở kho cá nhân, đường dẫn chứa nhóm 7 vẫn sai phạm vi dù ID 101 còn tồn tại.

**Phạm vi cam kết.** Việc thu hồi có hiệu lực với yêu cầu mới qua ứng dụng sau commit. Phải đóng truy cập trực tiếp tại proxy, bucket và CDN để URL hạ tầng cũ không vượt qua API. Tệp đã tải về thiết bị, dữ liệu đã truyền cho trình xem hoặc phản hồi đang được gửi không thể thu hồi bằng một cập nhật trong DB. Quyền chỉ xem không bảo đảm chống sao chép nội dung đã hiển thị.

### 6.3. Dọn tệp dùng chung và xử lý cạnh tranh

Một đường dẫn lấy từ dòng vừa xóa chỉ là **ứng viên**. `backend/app/services/storage_cleanup.py` thực hiện các bước sau khi chức năng dọn vật lý được bật.

1. `managed_key` chỉ nhận các khóa theo mẫu của ứng dụng. Ví dụ `storage/6/0123456789abcdef0123456789abcdef.pdf`, `storage/thumbnails/101.jpg` và `storage/markdowns/101.md`. Loại bỏ đường dẫn ngoài mẫu, URL ngoài miền được cấu hình và giá trị đại diện gói. Thao tác cục bộ từ chối đi qua liên kết tượng trưng.
2. `collect_files` loại khóa trùng, thử lấy khóa tư vấn PostgreSQL theo `hashtextextended(key, 701)`. Khóa bận thì bỏ qua. Phía ghi dùng `lock_write` và trigger `protect_storage` phối hợp trên cùng khóa.
3. Sau khi lấy khóa, hàm gọi `document_file_used` với dữ liệu đọc lại từ DB chính. Bản trong thùng rác, bản công khai, ảnh, Markdown và lịch sử phiên bản đều có thể là lý do giữ tệp.
4. Nếu DB xác nhận không còn tham chiếu, service kết thúc giao dịch đọc nhưng tiếp tục giữ khóa cấp phiên trong lúc gỡ tệp. Sau đó nhả khóa. Nếu kiểm tra lỗi, không tiếp tục xóa theo kết quả cũ.
5. Nếu kho tệp lỗi, ghi log. Đợt đối soát tiếp theo có thể nhận diện lại khóa thông qua danh sách đối tượng thực tế.

Ví dụ một phiên đang ghi tệp K đã giữ khóa giao dịch. Nếu tác vụ dọn gặp K trong lúc này, `pg_try_advisory_lock` thất bại và tác vụ bỏ qua. Sau khi giao dịch ghi hoàn tất, lần kiểm tra tiếp theo thấy tham chiếu mới và giữ K. Cơ chế này đòi hỏi các luồng ghi cùng tuân thủ quy ước khóa và mọi tham chiếu nằm trong DB được kiểm tra.

### 6.4. Ba lịch chạy và ba mục đích riêng

| Tác vụ trong `backend/app/jobs/scheduler.py` | Lịch cấu hình | Cách xử lý |
|---|---|---|
| `execute_group_dissolution` | Mỗi 5 phút | Lấy nhóm đến hạn, chạy từng nhóm trong phiên riêng, xác minh lại cặp ID và hạn. Lỗi một nhóm được ghi log để thử lại |
| `cleanup_deleted_documents` | 00:10 hằng ngày theo múi giờ scheduler | Đọc tối đa 200 dòng mỗi trang theo ID, tách theo kho, gọi `expire`. Bỏ qua bản công khai và nhóm đang chờ hoặc đã giải tán |
| `reconcile_storage` | Phút 35 mỗi giờ | Liệt kê các tệp đủ tuổi trong vùng quản lý, trừ tập đường dẫn còn được tham chiếu bằng `EXCEPT`, sau đó kiểm tra từng ứng viên dưới khóa nếu chạy xóa thật |

`DOCUMENT_CLEANUP_ENABLED=false` là mặc định. Trong trạng thái này, xóa bản ghi và kiểm tra quyền vẫn hoạt động. Cả dọn vật lý sau commit và lần quét xóa định kỳ đều tắt. Có thể chạy đối soát chỉ đọc để đánh giá trước khi bật.

`DOCUMENT_CLEANUP_GRACE_SECONDS` mặc định bằng 3.600, tối thiểu 60. Khoảng đệm áp dụng cho lần quét theo **thời gian sửa đổi tệp**, không cộng thêm vào hạn khôi phục và không bắt buộc đợi một giờ ở nhánh dọn ngay sau commit. Với kho lớn, chi phí liệt kê và so sánh tham chiếu có thể đáng kể. Không có hàng đợi bền vững để bảo đảm một thời gian hoàn tất cố định cho từng tệp.

### 6.5. Thay đổi có thể quan sát trên giao diện

Các tệp dưới đây nằm trong `frontend/digital-library/src/`.

| Thành phần | Thay đổi và mục đích |
|---|---|
| `pages/group/components/PendingDissolution.tsx` | Trình bày tình trạng chờ giải tán và các hành động tương ứng với quyền người dùng |
| `pages/personal/TrashPage.tsx` và `pages/group/components/tabs/TrashTab.tsx` | Hiển thị thời hạn và thao tác thùng rác theo phạm vi. Hạn chế khôi phục khi đã hết thời gian |
| `utils/trashUtils.ts` | Đọc `purge_at`, tính số ngày còn lại để hiển thị, ghi nguồn nhóm, tránh hiển thị trùng tệp con đi cùng cha |
| `hooks/useDocumentAsset.ts` | Lấy nội dung qua đường dẫn ứng dụng có kiểm tra truy cập |

Số ngày còn lại được làm tròn lên để hiển thị. Còn 20 phút có thể hiện là một ngày còn lại. Khi đánh giá quyền, phải dùng mốc thời gian chính xác. Trong trường hợp người dùng mở trang từ sớm hoặc đồng hồ thiết bị sai, kết quả từ DB tại lúc thao tác là căn cứ cuối cùng.

## 7. Đánh giá bằng kiểm thử

### 7.1. Phương pháp và kết quả ghi nhận

Kết quả dưới đây lấy từ lần kiểm chứng bản tích hợp trong quá trình triển khai. Bản tài liệu này không ghi nhận một lần chạy lại trên hệ thống thật.

| Tầng kiểm chứng | Kết quả đã quan sát | Giới hạn diễn giải |
|---|---|---|
| Alembic trên PostgreSQL 18.6 tạm, pgvector 0.8.1 | Nâng từ DB trống tới `e5f6a7b8c9d0`, hạ một revision về `d4e5f6a7b8c9` và nâng lại thành công | Môi trường kiểm thử có thể quay lui. Dữ liệu vận hành sau khi nguồn đã mất có thể ngăn hạ phiên bản |
| Đối chiếu cấu trúc trước và sau | Giữ danh sách bảng, tên và kiểu cột, chỉ mục và hai đầu khóa ngoại | Vẫn có thay đổi tính cho phép `NULL`, hành vi xóa và logic trigger |
| Toàn bộ bộ kiểm thử backend | **283 ca đạt, 30 ca bỏ qua, 13 cảnh báo** | Đây là số liệu toàn bộ backend. Các ca bỏ qua chưa cung cấp bằng chứng và không được tính là đạt |
| Frontend | `npm run build` và `npm run lint` hoàn tất với mã thoát 0, còn cảnh báo | Chưa suy ra mọi tổ hợp trình duyệt và tài liệu đều hoạt động |
| Chrome với dữ liệu và tài khoản mô phỏng | Quan sát được đặt lịch, lưu, giao diện chỉ xem, hủy, thùng rác còn 2 ngày và hết hạn, khôi phục mục hợp lệ và xóa mục quá hạn | Không phải kiểm thử tải hay kiểm thử với bucket thật |

### 7.2. Sáu ca tích hợp trực tiếp và nhóm kiểm tra thứ tự commit

| Ca trong `backend/tests/` | Tình huống | Điều được kiểm tra |
|---|---|---|
| `test_document_lifecycle_pg.py` → `test_dissolution_matrix` | Chín tệp nhóm, các bản cá nhân ở nhiều trạng thái, bản công khai, người đã rời nhóm | Bốn bản chuyển và năm bản nhóm bị xóa. Giữ các bản độc lập, ngày xóa cũ và hồ sơ duyệt. Dọn thành viên |
| `test_bundle_keeps_separate_trash_and_deadline` | Một tệp đã xóa riêng, còn cha và con đi cùng nhau | Giữ hạn riêng, tính lại dung lượng gói. Chọn cha, con và ID lặp không xóa nhầm tệp đã tách |
| `test_repeated_request_cancel_permissions_and_stale_work` | Đặt lịch hai lần, sai quyền, sửa trực tiếp, hủy và đặt lịch lại | Ngăn ghi trong lúc chờ, giữ hạn khi lặp, từ chối tác vụ cầm hạn cũ |
| `test_restore_deadline_and_wrong_scope` | Một mục 29 ngày và một mục đủ 30 ngày | Khôi phục cả lô thất bại mà mục còn hạn vẫn nguyên trạng. Chặn cả cập nhật SQL trực tiếp và xóa sai chủ |
| `test_document_lifecycle_http.py` → `test_http_permissions_cancel_save_purge_and_links` | Gọi API thật qua ASGI với các vai trò khác nhau trên DB tạm | Kiểm tra quyền, lưu lặp, chặn tải khi chờ, đọc một phần PDF, URL nhóm ngừng hoạt động trong khi URL cá nhân vẫn đọc được |
| `test_reconcile_retry_versions_and_concurrent_writer` | Phiên bản giữ tệp, giao dịch khác giữ khóa, kho cục bộ phát sinh lỗi giả lập | Không gỡ khi còn phiên bản hoặc khóa bận. Quét lại tìm và dọn được tệp sau khi hết lỗi |

`test_trash.py` kiểm tra thêm thứ tự commit trước khi đăng ký dọn cho các đường xóa cá nhân và nhóm, trường hợp commit thất bại, quyền chủ nhóm và danh sách chọn rỗng. Các ca mô phỏng phiên DB giúp cô lập thứ tự gọi. Các ca PostgreSQL bên trên kiểm tra tác động thực tế lên dữ liệu.

### 7.3. Ba bằng chứng có thể đưa lên slide

**Bằng chứng 1 – phân loại đủ chín tệp.** Bảng sau diễn giải trực tiếp dữ liệu mẫu trong `test_dissolution_matrix`. ID âm dùng riêng cho kiểm thử.

| ID nhóm | Dữ kiện trước khi giải tán | Kết quả |
|---|---|---|
| `-1` | Đang hoạt động, chưa có bản cá nhân | Chuyển về thùng rác người tải lên |
| `-2` | Đã ở thùng rác 28 ngày | Chuyển, giữ hạn cũ |
| `-3` | Đã ở thùng rác 28 ngày và có bản cá nhân | Chuyển, giữ ngày xóa cũ và bản cá nhân |
| `-4` | Có bản cá nhân và bản công khai đã duyệt | Xóa bản nhóm, giữ các bản độc lập |
| `-5` | Bản cá nhân đang ở thùng rác | Xóa bản nhóm |
| `-6` | Bản cá nhân từng lưu đã bị xóa vĩnh viễn | Chuyển về thùng rác người tải lên |
| `-7` | Còn bản gốc cá nhân trong thùng rác | Xóa bản nhóm |
| `-8`, `-9` | Người tải đã rời nhóm, một bản hoạt động và một bản trong thùng rác | Xóa cả hai bản nhóm |

Tập chuyển là `{-1, -2, -3, -6}` và tập xóa là `{-4, -5, -7, -8, -9}`. Hai tập không giao nhau, hợp lại đủ chín ID ban đầu. Tỷ lệ 4/9 và 5/9 chỉ mô tả cách bố trí dữ liệu kiểm thử.

**Bằng chứng 2 – mất quyền theo từng ID.** Trong ca HTTP, dữ liệu giả lập là chuỗi `%PDF-1.4`. Yêu cầu `Range: bytes=0-3` nhận đúng `%PDF`. Sau khi xóa vĩnh viễn bản nhóm, URL nhóm trả `404`, URL cá nhân còn trả `%PDF-1.4`. Sau khi xóa nốt bản cá nhân, URL đó cũng trả `404`. Trong ca này dọn vật lý được tắt có chủ đích để kiểm chứng quyền độc lập với sự tồn tại của tệp.

**Bằng chứng 3 – thử lại khi kho tệp gặp lỗi.** Ca riêng dùng tệp cục bộ tạm và mô phỏng lỗi gỡ tệp. Kết quả trả về từ `reconcile_storage` là cặp số ứng viên và số đã dọn.

| Lần chạy | Ứng viên | Đã dọn | Ý nghĩa |
|---|---:|---:|---|
| Chỉ đọc sau lỗi | 1 | 0 | Phát hiện lại tệp, chưa thay đổi kho |
| Dọn sau khi hết lỗi | 1 | 1 | Gỡ được tệp đủ điều kiện |
| Chạy lặp | 0 | 0 | Không còn tệp đó để dọn lần nữa |

### 7.4. Cách tái hiện trên môi trường thử riêng

Dùng PostgreSQL thử nghiệm đã nâng tới revision mới, có các tiện ích mở rộng theo dự án. `TEST_DATABASE_URL` dùng định dạng SQLAlchemy asyncpg, `LIFECYCLE_TEST_DSN` dùng định dạng libpq. Hai biến phải cùng trỏ tới DB thử nghiệm dùng riêng. Các bộ kiểm thử tích hợp có điều kiện bỏ qua khi thiếu cấu hình. Không dùng URL môi trường vận hành.

Từ thư mục gốc, với môi trường Python của backend đã kích hoạt, có thể chạy các ca tập trung sau.

```bash
python -m pytest -v -rs backend/tests/test_document_lifecycle_pg.py backend/tests/test_document_lifecycle_http.py backend/tests/test_trash.py
```

Khi báo cáo kết quả, giữ lại tên ca, phiên bản PostgreSQL, revision, trạng thái bỏ qua và cấu hình kho tệp. Bộ kiểm thử toàn backend còn phụ thuộc các fixture và DB thử riêng cho chuỗi migration và thống kê. Kết quả lệnh tập trung không thể dùng thay cho tổng số của toàn bộ backend.

## 8. Đưa vào vận hành và kiểm soát rủi ro

### 8.1. Kiểm kê trước khi nâng cấp

Sao lưu đồng bộ DB và kho tệp. Ghi lại mốc bản sao, revision hiện tại và cách phục hồi đã thử trên môi trường tách biệt. Dừng tác vụ cũ và tạm ngừng luồng ghi liên quan để không phát sinh đồng thời hai cách xử lý. Kiểm tra các nhóm đang chờ, dữ liệu mồ côi từ cơ chế 10 ngày, mục thiếu ngày xóa và gói công khai thiếu nội dung.

Các truy vấn sau chỉ đọc dữ liệu, dùng được trước khi cài các hàm vòng đời mới.

```sql
SELECT id, dissolve_at
FROM workspaces
WHERE type = 'group' AND is_dissolving AND NOT is_deleted
ORDER BY dissolve_at;

SELECT id, workspace_id, owner_id, deleted_at, is_orphaned, orphaned_at
FROM documents
WHERE (is_deleted AND deleted_at IS NULL) OR is_orphaned;

SELECT s.id AS submission_id, src.id AS source_id, pub.id AS published_id
FROM community_submissions s
JOIN documents src ON src.id = s.source_document_id
JOIN documents pub ON pub.id = s.published_document_id
WHERE s.status = 'approved' AND src.is_bundle AND pub.file_path = '__bundle__'
  AND NOT EXISTS (
      SELECT 1 FROM documents c
      WHERE c.bundle_parent_id = pub.id AND c.is_public
  );
```

Nếu phát hiện bất thường, xác minh chủ sở hữu, bản đã lưu, ngày xóa và khả năng mở nội dung từ bản sao lưu. Giữ riêng các trường hợp không đủ chứng cứ. Không tự gán ngày hiện tại cho mục thiếu mốc hoặc xóa hàng loạt thư mục `storage/orphaned`. Migration mới không tự sửa toàn bộ dữ liệu bất nhất đã phát sinh ở phiên bản cũ.

### 8.2. Trình tự phát hành đề xuất

1. **Cập nhật DB.** Khi đã hoàn thành kiểm kê, chạy `alembic upgrade head` với đúng cấu hình môi trường. Kiểm tra `alembic current` trả revision mong đợi. Dự trù thời gian khóa bảng khi thay ràng buộc.
2. **Đồng bộ API và giao diện.** Triển khai phiên bản sử dụng hàm mới, giữ `DOCUMENT_CLEANUP_ENABLED=false`. Không để tiến trình cũ tiếp tục thực hiện quy trình gỡ tệp trước commit. Xác minh lại các nhóm sắp đến hạn trước khi mở scheduler.
3. **Khóa đường truy cập cũ.** Chặn URL công khai trực tiếp ở kho lưu trữ backup/R2 (nếu triển khai nhánh minh hoạ), proxy và các đường tĩnh cũ. Xóa cache CDN liên quan. Kiểm tra bằng phiên đăng nhập có quyền, không có quyền và trình duyệt chưa đăng nhập. Mở thử cả bản cá nhân lẫn bản công khai còn hợp lệ.
4. **Xác định phạm vi kho.** Chỉ bật dọn khi một DB duy nhất quản lý toàn bộ vùng tệp tương ứng. Đảm bảo quyền liệt kê, đọc và xóa. Nếu kết nối ứng dụng qua pooler theo giao dịch, đặt `DOCUMENT_CLEANUP_DATABASE_URL` tới kết nối trực tiếp cùng DB chính để khóa cấp phiên được giữ đúng. Không dùng chung vùng quét giữa DB thử và DB thật.
5. **Chạy đối soát chỉ đọc.** Trong thư mục `backend`, với môi trường ứng dụng đã xác minh, dùng lệnh dưới đây. Đối chiếu các ứng viên với DB, bản sao lưu và quy ước đường dẫn. Giữ tắt dọn vật lý nếu còn ứng viên chưa giải thích được.
6. **Bật dọn sau khi xác minh.** Đặt `DOCUMENT_CLEANUP_ENABLED=true` và khởi động lại các tiến trình API, scheduler liên quan. Theo dõi ít nhất một lần quét thành công và kiểm tra lại các liên kết dùng chung.

```bash
python -c "import asyncio, logging; logging.basicConfig(level=logging.INFO); from app.services.storage_cleanup import reconcile_storage; asyncio.run(reconcile_storage(dry_run=True))"
```

### 8.3. Theo dõi và xử lý sự cố

| Tín hiệu cần theo dõi | Ý nghĩa có thể có | Cách xử lý |
|---|---|---|
| Nhóm quá hạn vẫn ở trạng thái chờ qua nhiều lượt | Lỗi dữ liệu, giao dịch bị chặn hoặc scheduler dừng | Đọc log theo ID, kiểm tra ngày xóa và gói đã duyệt, xác minh lịch còn hiệu lực |
| Số mục hết hạn chưa dọn tiếp tục tăng | Tác vụ 00:10 thất bại, lô có dữ liệu bất thường | Phân nhóm theo kho, đọc lỗi theo lô, kiểm tra trước khi chạy lại |
| Nhiều ứng viên, số dọn thấp hoặc giờ quét thành công cuối đã quá lâu | Quyền kho, kết nối DB, khóa bận, đường dẫn ngoài mẫu hoặc tải cao | Đối soát chỉ đọc, xem log từng khóa, kiểm tra cấu hình và dung lượng |
| Bản được giữ không mở được | Có thể mất tệp, sai đường dẫn hoặc sai quyền | Tắt dọn vật lý, dừng luồng liên quan, đối chiếu DB với kho và khôi phục từ bản sao khi cần |
| URL cũ vẫn mở sau khi ID đã mất | Có thể đang đi qua proxy, CDN hay bucket công khai | Xác định máy chủ trả dữ liệu, đóng đường truy cập và kiểm tra lại từ phiên mới |

Các chỉ số trên là đề xuất giám sát khi phát hành. Mã hiện ghi log lỗi, số tệp đã kiểm tra, số ứng viên và số đã dọn. Chưa có số đo vận hành dài ngày về tỷ lệ lỗi, dung lượng tiết kiệm hoặc thời gian xử lý ở quy mô thật.

### 8.4. Quay lui và khôi phục

Khi nghi ngờ xóa nhầm, ưu tiên tắt dọn vật lý, dừng tác vụ liên quan và giữ log. Kiểm tra số hồ sơ đã mất nguồn trước khi cân nhắc hạ migration.

```sql
SELECT count(*) AS ho_so_da_mat_nguon
FROM community_submissions
WHERE source_document_id IS NULL;
```

Nếu kết quả lớn hơn 0, ràng buộc `NOT NULL` của phiên bản cũ không còn tương thích. Migration hạ cấp sẽ không tự bịa ID nguồn. Cần đánh giá khôi phục từ bản sao nhất quán hoặc sửa tiến về phía trước. Ngay cả khi kết quả bằng 0, hạ schema cũng không tự khôi phục bản ghi, thành viên hay tệp đã xóa. Chỉ quay lui đồng bộ DB, dịch vụ và kho tệp sau khi kiểm tra phương án trên bản sao tách biệt.

## 9. Hạn chế, hướng kiểm chứng tiếp và kết luận

### 9.1. Những việc còn phải đo hoặc thử thêm

- **Dữ liệu cũ.** Không có mã riêng cho từng đợt xóa. Việc tách tệp con dựa trên liên kết, chủ, trạng thái và thời gian. Dữ liệu lịch sử trùng mốc hoặc mất quan hệ nguồn có thể cần đối chiếu thủ công.
- **Lịch sử thành viên.** Hệ thống xét chủ nhóm và danh sách thành viên ở thời điểm phân loại. Nếu người dùng rời rồi gia nhập lại, quy tắc hiện tại dựa trên tư cách hiện có. Chưa phân biệt nhiều giai đoạn tham gia theo từng tệp.
- **Cạnh tranh.** Đã kiểm tra khóa ghi tệp đang bận và lịch giải tán lỗi thời. Nên chạy thêm nhiều phiên thật cùng lúc ở thời điểm lưu, hủy, khôi phục và xử lý hạn. Đo thời gian chờ khóa, số giao dịch bị hủy và khả năng thử lại.
- **Quy mô.** Thử với nhóm nhiều nghìn tệp và kho nhiều phiên bản. Đo thời gian xử lý nhóm, chi phí `EXCEPT`, truy vấn tham chiếu, số lần gọi kho, bộ nhớ và thời gian phản hồi ở phân vị 95. Chưa có căn cứ khẳng định cải thiện tốc độ.
- **Hạ tầng.** Kiểm tra trên bucket thử có chính sách giống vận hành, mô phỏng mất kết nối, thiếu quyền liệt kê, tiến trình dừng ngay sau commit, CDN còn cache và các URL cũ. Hiện bằng chứng thử lại đến từ kho cục bộ.
- **Dọn tệp.** Không có lịch sử thử lại bền vững theo từng khóa. Đường dẫn ngoài quy ước cần kiểm kê riêng. Nếu chi phí quét trở thành vấn đề, có thể đánh giá hàng đợi bền vững khi giới hạn thay đổi cấu trúc được xem xét lại.

### 9.2. Kết luận dùng cho báo cáo

Cải tiến giải quyết ba điểm không nhất quán của hệ thống cũ. Thứ nhất, quyền khôi phục được xác định tại thời điểm thay đổi dữ liệu, nên việc tác vụ dọn chạy muộn không kéo dài thời hạn. Thứ hai, giải tán nhóm phân loại từng tệp dựa trên tư cách người tải lên, trạng thái thùng rác và sự tồn tại của bản cá nhân, đồng thời giữ nguyên bản công khai đã duyệt. Thứ ba, việc thu hồi quyền theo ID diễn ra khi thay đổi được xác nhận, còn việc gỡ tệp vật lý được kiểm tra lại sau đó.

Bằng chứng thực nghiệm gồm phép phân loại đủ chín tài liệu mẫu, kiểm tra đường dẫn độc lập giữa hai bản dùng chung nội dung và đối soát thành công sau lỗi gỡ tệp giả lập. Thiết kế giữ nguyên tập bảng và quan hệ, với chi phí bổ sung là logic trong PostgreSQL, quản lý khóa và đối soát kho định kỳ. Điều kiện để đưa vào vận hành là xác minh dữ liệu cũ, đóng các đường dẫn công khai ngoài ứng dụng và kiểm thử việc dọn trên hạ tầng lưu trữ tương ứng.

## Phụ lục. Bản đồ mã nguồn để đối chiếu khi bảo vệ

| Nội dung cần chỉ ra | Đường dẫn từ thư mục gốc | Điểm bắt đầu đọc |
|---|---|---|
| Vấn đề cũ | `backend/app/jobs/scheduler.py` và `backend/app/services/document_service.py` tại `cd084d76` | `dissolve_workspace`, `cleanup_deleted_documents`, `permanently_delete_document` |
| Hàm, trigger và hai khóa ngoại | `alembic/versions/e5f6a7b8c9d0_document_lifecycle.py` | `upgrade`, `FUNCTIONS`, `downgrade` |
| Ánh xạ nguồn | `backend/app/models/document.py`, `backend/app/models/community_submission.py` | `source_document_id` |
| Chủ thể và phạm vi yêu cầu | `backend/app/routers/trash.py`, `backend/app/routers/groups.py`, `backend/app/routers/documents.py` | Router thùng rác, lưu cá nhân, giải tán và nội dung |
| Ranh giới commit và thông báo | `backend/app/services/document_lifecycle.py` | `apply_trash`, `transition`, `list_items` |
| Lưu vào kho cá nhân | `backend/app/services/group_service.py` | `save_to_personal` |
| Cấp nội dung và hồ sơ duyệt | `backend/app/routers/documents.py`, `backend/app/routers/library.py`, `backend/app/main.py` | `get_document_file`, truy vấn nguồn, ánh xạ mã lỗi |
| Dọn tệp và lịch nền | `backend/app/services/storage_cleanup.py`, `backend/app/jobs/scheduler.py` | `collect_files`, `reconcile_storage`, `register_jobs` |
| Kiểm chứng | `backend/tests/test_document_lifecycle_pg.py`, `backend/tests/test_document_lifecycle_http.py`, `backend/tests/test_trash.py` | Dữ liệu đầu vào, điều kiện kiểm tra và kết quả mong đợi ở mục 7 |
