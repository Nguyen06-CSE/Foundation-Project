# Rà soát ranh giới giữa backend và PostgreSQL

**Ưu tiên bảo vệ dữ liệu khi xóa và ghi đồng thời.** Có thể làm mất tệp dù giao dịch thất bại, đưa bản công khai vào thùng rác khi giải tán nhóm, hoặc xuất bản hai lần cho một yêu cầu. Đã tái hiện cả ba tình huống trên PostgreSQL tạm với thao tác xóa tệp được giả lập. Phần tổng hợp sở thích là ứng viên rõ nhất để chuyển xử lý tập dữ liệu từ Python sang SQL.

[Đối soát dữ liệu bằng 30 phép kiểm tra chỉ đọc](kiem-tra-du-lieu.sql) · [Danh sách 189 tệp Python và quan hệ gọi](pham-vi-graphify.md)

| Mức | Cần xử lý | PostgreSQL chịu trách nhiệm | Backend chịu trách nhiệm |
|---|---|---|---|
| P0 | Xóa vĩnh viễn, giải tán nhóm | Phạm vi dòng bị tác động, tham chiếu còn sống, ghi việc dọn tệp trong giao dịch | Quyền xóa, thao tác kho tệp, thử lại |
| P1 | Duyệt, mời, chia sẻ, tải lên | Tính duy nhất theo phạm vi, chuyển trạng thái nguyên tử | Quyền, xác nhận, phản hồi khi trùng |
| P1 | Gói tài liệu, tag, việc cần làm | Quan hệ cha con, tổng dung lượng, miền giá trị, chọn việc đến hạn | Ý định người dùng, định dạng, thông báo |
| P2 | Sở thích, tra cứu, xử lý hàng loạt | Nhóm theo ID, lọc và cập nhật theo tập | Chọn chế độ, định dạng kết quả, xử lý ngoại lệ |

P0 là nguy cơ mất dữ liệu hoặc xóa sai phạm vi. P1 là lỗi nhất quán cần sửa trước khi tăng số tiến trình. P2 gồm tối ưu và củng cố quy tắc. Những thay đổi dưới đây là đề xuất, chưa áp dụng vào mã ứng dụng hoặc DB dự án.

## 1. Các trường hợp đã tái hiện

Các phép thử gọi trực tiếp hàm router, service và scheduler trên dữ liệu giả lập. Khi cần cạnh tranh, hai phiên SQLAlchemy độc lập cùng đọc trạng thái cũ rồi mới tiếp tục. Đây là kết quả tại thời điểm từng phép thử, không phải số liệu của hệ thống đang chạy.

| Thao tác | Kết quả quan sát được |
|---|---|
| Xóa vĩnh viễn một tài liệu đã được yêu thích | Hàm xóa tệp được gọi 1 lần trước khi FK `favorites_document_id_fkey` chặn commit với mã `23503`. Sau rollback vẫn còn tài liệu. Hàm xóa đã được giả lập. |
| Duyệt tài liệu có nguồn trong nhóm rồi giải tán nhóm | Bản công khai đổi từ `is_deleted=false` sang `true`, nhận `trash_source='group_dissolved'`. |
| Hai quản trị viên duyệt cùng một yêu cầu | Cả hai thành công, sinh 2 tài liệu công khai và 2 thông báo. Yêu cầu chỉ có một cột `published_document_id`. |
| Hai phiên cùng gửi một tài liệu đi duyệt | 2 dòng `pending` cho cùng nguồn. |
| Hai phiên mời cùng người vào cùng nhóm | 2 lời mời `pending` và 2 thông báo. |
| Chia sẻ tự động cùng nguồn, cùng người nhận ở hai phiên | 2 bản cá nhân đang hoạt động. Gửi lại một lời mời khác đã quá hạn nhưng chưa mở hộp thư lại bị báo `already_pending`. |
| Hai phiên upload cùng 4 byte vào cùng kho | 2 dòng cùng checksum. Bấm lưu một tài liệu cộng đồng 2 lần tuần tự cũng tạo 2 bản cá nhân. |
| Thêm đồng thời hai tệp 10 và 20 byte vào gói rỗng | Hai con đều được gắn nhưng gói chỉ lưu 20 byte thay vì 30. Đây là một thứ tự ghi có thể xảy ra. |
| Thêm ID của tài liệu nhóm hai lần trong một yêu cầu vào gói cá nhân cùng chủ | API báo `added_count=2`. Chỉ 1 dòng được gắn và dòng đó vẫn có `workspace_id` của nhóm. |
| Upload theo lô tái sử dụng tệp 10 byte có sẵn ở kho khác | Cả luồng nhóm và cá nhân lưu kích thước gói là 0, trong khi con là 10. |
| Lưu gói nhóm sang cá nhân, hoặc xóa rồi khôi phục một gói cá nhân | Bản lưu có `file_path='__bundle__'`, `is_bundle=false`, không có con. Gói được khôi phục cũng có 0 con đang hoạt động dù trước khi xóa có 1. |
| Tạo tag `Demo` và `demo` đồng thời, rồi thử đường nhập tag | Cả 2 tên được lưu cho cùng chủ. Hàm nhập tag lỗi `AttributeError` vì model `Tag` không có `is_deleted`. |
| PATCH riêng hạn chót, rồi chạy đồng thời 2 tác vụ nhắc | Lưu được hạn trước ngày bắt đầu. Một việc nhận 2 thông báo `todo_due`. |
| Hai môn khác khoa cùng tên SQL, mỗi môn có 1 tài liệu | API trả 1 chủ đề SQL có 2 tài liệu. Nếu thống kê theo môn học, kết quả đã mất danh tính từng môn. |
| Tạo `Document`, flush, rồi thêm `DocumentStats` như hai script seed | Gặp `23505` do constructor đã tạo hàng thống kê. |

