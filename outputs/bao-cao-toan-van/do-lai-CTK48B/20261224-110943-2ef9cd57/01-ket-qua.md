# Kết quả thực nghiệm ngày 24/12/2026 · CTK48B

Phiên 20261224-110943-2ef9cd57. PostgreSQL 18.7, pgvector 0.8.7, Alembic f6a7b8c9d0e1, Apple M1 Pro 32 GiB, Docker 7,75 GiB. Dữ liệu tổng hợp. Không có khảo sát người dùng. Toàn bộ số đo mới nằm trong phiên này.

| Hạng mục | Kết quả chính | Bằng chứng tương đối |
|---|---|---|
| Kiểm thử được chọn | 190/191 đạt lần đầu. Tạo DB trống trong cụm đã có vai trò foundation_purge_owner gây lỗi. Chạy riêng 2 ca của tệp migration trên cụm mới, cả 2 đạt. Có ca trùng giữa hai lượt, không cộng dồn. | tests/pytest.xml, tests/chain.xml, environment/clean-test.log |
| Phiên bản và giải tán | Xung đột V1 cho HTTP 200 và 409. Hoàn tác giữ năm dòng. Ma trận chín tài liệu chuyển bốn, xóa năm. | tests/pytest.xml, mã test_document_lifecycle_pg.py và test_document_lifecycle_http.py trong dự án |
| Kho học liệu | Nộp hợp lệ 200, nộp trùng khi đang chờ 409. Mười cặp duyệt đồng thời, mỗi cặp tạo một bản công khai. | library/flow.json, http/flow5.log |
| Tệp dùng chung | Tệp A còn sau khi xóa bản cá nhân. Tệp B chỉ do phiên bản tham chiếu được giữ đến khi bỏ dòng cuối và chạy dọn. Tệp B là ca riêng dựng bằng SQL. | storage/references.csv, scripts/flows.py |
| Nhận và thu hồi | 11 lượt accepted có một bản nhận và HTTP 500 khi dựng phản hồi. Một lượt withdrawn không có bản nhận. | tests/shares.csv, tests/share6.log |
| GIN | 17 tài liệu khớp “tiền thứ tự”, trung vị 12,579 → 2,025 ms. 4.061 tài liệu khớp “dữ liệu”, 19,220 → 18,065 ms. | gin/results.csv, gin/query.sql và kế hoạch JSON |
| Thống kê | 100 tài liệu, A/B/C lần lượt 109,620 / 10,339 / 10,359 ms, số lệnh 101/1/1. Phép đo độc lập 9,835 ms. | stats/abc.csv, stats/integrated.csv |
| Tìm kiếm | 21, 19 và 21 câu đúng trên 24 câu đánh giá. Thiếu căn cứ trả ứng viên 0, 6, 0 trên 6 câu. Không thấy kết quả cấm trong 6 ca. | retrieval/verified/hybrid_benchmark.json |
| Lỗi trích bước | Hàm trả lời thiếu cả ba bước trên các đoạn tách từ tệp gốc. Nguyên mục có đủ bước nhưng thêm câu Inorder. | ocr/preorder.json |
| Đọc tệp và HTTP | 28 tệp cho trạng thái full. 576 yêu cầu sau khi trừ làm nóng đều nhận HTTP 200. | ocr/files.csv, http/load.csv |

Bộ kiểm thử tự động có cả phần dùng đối tượng giả lập. Các kịch bản thử bổ sung không nằm trong số 191. Tệp check.txt chứa tính lại từ dữ liệu thô. Ký hiệu verified/ đánh dấu lần đã nối đúng bộ nhớ đệm tạo vector và xác nhận 0/60 câu chuyển sang dự phòng. Kết quả hybrid trong retrieval/ ở cấp trên có 60/60 lần dự phòng, chỉ giữ để chẩn đoán.

Trong gin/results.csv, lượt -2, -1, 0 dùng làm nóng. Tên kế hoạch có dạng chỉ số cụm từ – lượt – điều kiện, với 0 là không có chỉ mục GIN được xét và 1 là có. Khối đệm sử dụng số của nút gốc. Trong stats/abc.csv, lượt 0 dùng làm nóng. stats/integrated.csv đã loại lượt này. Trong http/load.csv bỏ round 0.
