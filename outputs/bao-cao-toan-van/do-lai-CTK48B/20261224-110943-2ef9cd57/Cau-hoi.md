# Câu hỏi hội đồng

1. Tại sao phải tạo hai bản ghi khi chỉ có một tệp?

Bản cá nhân và bản công khai có quyền, phạm vi và vòng đời khác nhau. Trong thử nghiệm sau duyệt có hai dòng documents, một dòng document_versions và đúng một tệp gốc. Xóa bản cá nhân vẫn giữ được tệp và người dùng khác vẫn đọc được thông tin bản công khai.

Trang 48–49 · library/flow.json, storage/references.csv.

2. Nếu không còn dòng documents thì xóa ngay tệp được chưa?

Chưa. Lịch sử phiên bản có thể còn trỏ đến đường dẫn đó. Hàm document_file_used kiểm tra cả các đường dẫn được quản lý trong documents và file_path trong document_versions. Tệp B được giữ khi còn một phiên bản và chỉ biến mất sau khi bỏ tham chiếu cuối rồi chạy dọn thành công.

Trang 43, 49 · storage_cleanup.py, environment/schema.sql.

3. MVCC đã hỗ trợ đồng thời, vì sao còn cần khóa dòng?

Hai yêu cầu có thể bắt đầu từ cùng phiên bản đã đọc. Khi ghi, ứng dụng khóa tài liệu rồi so sánh số phiên bản dự kiến với lịch sử mới nhất. Một yêu cầu ghi V2, yêu cầu còn lại bị từ chối với HTTP 409. Lịch sử chỉ có V2 và V1.

Trang 21, 34, 47 · _lock_document, test_two_writers_from_same_version.

4. Qua đâu biết giao dịch xóa có tính nguyên tử?

Nhóm tạo một tham chiếu cản bước xóa tài liệu sau bước xóa lịch sử. PostgreSQL báo lỗi khóa ngoại 23503. Khi hoàn tác, năm dòng V2–V6 vẫn còn. Ở tầng HTTP, tình huống có tham chiếu trả 409. Việc dọn tệp là bước riêng sau commit.

Trang 47 · test_rollback_on_favorite và test_personal_purge_rollback_and_commit.

5. HTTP 500 có đồng nghĩa giao dịch đã bị hủy không?

Không. Trong 11 lượt nhận, cơ sở dữ liệu đã ghi accepted và lưu một bản cho người nhận. Sau commit, FastAPI gặp lỗi khi lấy nhãn của tài liệu để dựng phản hồi. Cần kiểm tra kết quả trong DB, nạp đủ dữ liệu để trả về rồi thử lại cả trạng thái lẫn mã HTTP.

Trang 51 · backend/app/routers/shares.py, tests/share6.log, tests/shares.csv.

6. Tại sao UNIQUE có điều kiện và EXCLUDE cùng xuất hiện?

Chỉ mục duy nhất kiểm tra tổ hợp người gửi, người nhận và nguồn khi lời mời còn pending. EXCLUDE xử lý bài toán khác. Các sự kiện cùng tài liệu, người dùng và hành động không được có khoảng dedup_window chồng lấn khi thuộc diện kiểm tra. Cửa sổ không có giá trị được bỏ qua.

Trang 35, 38 · uq_document_share_pending và excl_activity_window trong schema.sql.

7. GIN có làm mọi truy vấn nhanh gấp sáu lần không?

Không. Với 17 tài liệu khớp “tiền thứ tự”, trung vị từ 12,579 còn 2,025 ms. Với 4.061 tài liệu khớp “dữ liệu”, hai con số là 19,220 và 18,065 ms. GIN giúp xác định dòng ứng viên, còn máy chủ vẫn lấy dữ liệu và xếp hạng. Đây là thời gian thực thi SQL đã làm nóng.

Trang 52–53 · gin/results.csv, gin/0-1-0.json và gin/0-1-1.json.

8. Hàm PostgreSQL có phải nguyên nhân tăng tốc 10,58 lần?

So với vòng lặp 101 lệnh, gọi hàm một lần có trung vị thấp hơn khoảng 10,58 lần. Tuy nhiên, SQL theo lô trực tiếp đạt 10,339 ms, gần bằng hàm ở mức 10,359 ms. Đối chứng B cho thấy phần lợi ích chính đến từ xử lý theo tập. Hàm giúp dùng chung công thức và kiểm soát cập nhật.

Trang 57–58 · scripts/measure.py, stats/abc.csv.

9. Vì sao không lấy 45/48 để kết luận tìm kết hợp tốt hơn?

Trong 48 câu có 24 câu hiệu chỉnh. Trên 24 câu đánh giá độc lập, từ khóa và kết hợp đều đạt 21/24, còn vector đạt 19/24. Tìm vector riêng vẫn trả ứng viên cho sáu câu thiếu căn cứ. Hit@5 chỉ phản ánh có đúng tài liệu trong năm kết quả đầu.

Trang 54 · retrieval/verified/hybrid_benchmark.json.

10. Hệ thống có thực sự dùng mô hình sinh để trả lời không?

Chưa. Mô hình embedding biểu diễn nội dung để truy xuất. Hỏi đáp chọn đoạn và tóm tắt chọn câu trong nguồn. Khi tách câu dẫn Preorder khỏi danh sách, hàm chỉ chọn câu dẫn. Khi đưa nguyên mục vào, hàm giữ cả ba bước nhưng lẫn câu về Inorder. Cần đánh giá cả căn cứ, độ đầy đủ và phạm vi câu trả lời.

Trang 55 · evidence_text.py, chunking.py, ocr/preorder.json.