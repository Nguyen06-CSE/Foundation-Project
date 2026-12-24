# Các điểm cần xác nhận

1. [CẦN BỔ SUNG: cần PostgreSQL tạm có `unaccent` và `vector`, hoặc quyền Docker socket; phiên này không mở được DB/cổng loopback].
2. [CẦN BỔ SUNG: chạy migration sạch, schema inspection, GIN, stats A/B/C và lifecycle sau khi DB khả dụng].
3. [CẦN BỔ SUNG: chạy retrieval 60 câu mới; chưa thể xác nhận Hit@5, forbidden leak hay no-evidence].
4. [CẦN BỔ SUNG: xác nhận quyền dùng corpus/tệp OCR và có được gọi provider embedding thật không].
5. [CẦN BỔ SUNG: chạy HTTP localhost/UI thật nếu muốn kết luận gần sử dụng].

Chưa có cơ sở kết luận đạt/không đạt DB, GIN, thống kê, storage, kho học liệu, OCR/RAG hoặc tải đồng thời.
