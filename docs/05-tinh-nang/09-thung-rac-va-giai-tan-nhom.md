---
title: Thùng rác và vòng đời tài liệu khi giải tán nhóm
sidebar_position: 11
---

# Thùng rác và giải tán nhóm

**Quy tắc chính.** Tài liệu được khôi phục trong 30 ngày kể từ lúc vào thùng rác. Chủ nhóm có 24 giờ để hủy yêu cầu giải tán. Trong lúc chờ, thành viên có quyền phù hợp có thể lưu tài liệu về kho cá nhân. Khi nhóm kết thúc, bản cá nhân và bản công khai đã duyệt được giữ theo trạng thái riêng của chúng.

Trang này mô tả hành vi từ migration `e5f6a7b8c9d0`. Xem [báo cáo phân tích hệ thống cũ và triển khai](../04-co-so-du-lieu/xoa-va-giai-tan.md) và [đề cương thuyết trình](../04-co-so-du-lieu/de-cuong-slide-xoa-va-giai-tan.md).

## 1. Các khái niệm dễ nhầm

| Thao tác | Điều xảy ra với bản tài liệu | Điều xảy ra với tệp vật lý |
|---|---|---|
| Xóa mềm | Ẩn khỏi kho đang hoạt động, ghi thời điểm xóa và đưa vào thùng rác | Giữ tệp để có thể khôi phục |
| Khôi phục | Đưa bản còn hạn trở lại kho tương ứng, bỏ mốc và thông tin thùng rác | Tiếp tục dùng tệp đã có |
| Xóa vĩnh viễn | Bỏ bản ghi, xử lý các liên kết phụ thuộc và chặn yêu cầu mới đến ID đã xóa sau commit | Chỉ dọn sau commit khi đã bật chức năng dọn và không còn tham chiếu |
| Lưu về cá nhân | Tạo bản riêng theo người lưu hoặc trả bản đang hoạt động đã lưu từ cùng nguồn | Có thể dùng chung tệp với bản nhóm |
| Chuyển về thùng rác cá nhân khi giải tán | Giữ ID và người tải lên, đổi phạm vi và ghi nguồn nhóm | Giữ tệp trong thời gian còn tham chiếu |

Người tải lên, chủ nhóm và người đang giữ bản cá nhân có thể là ba người khác nhau. Khi An rời nhóm, tài liệu do An đăng vẫn thuộc phạm vi nhóm. Tên An tiếp tục được ghi nhận. Việc từng là người tải lên không cấp quyền mở lại tài liệu nhóm hoặc nhận tài liệu về kho cá nhân khi nhóm giải tán.

## 2. Ai được làm gì?

### Khi nhóm hoạt động bình thường

| Thao tác trên kho nhóm | Chủ nhóm | Thành viên `full` | Thành viên chỉ xem |
|---|:---:|:---:|:---:|
| Xem tài liệu đang hoạt động | Có | Có | Có |
| Lưu về kho cá nhân | Có | Có | Không |
| Chuyển tài liệu vào thùng rác nhóm | Có | Có | Không |
| Xem và quản lý thùng rác nhóm | Có | Không | Không |
| Yêu cầu giải tán | Có | Không | Không |

Trong kho cá nhân, người dùng chỉ quản lý thùng rác của chính mình. Bản công khai có vòng đời riêng. Người từng đăng tài liệu lên nhóm không được dùng API cá nhân để xóa bản thuộc nhóm.

### Trong 24 giờ chờ giải tán

| Thao tác | Chủ nhóm | Thành viên `full` | Thành viên chỉ xem | Người đã rời |
|---|:---:|:---:|:---:|:---:|
| Xem tài liệu nhóm đang hoạt động | Có | Có | Có | Không |
| Lưu về kho cá nhân trước hạn | Có | Có | Không | Không |
| Hủy giải tán trước hạn | Có | Không | Không | Không |
| Tải xuống qua chức năng tải, lấy phiên bản | Không | Không | Không | Không |
| Tải lên, sửa, chuyển vào thùng rác, khôi phục, xóa vĩnh viễn trong nhóm | Không | Không | Không | Không |
| Đổi thông tin, thành viên, lời mời, thư mục và nhãn nhóm | Không | Không | Không | Không |

Việc khóa ghi áp dụng trong phạm vi nhóm. Thành viên vẫn quản lý các bản riêng trong kho cá nhân theo quyền thông thường. Gửi lặp yêu cầu giải tán đang chờ không đặt lại hạn. Hủy thành công đưa nhóm về trạng thái hoạt động. Các bản đã lưu trong thời gian chờ vẫn thuộc người lưu.

## 3. Mỗi tài liệu đi đâu khi nhóm giải tán?

