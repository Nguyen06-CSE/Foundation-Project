---
title: Đề cương thuyết trình về xóa vĩnh viễn và giải tán nhóm
sidebar_label: Đề cương slide và demo
sidebar_position: 12
---

# Đề cương thuyết trình về xóa vĩnh viễn và giải tán nhóm

**Thời lượng đề xuất** khoảng 10 phút cho 12 slide, thêm 2 phút nếu có demo. Mỗi mục gồm nội dung ngắn có thể đặt lên màn hình, gợi ý hình minh họa và lời trình bày. Tên An, Bình và ID dương thuộc ví dụ xuyên suốt. ID âm ở phần kết quả là dữ liệu của bộ kiểm thử.

[Báo cáo đầy đủ và sơ đồ Mermaid](./xoa-va-giai-tan.md) · [Ma trận quyền và quy tắc nghiệp vụ](../05-tinh-nang/09-thung-rac-va-giai-tan-nhom.md)

## Slide 1. Khi nhóm biến mất, bản tôi đã lưu có còn không? · 30 giây

**Trên màn hình**

- An tải `CSDL.pdf` vào nhóm Ôn thi.
- Bình lưu một bản về kho cá nhân.
- Thư viện cộng đồng duyệt một bản công khai.

**Hình minh họa.** Vẽ ba thẻ tài liệu G101, P202, C303 cùng trỏ về tệp K. Khoanh thẻ G101 và đặt dấu hỏi trên hai thẻ còn lại. Dùng sơ đồ ở mục 1.1 của báo cáo.

**Lời trình bày**

> Bình lưu tài liệu vì muốn tiếp tục học sau khi nhóm kết thúc. Về phía người dùng, thao tác này tạo ra một bản riêng. Về phía hệ thống, ba bản có thể dùng chung tệp vật lý. Khi chủ nhóm yêu cầu giải tán, chúng ta phải quyết định đúng bản nào được giữ, ai còn quyền mở và khi nào mới được giải phóng dung lượng.

## Slide 2. Hệ thống cũ có thể đưa bản đã lưu vào thùng rác · 50 giây

**Trên màn hình**

| Trường hợp | Luồng cũ | Mong đợi |
|---|---|---|
| Bình đã lưu P202 | P202 bị đánh dấu xóa | P202 giữ nguyên |
| An chưa có bản riêng | Đánh dấu mồ côi, dọn sau 10 ngày | An còn trong nhóm được nhận lại qua thùng rác |
| Bản đã ở thùng rác nhóm | Bị bỏ qua khi phân loại | Chuyển đúng người, giữ hạn cũ nếu còn hạn |

**Hình minh họa.** Đặt cạnh nhau hai trạng thái kho của Bình trước và sau khi giải tán theo logic cũ. Tô đậm dòng `copy.is_deleted = True` trong `dissolve_workspace` tại `cd084d76`.

**Lời trình bày**

> Hàm cũ duyệt những bản nhóm còn hoạt động. Khi tìm thấy bản dẫn xuất không thuộc nhóm, hàm lại đặt cờ xóa trên chính bản đó. Truy vấn cũng bỏ sót chiều chia sẻ từ kho cá nhân vào nhóm. Điều này giải thích vì sao một thành viên đã chủ động lưu tài liệu vẫn có thể thấy bản của mình đi vào thùng rác. Đây là hành vi xác định từ mã cũ. Chưa có thống kê số người dùng thực tế bị ảnh hưởng.

## Slide 3. Nếu xóa tệp thành công nhưng DB từ chối thì sao? · 55 giây

**Trên màn hình**

```text
Gỡ tệp K  →  Xóa bản ghi  →  Lỗi khóa ngoại  →  Rollback
Tệp đã mất                                      Bản ghi còn
```

| Thử nghiệm PA3 riêng trên DB | Trước | Giữa giao dịch | Sau rollback |
|---|---:|---:|---:|
| Số hàng phiên bản | 5 | 0 | 5 |

**Hình minh họa.** Trên hai đường song song, vẽ mũi tên quay lại ở hàng PostgreSQL. Dừng hàng kho tệp tại thao tác gỡ K.

**Lời trình bày**

