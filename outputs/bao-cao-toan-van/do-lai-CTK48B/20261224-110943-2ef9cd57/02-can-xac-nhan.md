# Giới hạn và thông tin còn thiếu

1. **Lỗi đã xác nhận.** HTTP 500 trong luồng nhận chia sẻ sau khi PostgreSQL đã ghi dữ liệu. [CẦN BỔ SUNG: bản vá và kết quả kiểm thử lại nếu muốn tuyên bố lỗi đã hết]. Không sửa mã trong phiên này.
2. **Trích dẫn Preorder.** Hàm xử lý đoạn có thể bỏ sót ba bước. [CẦN BỔ SUNG: lần kiểm tra trọn luồng qua giao diện, lập chỉ mục và hỏi đáp sau khi sửa cách chia đoạn]. Đã kiểm tra lại phần văn bản của tệp Markdown gốc.
3. **Dịch vụ ngoài.** [CẦN BỔ SUNG: phép đo có gọi mới dịch vụ embedding khi có quyền và ngân sách]. Chưa gửi dữ liệu tới nhà cung cấp, đã chạy lại truy xuất với vector thực lưu đệm. Chưa thử kho R2.
4. **Phông cũ.** [CẦN BỔ SUNG: bản gốc và bản chữ chuẩn để kết luận nguyên nhân các ký tự ô vuông ở hình 10 hoặc đánh giá độ chính xác OCR]. Không cần ảnh mới cho phần trình bày hiện tại.
5. **Trải nghiệm thực tế.** Nhóm xác nhận chưa có người dùng thử. Đo tải HTTP cục bộ sử dụng phiên tự động và mã xác thực thử. Không đo đăng nhập, giao diện trình duyệt, mức phục vụ tối đa hoặc độ trễ mạng trường.
6. **Mã và tài liệu.** TC-LIB-01/02 dùng đường dẫn, trạng thái khác. Phiên này quan sát trực tiếp POST /library/submissions/ trả HTTP 200 và bản công khai có is_public. Báo cáo bám theo luồng chủ dự án xác nhận và lần chạy. Chưa sửa tài liệu kịch bản cũ.
7. **Phạm vi.** Đã kiểm tra tệp dùng chung ở các tình huống nêu rõ. Không kết luận mọi luồng, mọi dịch vụ lưu trữ đều đã qua kiểm thử. Chưa đo phân bố tài liệu thật quy mô trường, thời gian xử lý trọn luồng worker hoặc mọi loại văn bản quét.