Hệ thống xét **từng tệp**, kể cả tệp con. Trước hết phải kiểm tra dữ liệu có hợp lệ hay không. Nếu một mục trong thùng rác nhóm thiếu ngày xóa, hệ thống dừng giao dịch của nhóm để kiểm tra. Với dữ liệu hợp lệ, đọc bảng sau theo thứ tự từ trên xuống và chọn dòng đầu tiên phù hợp.

| Ưu tiên | Tình trạng bản nhóm | Kết quả với bản nhóm | Mốc tính hạn |
|---|---|---|---|
| 1 | Người tải lên đã rời nhóm và không còn là chủ nhóm | Xóa vĩnh viễn, kể cả khi bản đã ở thùng rác nhóm | Không chuyển cho ai |
| 2 | Người tải còn trong nhóm, bản đã ở thùng rác và hết hạn | Xóa vĩnh viễn | Không gia hạn |
| 3 | Người tải còn trong nhóm, bản đã ở thùng rác và còn hạn | Chuyển về thùng rác người tải lên, kể cả khi đã có người lưu bản cá nhân | Giữ `deleted_at` ban đầu |
| 4 | Bản đang hoạt động và có ít nhất một bản cá nhân trực tiếp còn tồn tại | Xóa vĩnh viễn bản nhóm, giữ các bản cá nhân | Không thay đổi hạn hay trạng thái của bản cá nhân |
| 5 | Bản đang hoạt động, chưa có bản cá nhân và người tải còn trong nhóm | Chuyển về thùng rác người tải lên | Lấy `dissolve_at` làm ngày xóa. Nếu xử lý chậm đến mức đã hết 720 giờ thì xóa vĩnh viễn |

**Trong mọi trường hợp**, bản công khai đã duyệt được giữ. Nếu chỉ có bản công khai, bản nhóm vẫn được xét theo điều kiện chưa có bản cá nhân. Không tự chuyển tài liệu của người đã rời nhóm cho chủ nhóm hoặc thành viên khác.

### Bản nào được tính là đã lưu?

| Trường hợp | Được tính? | Giải thích |
|---|:---:|---|
| Bình đã lưu từ tài liệu nhóm, bản hiện ở kho cá nhân của Bình | Có | Có liên kết trực tiếp từ bản cá nhân về bản nhóm |
| Bình đã đưa bản đã lưu vào thùng rác cá nhân | Có | Bản vẫn tồn tại cho tới khi xóa vĩnh viễn, kể cả khi đã hết hạn khôi phục nhưng chưa dọn |
| An chia sẻ bản gốc của mình từ kho cá nhân vào nhóm | Có | Bản nhóm trỏ về bản cá nhân gốc còn tồn tại của cùng người tải |
| Bản cá nhân duy nhất đã bị xóa vĩnh viễn | Không | Không còn dòng cá nhân liên kết |
| Người khác tải lên một tệp cùng tên hoặc trùng nội dung | Không | Trùng dữ liệu không chứng minh đây là bản đã lưu từ tài liệu nhóm |
| Chỉ có bản được duyệt trên thư viện cộng đồng | Không | Bản công khai được bảo toàn độc lập |

Việc hệ thống tính một bản trong thùng rác là “đã lưu” chỉ phục vụ phân loại lúc giải tán. Nếu người dùng nhấn lưu lại trong 24 giờ, hệ thống tìm bản cá nhân đang hoạt động để dùng lại. Bản cũ trong thùng rác vẫn giữ ngày xóa riêng.

## 4. Ví dụ theo mốc thời gian

Dùng cùng múi giờ UTC. Chủ nhóm đặt lịch lúc **09:00 ngày 28/03**. Hạn giải tán là **09:00 ngày 29/03**. Giả sử tác vụ xử lý thành công lúc 09:05.

- **08:59 ngày 29/03**. Chủ nhóm còn có thể hủy. Thành viên `full` còn có thể lưu nếu hoàn thành kiểm tra quyền và hạn kịp thời.
- **09:00 ngày 29/03**. Không thể hủy hoặc lưu thêm. Tác vụ chưa chạy cũng không kéo dài cửa sổ này.
- **09:05 ngày 29/03**. Giao dịch hoàn tất. Bản chưa lưu của thành viên còn trong nhóm được chuyển về thùng rác với mốc 09:00, nên hạn khôi phục là **09:00 ngày 28/04**.
- **Tệp đã xóa từ 09:00 ngày 01/03** vẫn hết hạn lúc **09:00 ngày 31/03**. Tính tại hạn giải tán, tệp còn hai ngày. Tính lúc tác vụ hoàn tất, tệp còn một ngày 23 giờ 55 phút.
- **09:00 ngày 31/03**. Hệ thống từ chối khôi phục tệp cũ kể cả khi nó còn hiện trong danh sách chờ dọn.