> Hệ thống cũ có luồng gỡ tệp trước khi xác nhận giao dịch. Trong thử nghiệm PA3, một lượt yêu thích chặn việc xóa tài liệu sau khi năm dòng phiên bản đã bị xóa. Rollback phục hồi đủ năm dòng. Phép thử đó chỉ tác động đến DB. Nếu một tệp thật đã bị gỡ bên ngoài giao dịch thì PostgreSQL không thể tự lấy lại tệp. Vì vậy, chúng ta cần thay đổi thứ tự thực hiện.

**Nguồn.** [Ca rollback của PA3](./kiem-thu-pa3-xoa-tai-lieu.md). Không cộng số ca PA3 vào số ca tích hợp ở slide 11.

## Slide 4. Hết 30 ngày có thể vẫn thấy tài liệu trong thùng rác · 40 giây

**Trên màn hình**

```text
01/03 10:00             31/03 10:00              01/04 00:10
Vào thùng rác ──720 giờ── Hết quyền khôi phục ──14 giờ 10 phút── Lượt dọn
```

- Luồng cũ có thể cho khôi phục trong khoảng trễ.
- Luồng mới xét thời điểm thao tác theo đồng hồ DB.

**Hình minh họa.** Tô riêng đoạn từ lúc hết quyền đến lượt dọn kế tiếp. Ghi rõ đây là ví dụ tính theo UTC.

**Lời trình bày**

> Nếu chỉ kiểm tra tài liệu còn trong thùng rác, quyền khôi phục phụ thuộc vào giờ chạy của tác vụ. Ví dụ này có khoảng trễ 14 giờ 10 phút. Với thiết kế mới, 09 giờ 59 vẫn còn quyền, đến 10 giờ thì hết. Tác vụ có thể chạy sau để dọn dữ liệu mà không thay đổi quyền đó.

## Slide 5. Phân chia trách nhiệm giữa PostgreSQL và backend · 50 giây

**Trên màn hình**

| PostgreSQL | FastAPI và tác vụ nền | Giao diện |
|---|---|---|
| Phạm vi, trạng thái, hạn, quan hệ và khóa | Xác thực, gọi giao dịch, cấp nội dung, thông báo, dọn tệp | Hiển thị hạn, vai trò và kết quả |

**Hình minh họa.** Vẽ luồng “Người dùng → FastAPI → PostgreSQL → commit”. Từ sau commit vẽ nhánh riêng đến kho tệp.

**Lời trình bày**

> Backend xác định người gửi là Bình. Tại thời điểm thay đổi, DB kiểm tra Bình có còn là thành viên được phép lưu trong đúng nhóm hay không. Điều kiện này cần được bảo vệ cả khi API và tác vụ nền cùng chạy. Còn việc xử lý HTTP, tạo thông báo, đọc tệp và gọi dịch vụ bên ngoài thuộc về ứng dụng. Cách phân chia này giúp các đường xử lý dùng chung một bộ điều kiện dữ liệu.

## Slide 6. Nhóm có 24 giờ chờ và một hạn cố định · 45 giây

**Trên màn hình**

| Trong thời gian chờ | Xem | Lưu về cá nhân | Hủy |
|---|:---:|:---:|:---:|
| Chủ nhóm | Có | Có | Có |
| Thành viên toàn quyền | Có | Có | Không |
| Thành viên chỉ xem | Có | Không | Không |

- Gửi lặp giữ nguyên hạn.
- Đúng hạn, thao tác lưu và hủy bị chặn.

**Hình minh họa.** Dùng sơ đồ trạng thái mục 5.1 của báo cáo. Vẽ đường hủy quay về nhóm hoạt động và ghi “bản đã lưu vẫn còn”.

**Lời trình bày**

> Trong thời gian chờ, nhóm tạm dừng thay đổi nội dung và thành viên. Chủ nhóm được đổi ý trước hạn. Nếu chủ nhóm hủy rồi đặt lịch khác, tác vụ cũ còn giữ hạn ban đầu phải tự bỏ qua. Backend gửi cả ID nhóm lẫn thời hạn dự kiến cho DB để kiểm tra điều này. Lịch quét năm phút không cộng thêm năm phút vào quyền lưu.

## Slide 7. Chọn đích đến cho từng tài liệu · 70 giây

**Trên màn hình**

| Câu hỏi theo thứ tự | Nếu có |
|---|---|
| Người tải đã rời nhóm? | Xóa bản nhóm |
| Tệp đã ở thùng rác nhóm? | Còn hạn thì trả về với hạn cũ, hết hạn thì xóa |
| Tệp hoạt động đã có bản cá nhân? | Xóa bản nhóm, giữ bản cá nhân |
| Tệp hoạt động chưa có bản cá nhân? | Trả về thùng rác người tải, tính từ hạn giải tán |

