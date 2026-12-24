---
title: Năm màn hình từ chia sẻ đến kiểm chứng
---

# Từ bản riêng của An đến câu trả lời của Bình

Ảnh chụp giao diện React kết nối FastAPI và PostgreSQL tạm ngày 13/12/2026. Dữ liệu, hai tài khoản và đoạn văn được tạo cho buổi thử. Thao tác tạo bản sao dùng hàm chia sẻ của backend. Đoạn đã lập chỉ mục được chuẩn bị sẵn để thử hỏi đáp khi không có dịch vụ embedding. Bộ ảnh không đo thời gian xử lý PDF hay độ chính xác của mô hình.

## 1. Bình mở đường dẫn bản gốc

Bình thấy “Không tìm thấy tài liệu”. Hệ thống không tiết lộ nội dung riêng của An qua đường dẫn này.

![Thông báo khi Bình mở bản gốc](./images/before.png)

## 2. Bình đọc bản sao

Hãy chỉ vào dòng **Người chia sẻ** và ngày nộp trong tab **Nội dung OCR**. Đây là hai chi tiết để đối chiếu sau khi hỏi.

![Bản sao ghi người chia sẻ là An](./images/after.png)

## 3. Nội dung đã có, chỉ mục còn chờ

Thấy văn bản trên màn hình chưa có nghĩa là phần hỏi đáp đã sẵn sàng. Trong lúc chờ, Bình có thể quay lại đọc văn bản.

![Tab hỏi đáp khi chỉ mục chưa sẵn sàng](./images/pending.png)

## 4. Hỏi đúng dữ kiện

Câu “Hạn nộp báo cáo là ngày nào?” trả về ngày 15 tháng 5. Chọn **Mở** tại phần trích dẫn để so với đoạn gốc.

![Câu trả lời có trích dẫn tới bản của Bình](./images/answer.png)

## 5. Hỏi ngoài nội dung

Với câu “Phòng thi ở đâu?”, hệ thống báo thiếu thông tin. Khác với bước 3, chỉ mục đã sẵn sàng nhưng đoạn văn không có địa điểm thi.

![Kết quả thiếu căn cứ](./images/empty.png)

[Trở lại kịch bản 5 phút](./bao-ve.md) · [Kết quả kiểm thử](../06-kiem-thu-va-han-che/ke-hoach-dong-bo-docs.md)