## 2. P0 · Ngăn xóa sai và mất tệp

### 2.1. Chỉ dọn tệp sau khi DB chấp nhận xóa

Graphify nối [xóa cá nhân](../../backend/app/routers/trash.py#L100) và [xóa nhóm](../../backend/app/routers/groups.py#L1432) tới [permanently_delete_document](../../backend/app/services/document_service.py#L25), rồi tới [remove_file_if_unreferenced](../../backend/app/services/file_service.py#L229). [Hai tác vụ dọn rác](../../backend/app/jobs/scheduler.py#L95) gọi trực tiếp hàm cuối. Hàm đếm tham chiếu trong ba cột của `documents` rồi xóa vật lý trước khi giao dịch commit. `document_versions.file_path` cũng cần được tính nếu còn dùng phiên bản. Một giao dịch đồng thời còn có thể thêm tham chiếu sau phép đếm.

- **DB** quyết định tập bản ghi được xóa và chính sách FK cho từng quan hệ. Có thể dùng `CASCADE` cho yêu thích nếu được phép xóa theo tài liệu, `SET NULL` cho thông báo cần giữ, hoặc từ chối xóa khi lịch sử bắt buộc còn nguyên. Không đổi toàn bộ FK sang `CASCADE`.
- Trong cùng giao dịch, ghi mã các tệp cần dọn vào bảng hàng đợi. Dùng bản ghi tệp chung hoặc một cơ chế khóa mà cả bên tạo tham chiếu và bên dọn đều tuân thủ. Khi đánh dấu tệp chờ xóa phải ngăn tạo tham chiếu mới tới đúng phiên bản tệp đó.
- **BE** xử lý xóa local/R2 sau commit, có thể chạy lại khi lỗi. Nếu DB rollback thì không có việc dọn tệp. Kiểm tra thêm nhánh upload lô tại [documents.py](../../backend/app/routers/documents.py#L428) và [groups.py](../../backend/app/routers/groups.py#L502). Lỗi khi dựng phản hồi sau commit vẫn có thể rơi vào nhánh dọn tệp vừa lưu.
- **Kiểm thử chấp nhận** gồm commit hỏng do FK, hai tài liệu dùng chung một tệp, tham chiếu mới đúng lúc dọn, và worker chạy lại sau lỗi kho tệp.

### 2.2. Tách bản cá nhân khỏi bản đã xuất bản

[approve_submission](../../backend/app/routers/library.py#L1191) tạo bản công khai mang `workspace_id=NULL` và `source_document_id` trỏ tới tài liệu gốc. [dissolve_workspace](../../backend/app/jobs/scheduler.py#L26) coi mọi bản dẫn xuất có `workspace_id IS NULL` là cá nhân. Sai lệch này còn khiến nhánh đánh dấu tài liệu mồ côi quyết định dựa trên nhầm loại bản sao.

- Thống nhất điều kiện **cá nhân** là `workspace_id IS NULL AND NOT is_public`. Áp dụng cùng điều kiện cho cả `UPDATE ... FROM` và `NOT EXISTS` khi phân loại bản sao. Giữ điều kiện nguồn thuộc đúng nhóm và còn hoạt động. Xác định rõ việc có đặt lại thời hạn của bản đã nằm trong thùng rác hay không.
- Để một tiến trình nhận nhóm đã đến hạn bằng khóa dòng hoặc cập nhật có điều kiện. Xử lý quan hệ thành viên, lời mời và trạng thái theo lô. BE giữ lịch 24 giờ, điều phối sao chép tệp, thông báo và retry. Không giữ khóa DB suốt lúc sao chép.
- Áp dụng định nghĩa kho cá nhân cho [đếm thư mục](../../backend/app/services/folder_service.py#L55), [kiểm tra trùng](../../backend/app/services/document_service.py#L89) và [bản sao đã sở hữu](../../backend/app/routers/shares.py#L453) khi đúng mục đích của từng API. Tránh thay đồng loạt các báo cáo vốn chủ ý tính cả tài liệu đã xuất bản.

## 3. P1 · Quy tắc khi nhiều yêu cầu cùng ghi

### 3.1. Đóng góp, duyệt và mời vào nhóm

[Đóng góp đơn](../../backend/app/routers/library.py#L755) và [theo lô](../../backend/app/routers/library.py#L888) đều kiểm tra trước khi ghi. [Duyệt](../../backend/app/routers/library.py#L1164) và [từ chối](../../backend/app/routers/library.py#L1291) cùng dùng `db.get` rồi kiểm tra trạng thái trong Python. [Mời đơn](../../backend/app/routers/groups.py#L1018) và [mời theo lô](../../backend/app/routers/groups.py#L1104) cũng kiểm tra trước. Khóa chính của thành viên không ngăn lời mời trùng.

Hai chỉ mục sau bám đúng khóa trùng mà BE đang kiểm tra. Đây là minh họa cho migration sau khi xử lý các nhóm trùng hiện có.

```sql
CREATE UNIQUE INDEX uq_submission_pending_source
    ON community_submissions (source_document_id) WHERE status = 'pending';

CREATE UNIQUE INDEX uq_invitation_pending_user
    ON workspace_invitations (workspace_id, invited_user_id) WHERE status = 'pending';
```

- Tạo bằng `INSERT ... ON CONFLICT ... DO NOTHING RETURNING` với đúng điều kiện của chỉ mục. Chỉ sinh thông báo cho hàng thực sự được thêm. BE trả 409 hoặc danh sách bỏ qua theo hợp đồng từng API.
- Khóa chính dòng yêu cầu bằng `SELECT ... FOR UPDATE` **trước** khi tạo bản công khai, rồi kiểm tra lại `pending`. Duyệt, từ chối, chấp nhận và hủy phải cùng tuân thủ giao thức. Một cách khác là `UPDATE ... WHERE status='pending' RETURNING` và thực hiện các thay đổi liên quan cùng giao dịch. Chỉ mục pending tự nó không ngăn duyệt hai lần.
- Thêm `CHECK` cho trạng thái và thời điểm phản hồi của hai bảng. Khi từ chối, lý do phải có nội dung sau khi bỏ khoảng trắng. [UC02](../../docs/requirements/use-cases/UC02_COMMUNITY_SUBMISSION_AND_APPROVAL.md#L76) ghi tối thiểu 10 ký tự, [schema BE](../../backend/app/schemas/library.py#L58) dùng 5. Cần thống nhất con số trước khi mã hóa vào DB. Tôn trọng `ON DELETE SET NULL` của bản đã xuất bản và người duyệt.
- BE quyết định ai được mời, ai được duyệt và phạm vi khoa. [Hai POST mời](../../backend/app/routers/groups.py#L1052) dùng cùng đường dẫn và method, nên cần tách route để nhánh theo lô được chọn đúng. [Chấp nhận lời mời](../../backend/app/routers/groups.py#L1254) cần dùng cùng quy tắc trạng thái với từ chối và hủy.

### 3.2. Tải lên, nhận bản sao và hết hạn chia sẻ

[Upload đơn](../../backend/app/services/document_service.py#L73), [lô cá nhân](../../backend/app/routers/documents.py#L329) và [lô nhóm](../../backend/app/routers/groups.py#L418) kiểm tra checksum riêng. [Thêm tệp vào gói](../../backend/app/routers/documents.py#L1067) và [lưu bản cộng đồng](../../backend/app/routers/library.py#L573) không dùng cùng kiểm tra. [UC01](../../docs/requirements/use-cases/UC01_UPLOAD_AND_DEDUPLICATION.md) đã nêu rủi ro đồng thời. [UC03](../../docs/requirements/use-cases/UC03_DOCUMENT_FORKING_AND_SHARING.md#L35) yêu cầu trả bản đã có khi lưu trùng.

| Nhu cầu | Khóa hoặc thao tác DB đề xuất |
|---|---|
| Tệp tải lên trong kho cá nhân | Duy nhất `(owner_id, checksum)` khi không công khai, không thuộc nhóm, không phải gói. Giữ cả thùng rác nếu tiếp tục trả `IN_TRASH`. |
| Tệp tải lên trong nhóm | Duy nhất `(workspace_id, checksum)` trong nhóm, loại dòng gói. Không thêm chủ sở hữu vào khóa nếu cả nhóm dùng chung kho. |
| Bản nhận theo nguồn | Nếu chỉ cho phép một bản cá nhân đang hoạt động cho mỗi nguồn, dùng `(owner_id, source_document_id)` có điều kiện. Định nghĩa riêng cho con trong gói và trường hợp khôi phục khi đã có bản mới. |
| Tệp vật lý | Nếu cần một đối tượng vật lý cho mỗi nội dung, tách bảng tệp và các tham chiếu tài liệu. Nhiều bản logic có thể hợp lệ dù dùng chung tệp. |

**Trước khi tạo chỉ mục**, chốt bản sao và con trong gói có dùng chung quy tắc checksum với upload trực tiếp hay không. Có thể bắt đầu với tệp gốc `source_document_id IS NULL`. Không đặt `UNIQUE(checksum)` toàn bảng. Các gói dùng cùng giá trị `'bundle'` và bản công khai dùng lại checksum của nguồn. BE vẫn đọc tệp, tính mã, làm việc với storage và diễn giải lỗi.

[create_share](../../backend/app/routers/shares.py#L495) đã dùng chỉ mục duy nhất cho lời mời pending và [accept_share](../../backend/app/routers/shares.py#L829) có khóa dòng. Nhánh tự động nhận và hai lời mời khác nhau tới cùng nguồn vẫn có thể tạo bản sao trùng. [Preview](../../backend/app/routers/shares.py#L290) gom theo người nhận trong khi lúc tạo kiểm tra theo cặp tài liệu và người. Nên dùng chung truy vấn theo cặp, sau đó BE tóm tắt theo người nếu cần.

[Hai API danh sách](../../backend/app/routers/shares.py#L736) đang sửa trạng thái khi đọc. Chuyển việc hết hạn sang `UPDATE ... WHERE status='pending' AND expires_at < now()` theo tập, thực hiện trước khi tạo lại trong cùng giao dịch và có thể chạy định kỳ. GET lọc theo hạn. Không dùng `now()` trong điều kiện partial index. Schema dựng từ Alembic còn cho phép `document_shares.status IS NULL` dù [model](../../backend/app/models/document_share.py#L33) yêu cầu giá trị. Cần xử lý NULL cũ và đặt `NOT NULL`.

### 3.3. Gói tài liệu và vòng đời xóa mềm

[Thêm tệp](../../backend/app/routers/documents.py#L1115), [gắn tài liệu](../../backend/app/routers/documents.py#L1137) và [tháo con](../../backend/app/routers/documents.py#L1407) đều sửa kích thước dựa trên bản đã đọc. [Dashboard](../../backend/app/services/dashboard_service.py#L95) cộng dung lượng các dòng gốc nên sai số đi tiếp vào báo cáo. Cả [upload lô cá nhân](../../backend/app/routers/documents.py#L371) và [upload lô nhóm](../../backend/app/routers/groups.py#L458) chỉ cộng dung lượng khi phải ghi tệp mới.

1. Nếu `file_size` biểu diễn **dung lượng logic**, tính `SUM(file_size)` của các con hợp lệ theo `bundle_parent_id`. Tính theo trang hoặc view trước. Nếu cần lưu sẵn, duy trì bằng cập nhật nguyên tử theo chênh lệch, xử lý cả khi chuyển gói, xóa, khôi phục, thay đổi kích thước. Nếu cần đo dung lượng vật lý, đếm từng tệp chung đúng một lần theo bảng tệp.
2. Gắn bằng `UPDATE ... WHERE bundle_parent_id IS NULL ... RETURNING` với điều kiện kho hợp lệ. Đếm các dòng thực sự thay đổi. Session đang [tắt autoflush](../../backend/app/core/database.py#L17), nên ID lặp trong một request cũng có thể bị tính hai lần. BE có thể loại ID lặp để phản hồi rõ hơn.
3. Đặt `CHECK` cho kích thước không âm, cấm tự làm cha và cấm gói con nếu chỉ hỗ trợ một cấp. FK hiện tại chỉ xác nhận cha tồn tại. Dùng khóa ngoại ghép nếu thiết kế lại khóa phạm vi, hoặc trigger có khóa phù hợp kiểm tra cha là gói và cùng kho ở cả hai chiều khi đổi dữ liệu. Kho cá nhân phải cùng chủ, kho nhóm cùng workspace.
4. [Xóa cá nhân](../../backend/app/routers/documents.py#L1485) và [xóa nhóm](../../backend/app/services/group_service.py#L258) đánh dấu con. [Khôi phục cá nhân](../../backend/app/routers/trash.py#L89) và [khôi phục nhóm](../../backend/app/routers/groups.py#L1394) chỉ sửa một dòng. Nếu khôi phục cả gói, lưu dấu lần xóa để chỉ khôi phục con bị xóa cùng lần. Nếu cho khôi phục riêng, xử lý liên kết với cha còn trong thùng rác trước khi cha bị xóa dây chuyền. Thêm kiểm tra `is_deleted = (deleted_at IS NOT NULL)` sau khi sửa dữ liệu và fixture cũ.
5. [Bản sao chia sẻ](../../backend/app/routers/shares.py#L164) có sao chép con. [Lưu từ nhóm](../../backend/app/services/group_service.py#L165), [lưu cộng đồng](../../backend/app/routers/library.py#L584) và [duyệt xuất bản](../../backend/app/routers/library.py#L1191) dựng tài liệu thường. BE quyết định có cho phép gói ở từng chức năng. Nếu có, sao chép cha và con trong một giao dịch. Nếu không, từ chối trước khi tạo bản giả có đường dẫn `__bundle__`.

### 3.4. Tag, thư mục và danh mục

- [Tag cá nhân](../../backend/app/routers/tags.py#L90) dùng `lower` khi tạo, nhưng [chia sẻ](../../backend/app/routers/shares.py#L147), [lưu từ nhóm](../../backend/app/services/group_service.py#L196) và [lưu cộng đồng](../../backend/app/routers/library.py#L610) tìm theo tên chính xác. Dùng một cách chuẩn hóa, ví dụ chỉ mục duy nhất trên `(owner_id, lower(btrim(name)))` cho tag cá nhân có chủ, kèm kiểm tra tên không trắng. Chuyển các nhánh tìm rồi tạo sang cùng cơ chế giải quyết xung đột.
- [groups.py](../../backend/app/routers/groups.py#L1578) vẫn đọc và ghi `tags.workspace_id`. [WorkspaceTagService](../../backend/app/services/workspace_tag_service.py#L16) dùng `workspace_tags`. [Migration cũ](../../alembic/versions/d9e0f1a2b3c4_map_legacy_tag_and_clear_workspace.py#L19) chỉ chuyển ID 39 trong nhóm 10. Nên lấy bảng ánh xạ làm nguồn chung, chuyển các dòng cũ sau khi đối soát. `UNIQUE(workspace_id, tag_id)` đã có, nhưng không ngăn hai ID cùng tên. Nếu tên trong nhóm phải duy nhất, lưu tên hiển thị trên ánh xạ hoặc tách thực thể tag nhóm, rồi đặt khóa theo nhóm. Đổi tên trong nhóm không nên vô tình đổi tên tag cá nhân đã nhập.
- [Nhập tag](../../backend/app/services/workspace_tag_service.py#L48) tham chiếu thuộc tính không tồn tại. Đây là lỗi BE. [Gộp tag](../../backend/app/routers/tags.py#L142) nên chuyển cả ánh xạ tài liệu, thư mục và workspace bằng `INSERT ... SELECT ... ON CONFLICT DO NOTHING`, xử lý các tag con trước khi xóa nguồn. Giữ kiểm tra quyền của người gộp ở BE.
- [Gán tag cho thư mục](../../backend/app/routers/folders.py#L195), [upload](../../backend/app/services/document_service.py#L151) và [sửa tag tài liệu](../../backend/app/routers/documents.py#L983) chưa thống nhất phạm vi. Đặt phép chọn tag hợp lệ trong cùng câu ghi. Phải tính tới tag nhập vào workspace và liên kết của bản công khai. Với [danh mục](../../backend/app/routers/categories.py#L24) và tag có `parent_id`, cân nhắc cấm tự trỏ, cha khác chủ và chu trình nếu dữ liệu bắt buộc là cây.

### 3.5. Việc cần làm và thông báo

[TodoCreate](../../backend/app/schemas/todo.py#L17) so sánh hai mốc, [TodoUpdate](../../backend/app/schemas/todo.py#L24) không làm vậy. PATCH một trường phải được kiểm tra với giá trị còn lại trong DB. Thêm `CHECK (due_at >= start_at)` cho hai cột nullable, `CHECK (remind_before_minutes >= 0)` nếu không cho nhắc sau hạn, và kiểm tra tiêu đề không trắng. Giữ Pydantic để trả lỗi dễ hiểu.

[remind_due_todos](../../backend/app/jobs/scheduler.py#L157) nạp mọi việc chưa nhắc rồi mới so thời gian. Mỗi tiến trình khởi động scheduler riêng. Chọn công việc bằng một lệnh có điều kiện như sau, sau đó ghi thông báo trong **cùng giao dịch**.

```sql
UPDATE user_todos
SET reminded_at = now()
WHERE completed_at IS NULL AND reminded_at IS NULL AND due_at IS NOT NULL
  AND due_at <= now() + make_interval(mins => coalesce(remind_before_minutes, 30))
RETURNING id, user_id, title, document_id, workspace_id;
```

BE giữ nội dung, liên kết thông báo và quyết định có nhắc lại khi người dùng đổi lịch. Nếu có, cập nhật lịch và xóa dấu nhắc trong cùng giao dịch. Khi số lượng lớn, chọn từng lô với `FOR UPDATE SKIP LOCKED`.

## 4. P2 · Chuyển phần xử lý tập dữ liệu sang SQL

| Điểm đang xử lý | Cách phân chia đề xuất |
|---|---|
| [Sở thích](../../backend/app/routers/stats.py#L179) | Hai truy vấn lặp CTE `visible` và `reads`, trả từng tài liệu và từng cặp tài liệu–tag. [Python](../../backend/app/routers/stats.py#L19) nhóm, khử trùng và cộng lại. Dùng CTE một hàng mỗi tài liệu, `GROUPING SETS` cho tổng, khoa và môn theo ID. Tổng hợp tag riêng sau khi loại trùng theo workspace, tên chuẩn hóa và ID tài liệu. Dùng `COUNT(*) FILTER (WHERE search_views > 0)` để giữ đúng số tài liệu được mở từ tìm kiếm. Không cộng lượt đọc sau phép nối nhiều tag. BE giữ nhãn “Chưa phân loại”, lựa chọn 7/30 ngày và cấu trúc JSON. |
| [Danh sách nhóm](../../backend/app/routers/groups.py#L125) | Đang tải mọi thành viên của các nhóm rồi dùng `seen` để chọn dòng của người gọi. Nối riêng tư cách thành viên của người gọi với truy vấn đếm theo nhóm. Lọc sau khi đếm để số thành viên không luôn bằng 1. |
| [Thư mục](../../backend/app/services/document_query_service.py#L119) và [chi tiết thư mục](../../backend/app/routers/folders.py#L74) | Thay việc tải ID tag rồi gửi ngược lại bằng `EXISTS` hoặc subquery. Khi lấy một thư mục, truyền ID vào SQL thống kê. Hàm [get_documents_by_folder](../../backend/app/services/folder_service.py#L108) cũ tham chiếu `Document.id` bên ngoài subquery khi đếm, có nguy cơ tích Descartes. Không thấy router gọi hàm này. |
| [Nhận chia sẻ](../../backend/app/routers/shares.py#L654), [chia sẻ thư mục](../../backend/app/services/group_service.py#L214) | Lọc bản còn hoạt động ngay trong SQL. Sao chép và gắn tag theo tập. [share_document_to_group](../../backend/app/services/group_service.py#L160) commit từng tài liệu, có thể để lại một phần thư mục khi lỗi. BE quản lý biên giao dịch toàn thao tác, hoặc dùng savepoint nếu hợp đồng cho phép thành công từng phần. |
| [Đánh giá](../../backend/app/routers/library.py#L638) và [yêu thích](../../backend/app/routers/favorites.py#L21) | Khóa duy nhất và kiểm tra sao đã có. Dùng UPSERT cho đánh giá, xử lý xung đột theo hợp đồng thêm yêu thích. Tên constraint ORM của đánh giá khác tên trong schema, có thể chỉ định cặp cột khi viết UPSERT. |
| [Tìm kiếm](../../backend/app/services/search_service.py#L122) | Dùng `EXISTS` trong câu đọc thay vì tải danh sách workspace rồi truyền lại. Với phạm vi cá nhân và nhóm tương đương có thể dùng `owned_or_group_documents`. Đừng thay trực tiếp mọi nhánh vì tìm nhanh, khoa/lớp, công khai và [tra cứu bằng chứng](../../backend/app/services/evidence_search.py#L33) có phạm vi khác nhau. |

SQLAlchemy tạo `SELECT`, `JOIN`, `COUNT`, `ORDER BY` hoặc `UPDATE` đã chạy tại PostgreSQL. Chỉ cần lưu thành view hoặc hàm dùng chung khi nhiều nơi cần cùng quy tắc, cần giới hạn đường ghi hoặc có lợi ích đã đo được. Chưa đo hiệu năng các đề xuất mới.

## 5. Các quy tắc bổ sung và phần giữ ở BE

### Schema và giao dịch

- **User và học vụ.** [Đăng nhập](../../backend/app/routers/auth.py#L53) tìm theo username, email hoặc MSSV với `scalar_one_or_none`. Ba khóa duy nhất riêng lẻ không ngăn giá trị của cột này trùng cột khác ở người khác. Nếu định danh phải duy nhất trên cả ba loại, dùng bảng định danh chuẩn hóa hoặc tách cách tra cứu. Nếu khoa phải khớp với lớp, suy ra khoa từ lớp hoặc dùng FK ghép `(class_id, faculty_id)` tới cặp khóa tương ứng. Cân nhắc người không có lớp. BE giữ xác thực và chọn cách báo lỗi.
- **Chủ nhóm.** [create_workspace](../../backend/app/routers/workspaces.py#L30) commit trước khi tạo thành viên chủ nhóm. [create_group](../../backend/app/routers/groups.py#L98) đã dùng flush và một commit. Nên thống nhất, khóa workspace khi chuyển chủ hoặc rời nhóm. Đặt miền `default_member_permission` như `workspace_members.permission_level`. Nếu yêu cầu mọi nhóm đang hoạt động phải có chủ là thành viên `full`, chỉ kiểm tra tại cuối giao dịch, có ngoại lệ cho giải tán. [Đăng ký](../../backend/app/routers/auth.py#L42) cũng có hai commit với [tạo thư mục mặc định](../../backend/app/services/folder_service.py#L46). Danh sách thư mục là cấu hình ứng dụng.
- **Phiên bản.** [add_document_version](../../backend/app/services/document_service.py#L170) tính `MAX+1`. Thêm `UNIQUE(document_id,version_no)`, kiểm tra số dương và khóa tài liệu trước khi cấp số. Không thấy đường gọi từ API hiện tại. Seed có ghi phiên bản.
- **Chỉ mục tìm kiếm.** [Worker](../../backend/app/services/index_worker.py#L156) đã dùng khóa và [chỉ mục](../../alembic/versions/a1b2c3d4e5a7_index_run_lease.py#L46) ngăn nhiều lượt đang mở. Bổ sung miền trạng thái, số lần thử không âm, `processing` phải có chủ và hạn giữ, `is_active` chỉ đi cùng `ready` hoặc `empty`. Kiểm tra dữ liệu cũ và trigger chuyển `obsolete` trước khi buộc xóa thông tin lease. Giữ việc chia đoạn, gọi mô hình, ước lượng token, backoff và giải thích trạng thái ở BE. [Quota](../../backend/app/services/embedding_rate_limit.py#L278) đã khóa theo phạm vi dịch vụ.
- **Thống kê.** [Migration d4e5f6a7b8c9](../../alembic/versions/d4e5f6a7b8c9_document_activity.py#L39) đã đưa loại trừ khoảng trùng, tăng bộ đếm, đối soát, tập tài liệu và thống kê môn vào DB. [BE](../../backend/app/services/document_service.py#L214) còn kiểm tra log cũ và log không có khoảng. Nếu cần áp dụng đồng nhất cho mọi nơi ghi, gom thao tác này vào hàm ghi có khóa theo bộ tài liệu, người dùng, hành động. Vẫn cho phép các sự kiện chủ ý không chống trùng. `unique_viewers` được tính lại theo giờ và điểm tức thời khác điểm đối soát theo [thiết kế](../../docs/04-co-so-du-lieu/thong-ke-va-tuong-tac.md#L102). Không coi độ trễ này là lỗi.
- **Nguồn tạo thống kê.** [Document.__init__](../../backend/app/models/document.py#L119) tạo hàng 0, còn INSERT SQL trực tiếp có thể chưa có hàng cho đến khi có log. [Seed hiệu năng](../../backend/db/seed_perf_documents.py#L155) và [seed khoa](../../backend/db/seed_library_other_faculties.py#L288) thêm hàng thứ hai. Chọn một hợp đồng duy nhất. Nếu bắt buộc có hàng ngay, tạo tại DB và bỏ tạo trùng trong ORM, seed. Nếu tạo khi có log, cho phép thiếu và dùng `COALESCE` nhất quán. [Dữ liệu minh họa](../../backend/db/seed_activity_heat.py#L77) ghi đè thống kê, không dùng để đánh giá độ đúng của trigger.
- **Triển khai.** [Entrypoint](../../backend/entrypoint.sh) đã chạy Alembic. [Startup](../../backend/app/main.py#L103) vẫn có DDL dự phòng và bỏ qua lỗi. [apply_fts.py](../../backend/apply_fts.py#L8) có thể thay hàm tìm kiếm bằng bản thiếu `unaccent`. Thống nhất đường thay đổi schema qua Alembic, kiểm tra môi trường còn cần fallback trước khi bỏ các script cũ.

### Quy tắc ứng dụng cần sửa tại BE

Các điểm sau được phát hiện khi đọc mã. Chưa thử luồng HTTP đầy đủ với từng vai trò.

- [Workspace tag](../../backend/app/routers/workspace_tags.py#L20) còn TODO kiểm tra thành viên. [Tạo thư mục](../../backend/app/routers/folders.py#L94), [upload cá nhân](../../backend/app/routers/documents.py#L189) và [PATCH tài liệu](../../backend/app/routers/documents.py#L928) nhận workspace mà chưa áp dụng đồng nhất điều kiện ghi của nhóm. Không cho đổi kho qua PATCH metadata thông thường nếu chưa có quy trình chuyển kho riêng.
- [Đọc tệp](../../backend/app/routers/documents.py#L761) thiếu điều kiện xóa mềm, [thống kê tài liệu](../../backend/app/routers/documents.py#L713) chỉ kiểm tra tồn tại. [Todo](../../backend/app/routers/todos.py#L18), [ghi chú](../../backend/app/routers/notes.py#L21) và yêu thích cần kiểm tra quyền với tài liệu liên kết. [Mount storage](../../backend/app/main.py#L58) cần giới hạn ở nội dung thực sự công khai. Ràng buộc dữ liệu trong DB không kiểm soát việc phục vụ tệp tĩnh.
- [Danh sách duyệt](../../backend/app/routers/library.py#L1029) lọc khoa nhưng [chi tiết](../../backend/app/routers/library.py#L1105) chưa dùng cùng điều kiện. [Quản lý môn](../../backend/app/core/dependencies.py#L71) dựa vào tiền tố email, còn duyệt dựa vào `faculty_id`. Cả email và khoa đều xuất hiện trong [schema tự cập nhật](../../backend/app/schemas/user.py#L19). Nên tách phạm vi quản trị khỏi dữ liệu hồ sơ người dùng được tự sửa. Quyết định quyền đặt ở BE, điều kiện lọc phải xuất hiện ngay trong câu truy vấn.
- [Đóng góp theo lô](../../backend/app/routers/library.py#L867) cho phép thành viên nhóm khác chủ nguồn, trong khi luồng đơn chỉ cho chủ. Nhánh này còn import `WorkspaceMember` từ module `workspace` vốn chỉ import tên đó trong `TYPE_CHECKING`. Thống nhất chính sách và sửa import tại BE.
- Giữ đọc tệp, kiểm MIME, checksum, OCR, thumbnail, Markdown, streaming, gọi embedding, chọn trích dẫn, phân quyền theo hành động, mẫu thông báo, lịch chạy, ngôn ngữ và mã HTTP ở BE. DB bảo đảm trạng thái bền vững và tính nhất quán khi các thao tác này chạy đồng thời.

## 6. Phạm vi, cách kiểm chứng và thứ tự triển khai

1. **Nguồn kiểm tra.** Bản làm việc tại `cd084d76`, gồm thay đổi chưa commit đến migration `d4e5f6a7b8c9`. Đồ thị có sẵn ghi `f1425f13`. Từ khóa truy vấn lấy từ từ vựng Graphify gồm `postgresql`, `constraint`, `trigger`, `document`, `folder`, `share`, `activity`, `stats`, `quota`, `job`, `search`, `validate`. Đã truy vấn Graphify rồi trích xuất lại AST riêng trong thư mục tạm, không ghi đè đồ thị dự án. Đồ thị bổ sung có 1.903 nút và 6.415 cạnh trên 105 tệp ứng dụng, 11 tệp DB, 1 script FTS, 47 tệp Python kiểm thử, 24 migration và `alembic/env.py`. Đọc thêm hai script shell và đối chiếu SQL với catalog thực. Ba tệp không có symbol riêng là `constants/trash_constants.py`, `models/__init__.py` và `models/document_tag.py`, đã đọc trực tiếp. Graphify không phân giải đầy đủ SQL động, trigger hoặc route trùng tên. Không suy ra bảo đảm dữ liệu chỉ từ cạnh gọi.
2. **Kiểm thử.** PostgreSQL 18.7 và pgvector tạm, nâng cấp từ trống qua 24 migration và thử bộ dữ liệu legacy trước migration tag. Chạy các tệp `backend/tests/test_*.py` được 268 ca đạt, 3 bỏ qua. Thêm 7 ca đạt ở `evaluation/test_hybrid_benchmark.py`. Ba ca [insights](../../backend/tests/test_phase6_local_insights.py#L32) cần vector mẫu. Không gọi dịch vụ embedding bên ngoài. Các tình huống ở mục 1 là phép thử bổ sung, không nằm trong số ca pytest. Kiểm tra trên dữ liệu tổng hợp không cho biết dữ liệu thật đã có bao nhiêu dòng sai.
3. **Thử SQL đề xuất.** Trên DB có fixture, hai chỉ mục minh họa cho phép mỗi cặp dòng pending trùng khóa chỉ ghi một dòng khi dùng `ON CONFLICT DO NOTHING`. Câu SQL nhắc việc chọn đúng một việc sắp đến hạn, bỏ việc đến hạn ngày mai và không chọn lại ở lần chạy tiếp theo. Đây là thử nghiệm SQL riêng, đã rollback, chưa phải kiểm thử tích hợp bản sửa.
4. **Đối soát.** [Tệp SQL](kiem-tra-du-lieu.sql) dùng giao dịch chỉ đọc, trả 10 số lượng nhóm và 20 số lượng dòng. Đã chạy trên DB trống sau migration, DB có fixture và DB tái hiện lỗi. Nên chạy trên bản sao do có phép nhóm toàn bảng. Một giá trị dương chỉ cho biết cần xem lại. Ví dụ môn trùng tên có thể hợp lệ, một lần nhắc mới có thể do đổi lịch, bản công khai có thể được tạo bằng seed. Không tự động xóa hoặc gộp.
5. **Triển khai.** Làm P0 trước. Bổ sung kiểm thử hai phiên và rollback, đối soát và xử lý dữ liệu cũ, sau đó thêm các chỉ mục và ràng buộc tương ứng cùng mã xử lý xung đột. Có thể triển khai `CHECK ... NOT VALID` rồi `VALIDATE CONSTRAINT` với dữ liệu cũ. Tách đợt đổi mô hình tag và gói. Cuối cùng tối ưu truy vấn sở thích, so kết quả theo ID và đo số dòng truyền về cùng thời gian thực thi.