**Hình minh họa.** Dùng cây quyết định ở mục 5.2. Giữ biểu tượng bản công khai bên ngoài cây và thêm dòng “Bản đã duyệt được giữ nguyên”.

**Lời trình bày**

> Thứ tự kiểm tra quyết định kết quả. Nếu An đã rời nhóm, tên An vẫn là thông tin người đăng nhưng tài liệu nhóm sẽ bị xóa khi giải tán. Nếu An vẫn là thành viên và tệp đã vào thùng rác, hệ thống ưu tiên bảo toàn hạn cũ. Chỉ với tệp đang hoạt động mới cần xét đã có bản cá nhân hay chưa. Bản gốc chia sẻ từ kho cá nhân và bản cá nhân trong thùng rác đều được tính cho tới khi bị xóa vĩnh viễn. Bản công khai được giữ độc lập.

## Slide 8. Gói 20 MB vì sao chỉ trả về 10 MB? · 45 giây

**Trên màn hình**

| Tệp | Dung lượng | Kết quả khi giải tán |
|---|---:|---|
| Chương 1 | 10 MB | Trả cùng gói cho An |
| Bài tập | 4 MB | Tách riêng, còn 2 ngày tại hạn giải tán |
| Đáp án | 6 MB | Bình đã lưu, xóa bản nhóm |

**Hình minh họa.** Vẽ gói đầu vào gồm ba hàng. Nối từng hàng sang một trong ba đích “gói của An”, “thùng rác riêng của An”, “kho của Bình”. Đây là ví dụ minh họa dung lượng.

**Lời trình bày**

> Bài tập đã được xóa riêng cách đây 28 ngày. Nếu khôi phục cả gói rồi kéo theo bài tập, hệ thống vô tình bỏ qua quyết định xóa trước đó. Đáp án đã có bản cá nhân của Bình. Vì thế, gói trả về chỉ còn Chương 1 và được tính lại dung lượng. Khi An khôi phục gói, bài tập vẫn ở thùng rác với hạn riêng.

## Slide 9. Hai khóa ngoại được sửa, không thêm bảng hoặc quan hệ · 50 giây

**Trên màn hình**

| Cột trỏ tới `documents.id` | Hành vi cũ khi mất nguồn | Hành vi mới |
|---|---|---|
| `documents.source_document_id` | `NO ACTION` | `SET NULL` |
| `community_submissions.source_document_id` | `CASCADE` | `SET NULL`, cho phép trống |

- Giữ nguyên bản cá nhân và hồ sơ duyệt.
- Hàm và trigger bảo vệ thời hạn, trạng thái và phạm vi thao tác.

**Hình minh họa.** Giữ nguyên các ô bảng và hai đầu mũi tên trên sơ đồ quan hệ. Chỉ đổi chú thích hành vi xóa. Ghi revision `e5f6a7b8c9d0` ở chân trang.

**Lời trình bày**

> Trước đây, một liên kết nguồn có thể chặn xóa, liên kết khác lại làm mất cả hồ sơ đóng góp. Thiết kế mới cho phép bản độc lập tiếp tục tồn tại sau khi ID nguồn biến mất. Đổi lại, không thể dựa vào cột đó để lần lại toàn bộ lịch sử sau khi nguồn bị xóa. Đối với gói công khai cũ thiếu tệp con, quy trình chặn xóa nguồn để kiểm tra.

## Slide 10. Xóa bản ghi trước, dọn tệp sau khi kiểm tra lại · 55 giây

**Trên màn hình**

```text
DB xác nhận xóa → URL cũ hết hiệu lực
                → Thử khóa tệp → Còn tham chiếu? → Giữ tệp
                                  Hết tham chiếu? → Thử gỡ
                                                     Lỗi → Quét lại
```

**Hình minh họa.** Trở lại ba thẻ ở slide 1. Gạch G101, giữ P202, C303 và K. Chỉ gạch K khi không còn bản hay phiên bản nào tham chiếu.

**Lời trình bày**

