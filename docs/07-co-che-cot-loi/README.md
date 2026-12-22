---
title: Một tài liệu đi qua hệ thống như thế nào?
---

# Một tài liệu đi qua hệ thống như thế nào?

Đây là trang minh hoạ luồng end-to-end hiện hành. Nó giúp người đọc nối ba kho, API, PostgreSQL, worker và AI; xem đặc tả chi tiết tại [10. Tra cứu và hỗ trợ AI](../05-tinh-nang/10-tra-cuu-ho-tro-AI-va-goi-y-noi-dung.md) và [UC-07](../requirements/use-cases/UC07_AI_ASSISTED_RETRIEVAL_AND_INSIGHTS.md).

An có một đề cương dài 40 trang. Bình cần biết hạn nộp bài. Hai bạn muốn tìm đúng câu, kiểm tra được nguồn và chỉ chia sẻ cho người cần đọc. Hãy theo dõi cùng một tệp qua ba bước.

## 1. Ai được xem?

```mermaid
flowchart LR
 A["An tải đề cương"] --> B["Kho cá nhân"]
 B --> C{"Bình đã nhận bản sao?"}
 C -->|Chưa| D["Không đọc được bản riêng của An"]
 C -->|Có| E["Mở bản trong kho của Bình"]
```

An có thể giữ bản riêng trong **kho cá nhân**, cộng tác trong **kho nhóm** hoặc gửi học liệu để xét duyệt vào **kho học liệu**. Đây là ba cách sử dụng. Tệp cá nhân không tự động được công bố. Trong ví dụ này An chia sẻ trực tiếp cho Bình. Khi lượt chia sẻ được chấp nhận (thủ công hoặc tự động), hệ thống tạo bản sao trong kho của Bình. Bình tra cứu trên bản sao có mã tài liệu riêng. Quyền đọc bản gốc của An vẫn được kiểm tra độc lập.

## 2. Vì sao tải xong vẫn phải chờ?

```mermaid
flowchart TD
 U["Trình duyệt React"] -->|Tải tệp| A["API FastAPI"]
 A --> F["Kho tệp lưu bản gốc"]
 A --> D["PostgreSQL lưu thông tin và quyền"]
 D --> Q["Lượt lập chỉ mục"]
 Q --> W["Worker đọc văn bản đã trích xuất"]
 W --> C["Các đoạn có vị trí nguồn"]
 C --> T["Tra cứu văn bản"]
 C --> V["Tạo vector biểu diễn nghĩa khi có dịch vụ"]
 V --> S["Tra cứu theo nghĩa"]
 U -->|Xem tiến độ| A
```

Hãy hình dung bản gốc là cuốn sách, còn chỉ mục là phiếu tra cứu. API có thể lưu sách trước khi worker làm xong phiếu. Mã SHA-256 giúp nhận diện nội dung tệp. Khi tìm theo nghĩa, hệ thống cần dùng vector phù hợp với phiên bản nội dung và mô hình đang dùng.

**Cách đọc tiến độ.** Worker vẫn gửi tín hiệu hoạt động chưa chắc đã ghi thêm dữ liệu. Ví dụ, trong lúc chờ hạn mức dịch vụ, thời điểm báo còn hoạt động (`heartbeat_at`) có thể mới hơn lần ghi tiến độ (`progress_at`). Hãy xem trạng thái trước khi tải lại.

## 3. Từ kết quả tìm kiếm đến câu trả lời

Giả sử đề cương có câu **“Hạn nộp báo cáo là ngày 15 tháng 5.”** Đây là dữ liệu minh hoạ. Tìm kiếm giúp Bình chọn đúng tệp. Hỏi đáp trong tệp giúp Bình kiểm tra đúng đoạn.

| Thao tác | Hệ thống làm gì? | Bình kiểm tra gì? |
| --- | --- | --- |
| Tìm “hạn nộp” | Đối chiếu từ trong tiêu đề hoặc nội dung theo trường đã chọn | Kết quả khớp ở đâu? |
| Tìm “khi nào phải gửi bài” ở chế độ kết hợp | Kết hợp thứ hạng theo từ và theo nghĩa khi có vector | Có kết quả theo nghĩa hay chỉ theo từ? |
| Mở đề cương và hỏi “Hạn nộp báo cáo là ngày nào?” | Tìm đoạn phù hợp trong tệp được phép đọc và chọn trích dẫn | Mở nguồn, đối chiếu ngày và tên bài |
| Hỏi “Phòng thi ở đâu?” | Nếu thiếu căn cứ, trả về trạng thái thiếu thông tin | Không suy đoán phòng thi |

```mermaid
flowchart LR
 Q["Câu hỏi trong tệp được phép đọc"] --> I{"Chỉ mục sẵn sàng?"}
 I -->|Chưa| N["not_ready · chờ xử lý"]
 I -->|Rồi| E{"Đủ căn cứ?"}
 E -->|Có| A["answered · trích câu và nguồn"]
 E -->|Không| B["insufficient · chưa đủ thông tin"]
```

Nếu dịch vụ vector gián đoạn, phần tìm theo từ vẫn có thể trả kết quả khi được chọn. Nếu chỉ chọn tìm theo nghĩa, hãy kiểm tra cảnh báo trước khi kết luận kho không có tài liệu.

**Đọc tiếp** · [Kịch bản bảo vệ](./bao-ve.md) · [Quyền truy cập](../03-kien-truc/bao-mat-va-phan-quyen.md) · [Chi tiết AI và tra cứu](../05-tinh-nang/10-tra-cuu-ho-tro-AI-va-goi-y-noi-dung.md)

[Mở bộ năm ảnh minh chứng để trình chiếu](./minh-chung.md)

**Đọc tiếp:** [hướng dẫn local](../02-huong-dan-local/README.md) để chạy luồng, hoặc [QA và giới hạn](../06-kiem-thu-va-han-che/README.md) để xem mức độ đã kiểm chứng.
