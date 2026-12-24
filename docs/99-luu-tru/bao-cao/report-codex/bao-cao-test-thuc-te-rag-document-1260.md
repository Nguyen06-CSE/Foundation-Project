# Báo cáo kiểm thử thực tế hỏi đáp RAG — tài liệu 1260

Ngày kiểm thử: **03/12/2026**  
Tài khoản: **Nguyễn Văn An (`sv_an`)**  
Kho: **Kho cá nhân**  
Tài liệu: **`personal/documents/1260` — `rag-question-regression`**  
Tài liệu mẫu: [rag-question-regression.md](../../test-case/file-upload/rag-question-regression.md)

## 1. Mục tiêu

Kiểm tra trực tiếp toàn bộ luồng từ upload Markdown đến lập chỉ mục, tạo vector, hiển thị gợi ý câu hỏi và hỏi đáp có dẫn nguồn. Bộ thử tập trung vào các vấn đề đã quan sát trên tài liệu `personal/documents/1259`: câu định nghĩa tiếng Việt, cụm “là gì”, câu dẫn đệ quy, danh sách Preorder và câu hỏi không có căn cứ.

## 2. Cách thực hiện

1. Đăng nhập webapp local bằng tài khoản seed `sv_an`.
2. Upload file `rag-question-regression.md` vào kho cá nhân.
3. Hệ thống tạo tài liệu `1260`, index run `#1337`.
4. Chạy worker giới hạn đúng tài liệu:

   ```bash
   PYTHONPATH=backend .venv/bin/python -u -m app.services.index_worker --once --document-id 1260
   ```

5. Theo dõi trên tab **Hỏi đáp cùng AI** và ghi câu trả lời, thời gian hiển thị, citation và mục nguồn.

## 3. Kết quả upload và lập chỉ mục

| Chỉ số | Kết quả thực tế |
|---|---|
| Tài liệu tạo | `1260` |
| Index run | `#1337` |
| Trạng thái cuối | `Sẵn sàng` |
| Số đoạn nhận diện | `19` |
| Vector lưu thành công | `19/19` |
| Coverage | `4/4 mục`, `100%` |
| Nguồn | Markdown |
| Thời gian worker ghi nhận | Bắt đầu 15:09:38, hoàn tất khoảng 15:10:09 ngày 03/12/2026 |

Giao diện hiển thị đúng trạng thái **Sẵn sàng — Sẵn sàng tìm kiếm và hỏi đáp**, cùng thông tin `19/19 đoạn đã có vector`.

## 4. Câu hỏi người dùng đã nêu

| Câu hỏi | Kết quả thực tế | Đánh giá |
|---|---|---|
| Cây nhị phân tìm kiếm là gì? | “Cây nhị phân tìm kiếm (BST) là cây nhị phân trong đó với mỗi nút, mọi khóa trong cây con trái nhỏ hơn khóa của nút và mọi khóa trong cây con phải lớn hơn khóa của nút.” | Đạt. Đúng chủ thể, đầy đủ điều kiện, có citation tài liệu `1260`, mục “Cây và cây nhị phân”. |
| Tập rỗng cũng được coi là gì? | “Tập rỗng cũng được coi là một cây và gọi là cây rỗng.” | Đạt. Trả đúng câu gốc, có citation cùng mục. |
| Giả sử ta có n là gì? | “Giả sử ta có n là một nút đơn độc và k cây T1, T2, ..., Tk với các gốc khác nhau.” | Đạt một phần. Đúng câu gốc và citation mục “Mô tả đệ quy”, nhưng câu trả lời dừng ở mệnh đề đầu, chưa bao quát phần tiếp theo mô tả cây `T`. |

Ba câu trên chạy trong khoảng `0,0–0,7 giây` theo thời gian hiển thị trên giao diện.

## 5. Câu hỏi hồi quy mở rộng

| Câu hỏi | Kết quả thực tế | Đánh giá |
|---|---|---|
| Cây là gì? | “Cây là một cấu trúc dữ liệu gồm các nút và các cạnh nối giữa các nút.” | Đạt. Sau khi tải lại frontend/backend, câu tổng quát đã chọn đúng câu định nghĩa cây thay vì câu định nghĩa cây nhị phân. |
| Nút lá là gì? | “Nút lá là nút không có con.” | Đạt. Không còn mất khái niệm `lá` do chuẩn hóa dấu. |
| Phép duyệt Preorder được thực hiện theo các bước nào? | “Phép duyệt Preorder được thực hiện theo các bước sau:” | Không đạt. Hệ thống trả câu dẫn nhưng bỏ các bước 1–3 dù chúng có trong tài liệu. Nguyên nhân cần kiểm tra việc chia nội dung thành chunk trước khi chọn span. |
| Theo tài liệu, kết quả Preorder của cây minh họa là gì? | “Tài liệu này không nêu màu sắc yêu thích của người dùng, ngày sinh của người dùng hoặc giá trị Preorder của một cây minh họa cụ thể khi hình minh họa không được cung cấp.” | Không đạt. Đây là câu phủ định chứa từ khóa `Preorder`, nhưng không trả trạng thái thiếu căn cứ. Hệ thống cần nhận diện câu phủ định và loại câu không phải đáp án trực tiếp. |

## 6. Gợi ý câu hỏi

Sau khi index sẵn sàng, giao diện hiển thị:

- `Cây là gì?`
- `Tập rỗng cũng được coi là gì?`
- `Cây nhị phân là gì?`
- `Cây nhị phân tìm kiếm (BST) là gì?`
- `Nút gốc là gì?`

Các nút gợi ý chỉ điền câu hỏi vào ô nhập, không tự gửi request. Đây là hành vi đúng với yêu cầu giảm tải provider. Tuy nhiên danh sách hiện chỉ lấy các mệnh đề định nghĩa và giới hạn năm mục; chưa có gợi ý cho câu hỏi quy trình Preorder hoặc phần mô tả đệ quy đầy đủ.

## 7. Minh chứng

- [Ảnh kết quả câu hỏi “Giả sử ta có n là gì?”](../../test-case/bao-cao-test-rag-cai-thien/03-gia-su-ta-co-n.png)
- [Ảnh câu hỏi Preorder chưa đủ căn cứ](../../test-case/bao-cao-test-rag-cai-thien/04-preorder-thieu-can-cu.png)

## 8. Kết luận

Luồng upload, lập chỉ mục và embedding hoạt động thực tế trên tài liệu Markdown mới. Ba câu hỏi người dùng đưa ra đã tìm được đoạn đúng; câu hỏi `Nút lá` và `Cây` cũng cho thấy cải thiện sau khi sửa chuẩn hóa tiếng Việt.

Chức năng chưa thể nghiệm thu hoàn toàn vì còn hai lỗi chất lượng rõ ràng:

1. Bộ chọn trả câu dẫn của danh sách nhưng chưa lấy các chunk hoặc dòng liệt kê kế tiếp.
2. Bộ chọn có thể trả một câu phủ định/ghi chú không phải đáp án khi câu đó chứa thuật ngữ truy vấn.

Vì vậy kết quả hiện tại phù hợp để chứng minh pipeline PostgreSQL → chunk → embedding → citation đã chạy, nhưng chưa đủ để tuyên bố hỏi đáp đã hiểu câu hỏi tổng quát. Bước sửa tiếp theo cần ưu tiên giữ quan hệ giữa câu dẫn và các chunk liền kề, nhận diện phủ định, rồi chạy lại đúng bộ thử này trên tài liệu `1260`.