> URL mới đi qua API kiểm tra ID, phạm vi và quyền. Khi xóa G101 thành công, đường dẫn nhóm mất hiệu lực với yêu cầu mới dù tệp K vẫn phục vụ Bình. Bộ dọn chỉ gỡ tệp sau khi kiểm tra tham chiếu dưới khóa. Nếu kho gặp lỗi hoặc tiến trình dừng, đối soát định kỳ có thể tìm lại tệp còn dư. Tính năng dọn vật lý mặc định tắt cho tới khi xác minh vùng lưu trữ.

## Slide 11. Ba kết quả kiểm thử có thể kiểm tra lại · 65 giây

**Trên màn hình**

| Phép thử | Kết quả quan sát |
|---|---|
| 9 tài liệu nhóm mẫu | 4 chuyển về thùng rác, 5 bản nhóm bị xóa |
| Hai URL cùng dùng một tệp | URL nhóm trả `404`, URL cá nhân vẫn đọc được |
| Mô phỏng lỗi gỡ tệp | Cặp ứng viên và đã dọn lần lượt là `(1,0) → (1,1) → (0,0)` |

**Hình minh họa.** Dùng ba ô kết quả. Bên dưới ghi “Toàn bộ backend trên môi trường thử nghiệm có 283 ca đạt, 30 ca bỏ qua và 13 cảnh báo”.

**Lời trình bày**

> Bốn và năm là kết quả của chín ID được bố trí có chủ đích trong một ca kiểm thử. Ca HTTP tắt dọn tệp để chứng minh một URL có thể mất quyền trong khi bản khác vẫn đọc được. Ca thứ ba dùng kho cục bộ. Lượt chỉ đọc tìm ra một ứng viên, lượt tiếp theo dọn được một tệp và lượt cuối không còn ứng viên. Các kết quả này chứng minh hành vi chức năng trong môi trường thử, chưa đo hiệu năng trên kho thật.

**Nguồn.** Mục 7 của [báo cáo](./xoa-va-giai-tan.md), `test_document_lifecycle_pg.py`, `test_document_lifecycle_http.py` và `test_trash.py`.

## Slide 12. Kết quả và điều kiện đưa vào sử dụng · 45 giây

**Trên màn hình**

- Quyền khôi phục kết thúc đúng 720 giờ.
- Bản nhóm, bản cá nhân và bản công khai được xét riêng.
- Trước phát hành cần kiểm kê dữ liệu cũ, đóng URL công khai và thử đối soát kho.

**Hình minh họa.** Kết thúc bằng trạng thái của ví dụ đầu bài. G101 đã mất, Bình mở được P202, độc giả mở được C303.

**Lời trình bày**

> Trở lại câu hỏi ban đầu, Bình vẫn giữ bản mình đã lưu. Hệ thống cũng giữ bản cộng đồng, đồng thời thu hồi quyền theo ID nhóm và bảo vệ tệp dùng chung. Phần cần kiểm chứng tiếp là chi phí quét trên kho lớn, hành vi khi nhiều yêu cầu đến đúng hạn và quyền truy cập thực tế tại kho lưu trữ backup/R2 hoặc CDN (phương án minh hoạ triển khai thực tế sau này). Chỉ sau khi đối soát chỉ đọc cho kết quả đúng mới nên bật dọn vật lý.

## Demo tùy chọn trong 2 phút

Chuẩn bị nhóm thử có chủ nhóm, thành viên toàn quyền và thành viên chỉ xem. Dùng dữ liệu tạm, tách khỏi tài khoản và kho thật. Chuẩn bị trước kết quả các ca DB về nhóm đã đến hạn để tránh phải chờ 24 giờ hoặc chỉnh đồng hồ trong buổi bảo vệ.

| Khoảng thời gian | Thao tác | Kết quả cần chỉ cho người xem |
|---|---|---|
| 0–25 giây | Chủ nhóm yêu cầu giải tán | Hiển thị trạng thái chờ, mốc hết hạn và nút hủy |
| 25–50 giây | Mở cùng nhóm bằng tài khoản chỉ xem, sau đó bằng tài khoản toàn quyền | Chỉ tài khoản đủ quyền có nút lưu. Nhấn lưu, quan sát “Đã lưu” |
| 50–70 giây | Chủ nhóm hủy yêu cầu, Bình mở kho cá nhân | Nhóm hoạt động trở lại và Bình vẫn có bản vừa lưu |
| 70–95 giây | Mở thùng rác có một mục 28 ngày và một mục đủ 30 ngày | Mục còn hạn được khôi phục, mục hết hạn bị chặn |
| 95–120 giây | Trình bày kết quả đã chuẩn bị của ca giải tán và ca HTTP | Đối chiếu 4 ID chuyển, 5 ID xóa, URL nhóm trả `404` trong khi URL cá nhân còn đọc được |