## 5. Ví dụ gói tài liệu

An còn trong nhóm. Gói “Ôn tập CSDL” gồm ba tệp. Kích thước dưới đây là dữ liệu minh họa.

| Tệp | Dung lượng | Tình trạng | Sau giải tán |
|---|---:|---|---|
| `Chuong-1.pdf` | 10 MB | Đang hoạt động, chưa ai lưu | Đi cùng gói vào thùng rác của An |
| `Bai-tap.pdf` | 4 MB | Đã bị xóa riêng trước đó 28 ngày | Thành mục riêng trong thùng rác của An, giữ hạn cũ |
| `Dap-an.pdf` | 6 MB | Bình đã lưu về kho cá nhân | Xóa bản nhóm và giữ bản riêng của Bình |

Gói về tay An có dung lượng **10 MB**. Khi An khôi phục gói, `Chuong-1.pdf` trở lại cùng gói. `Bai-tap.pdf` vẫn ở thùng rác và cần được khôi phục riêng trước hạn. An không tự nhận thêm bản `Dap-an.pdf`. Nếu không còn tệp con nào cần giữ cùng gói, hệ thống không trả về một gói rỗng.

## 6. Đối chiếu với API

Các đường dẫn dưới đây tính từ gốc API. `{g}` là ID nhóm, `{id}` là ID tài liệu. Các thao tác chọn nhiều mục dùng thân JSON dạng `{"document_ids":[101,102]}`.

| Thao tác | Cá nhân | Nhóm |
|---|---|---|
| Xóa mềm một mục | `DELETE /documents/{id}` | `DELETE /groups/{g}/documents/{id}` |
| Xóa mềm nhiều mục | `POST /documents/bulk-delete` | `POST /groups/{g}/documents/bulk-delete` |
| Xem thùng rác | `GET /trash/` | `GET /groups/{g}/trash/` |
| Khôi phục một mục | `POST /trash/{id}/restore` | `POST /groups/{g}/trash/{id}/restore` |
| Khôi phục nhiều mục | `POST /trash/restore` | `POST /groups/{g}/trash/restore` |
| Xóa vĩnh viễn một mục | `DELETE /trash/{id}/purge` | `DELETE /groups/{g}/trash/{id}/purge` |
| Xóa vĩnh viễn nhiều mục | `POST /trash/purge` | `POST /groups/{g}/trash/purge` |
| Dọn toàn bộ thùng rác | `DELETE /trash/empty` | `DELETE /groups/{g}/trash/empty` |

| Hành động của nhóm | API | Ý nghĩa phản hồi thành công |
|---|---|---|
| Yêu cầu giải tán | `DELETE /groups/{g}` | `202` cùng trạng thái và thời hạn. Nhóm đang chờ giải tán |
| Hủy yêu cầu | `POST /groups/{g}/cancel-dissolution` | Nhóm hoạt động lại, xóa mốc hẹn |
| Lưu vào kho cá nhân | `POST /groups/{g}/documents/{id}/save-to-personal` | Trả thông tin bản cá nhân đã lưu hoặc đã có |
| Đọc nội dung | `GET /documents/{id}/content/{scope}/{asset}` | Kiểm tra ID, phạm vi và quyền trước khi cấp nội dung |

Các thao tác khôi phục hoặc xóa vĩnh viễn nhiều mục trả về `restored_count` hoặc `deleted_count` theo số dòng tài liệu xử lý, có thể gồm cả con đi cùng gói. Không dùng số này để suy ra số tệp vật lý đã được gỡ.

### Khi thao tác thất bại

| Mã HTTP | Tình huống | Hướng xử lý |
|---|---|---|
| `403` | Quyền không phù hợp, ví dụ người chỉ xem yêu cầu lưu hoặc thành viên yêu cầu hủy | Kiểm tra vai trò và nhóm đang thao tác |
| `404` | Không có tài liệu phù hợp với ID, phạm vi hoặc trạng thái | Làm mới danh sách. Không dùng lại đường dẫn nhóm cho bản đã chuyển sang cá nhân |
| `409` | Nhóm đang chờ giải tán, hết hạn, thiếu ngày xóa hoặc gói công khai thiếu tệp | Đọc chi tiết lỗi. Nếu là vấn đề dữ liệu cũ, cần kiểm tra trước khi xử lý lại |
| `422` | Danh sách `document_ids` rỗng ở API yêu cầu chọn mục | Chọn ít nhất một mục hợp lệ |

Để xem các trường hợp kiểm thử, tham khảo [UC-05 về vòng đời thùng rác](../requirements/use-cases/UC05_TRASH_LIFECYCLE_AND_PURGE.md) và [báo cáo triển khai](../04-co-so-du-lieu/xoa-va-giai-tan.md).
