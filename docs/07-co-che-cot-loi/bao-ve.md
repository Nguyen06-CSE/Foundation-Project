---
title: Kịch bản bảo vệ trong 5 phút
---

# Kịch bản bảo vệ trong 5 phút

Chuẩn bị hai tài khoản thử An và Bình ở hai trình duyệt. Tạo PDF có lớp chữ, đặt tên “Đề cương học phần”, ghi câu “Hạn nộp báo cáo là ngày 15 tháng 5.” cùng vài đoạn mô tả bài tập. Bỏ thông tin về phòng thi. Chuẩn bị thêm một bản đã lập chỉ mục với tên dễ phân biệt. Chạy [API, worker và giao diện](../02-huong-dan-local/khoi-chay-he-thong.md) và thử trước cả hai câu hỏi.

| Thời gian | Trình chiếu hoặc thao tác | Lời dẫn |
| --- | --- | --- |
| 0:00–0:30 | Đặt câu hỏi về hạn nộp | “Nếu có hàng trăm đề cương, làm sao biết câu trả lời thuộc đúng môn và đúng tài liệu?” |
| 0:30–1:20 | An tải PDF vào kho cá nhân. Bình thử mở đường dẫn nội bộ trước khi được chia sẻ | “Biết địa chỉ tài liệu có đủ để đọc không?” Kiểm tra Bình không thấy nội dung. |
| 1:20–2:10 | An chia sẻ cho Bình. Mở sơ đồ xử lý ở [bài minh hoạ](./README.md) | “Bản gốc đã lưu. Tiến trình nền đang chuẩn bị các đoạn để tra cứu.” |
| 2:10–3:10 | Bình mở bản sao trong kho cá nhân sau khi chấp nhận chia sẻ, tìm theo tên rồi thử cụm từ gần nghĩa trong phạm vi phù hợp | Chỉ ra trường khớp trên kết quả. Nếu chờ lâu, chuyển sang bản đã chuẩn bị và nói rõ việc chuyển bản. |
| 3:10–4:20 | Hỏi hạn nộp, mở trích dẫn rồi hỏi phòng thi | “Mời thầy cô đối chiếu ngày trên bản gốc. Với câu thứ hai, tài liệu có đủ căn cứ không?” |
| 4:20–5:00 | Quay lại sơ đồ ba trạng thái | “Em đánh giá kết quả qua quyền đọc, khả năng lần về nguồn và cách hệ thống xử lý khi thiếu dữ liệu.” |

## Câu hỏi phản biện

**Tại sao cần cả hai cách tìm?** Mã môn hoặc tên riêng thường cần khớp chữ. Câu diễn đạt khác từ có thể hưởng lợi từ vector. Để so sánh, dùng cùng tài khoản, phạm vi và truy vấn, rồi ghi vị trí của tài liệu đúng ở từng chế độ.

**AI có tự viết đáp án không?** Trong nhánh trích xuất ở `backend/app/services/evidence_text.py`, câu trả lời là phần văn bản được chọn kèm nguồn. Trích đúng chữ vẫn có thể sai ngữ cảnh, chẳng hạn nhầm hạn nộp bản nháp với bản cuối. Cần mở đoạn nguồn.

**Nếu demo gặp lỗi thì sao?** Với `not_ready`, xem tiến độ và chuyển sang bản sẵn sàng. Với `insufficient`, mở văn bản kiểm tra căn cứ. Nếu hết hạn mức vector, thử tìm theo từ và nêu rõ chế độ đang chạy. Không dùng kết quả đó để chứng minh tìm theo nghĩa.

**Có chứng minh được hiệu năng ở quy mô lớn không?** Một lần demo chỉ minh hoạ hành vi. Muốn kết luận cần công bố kích thước kho, bộ câu hỏi, tỷ lệ tìm đúng trong nhóm kết quả đầu và độ trễ đo được.

[Mở bộ năm ảnh minh chứng để trình chiếu](./minh-chung.md)