Nếu chỉ có 5 phút, dùng các slide 1, 2, 3, 7, 10 và 11. Kết thúc bằng câu trả lời cho ví dụ của Bình và nêu giới hạn kiểm thử. Nếu hội đồng thiên về CSDL, giữ thêm slide 9 và rút ngắn phần demo.

## Câu hỏi phản biện và câu trả lời gợi ý

### 1. Tại sao không xóa dây chuyền mọi bản phát sinh từ tài liệu nguồn?

Bản cá nhân và hồ sơ duyệt có giá trị riêng sau khi nguồn biến mất. Xóa dây chuyền phù hợp với dữ liệu chỉ có ý nghĩa khi tài liệu cha còn tồn tại. Hai liên kết nguồn được chuyển sang `SET NULL` để giữ các bản độc lập.

### 2. Đã gọi là xóa vĩnh viễn, tại sao tệp vẫn còn trên máy chủ?

“Vĩnh viễn” áp dụng cho khả năng khôi phục ID đã xóa trong ứng dụng. Tệp vật lý có thể đang phục vụ bản cá nhân, bản công khai hoặc một phiên bản khác. Kể cả khi đã hết tham chiếu, việc gỡ vật lý còn phụ thuộc cấu hình và tình trạng kho.

### 3. Vì sao vẫn cần backend khi đã đưa quy tắc xuống DB?

DB cần biết các dòng nào có thể đổi cùng nhau và có được phép đổi lúc này hay không. Backend xác thực người dùng, chuyển yêu cầu HTTP thành hành động, cấp nội dung, tạo thông báo và giao tiếp với kho. DB không tự xác minh danh tính đăng nhập chỉ từ ID do ứng dụng gửi vào.

### 4. Người chỉ xem có thể sao chép nội dung bằng cách khác không?

Hệ thống chặn chức năng lưu vào kho cá nhân và các thao tác tải bị giới hạn khi chờ. Một người đã xem nội dung vẫn có thể lưu lại phần đã nhận hoặc chụp màn hình. Không nên cam kết khả năng thu hồi nội dung đã đến thiết bị.

### 5. Tại sao bản cá nhân trong thùng rác vẫn được tính là đã lưu?

Đó là quy tắc nghiệp vụ đã chọn. Bản còn tồn tại cho tới khi bị xóa vĩnh viễn. Giải tán nhóm không được tự khôi phục, gia hạn hay tạo thêm bản vì chủ bản cá nhân từng chọn xóa mềm. Bản này vẫn có thể hết quyền khôi phục theo hạn riêng.

### 6. Nếu người đăng rời rồi tham gia lại thì sao?

Hàm kiểm tra danh sách thành viên và chủ nhóm tại thời điểm phân loại. Hệ thống hiện chưa mô hình hóa riêng từng lần tham gia cho từng tài liệu. Nếu cần một chính sách dựa trên lịch sử rời và tái gia nhập, cần bổ sung căn cứ dữ liệu tương ứng.

### 7. Vì sao không tạo bảng hàng đợi thử lại?

Giới hạn thiết kế yêu cầu giữ nguyên tập bảng và quan hệ. Đối soát định kỳ có thể tìm lại đối tượng chưa được dọn mà không cần lưu từng nhiệm vụ. Chi phí là phải liệt kê kho và thiếu lịch sử thử lại chi tiết theo từng tệp.

### 8. Có bảo đảm không mất dữ liệu trong mọi trường hợp không?

Các ca đã chạy kiểm chứng những điều kiện cụ thể, gồm rollback ở DB, kiểm tra tham chiếu, khóa đang bận và lỗi gỡ tệp mô phỏng. Hệ thống vẫn cần bản sao lưu, kiểm kê các đường dẫn cũ, kiểm thử nhiều phiên và xác minh kho thật. Không có bằng chứng cho một cam kết tuyệt đối.

### 9. Có thể dùng số 283 để nói riêng tính năng này có 283 ca kiểm thử không?

Không. Đây là số ca đạt của toàn bộ backend ở lần kiểm chứng đã ghi nhận. Khi nói riêng chức năng này, nên dẫn sáu ca tích hợp trực tiếp, nhóm ca kiểm tra router và từng kết quả quan sát được ở slide 11.
