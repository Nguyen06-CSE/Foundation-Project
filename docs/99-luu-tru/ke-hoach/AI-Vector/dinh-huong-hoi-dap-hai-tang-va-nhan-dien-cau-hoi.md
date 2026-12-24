# Định hướng hỏi đáp hai tầng và cải thiện nhận diện câu hỏi

Ngày ghi nhận: **03/12/2026**. Trạng thái: **định hướng đã bắt đầu triển khai ở tầng RAG cơ bản; phần LLM nâng cao vẫn là đề xuất**.

## 1. Yêu cầu và lý do hình thành

Sự phổ biến của AI mở ra khả năng hỗ trợ người học thông qua hỏi đáp, giải thích kiến thức và tóm tắt học liệu. Trong thư viện số, các chức năng này giúp người dùng tiếp cận nội dung cần thiết mà vẫn có thể kiểm chứng với tài liệu gốc.

Để tiết kiệm chi phí và sử dụng tài nguyên hợp lý, hệ thống ưu tiên trả lời câu hỏi cơ bản bằng nội dung có sẵn trong tài liệu khi nhận diện được căn cứ phù hợp. Những yêu cầu giải thích sâu, suy luận hoặc tổng hợp nhiều nguồn được định hướng kết hợp với mô hình ngôn ngữ lớn (LLM). Hiện chưa đủ dữ liệu về nhu cầu người dùng và hạ tầng để quyết định chạy LLM cục bộ hay dùng dịch vụ đám mây; ưu tiên đánh giá các model có chất lượng tốt đối với tiếng Việt.

Hỏi đáp và tóm tắt là công cụ hỗ trợ học tập. Tài liệu không khẳng định AI là cách học nhanh nhất trong mọi trường hợp hoặc thay thế việc đọc và kiểm chứng nguồn.

## 2. Cách hệ thống cơ bản tạo câu trả lời

Trước khi nhận câu hỏi, worker thu thập Markdown và văn bản trích xuất/OCR, loại phần trùng, chia đoạn và giữ thông tin nguồn. PostgreSQL lưu đoạn văn bản, dữ liệu tìm kiếm toàn văn và embedding để dùng lại.

Khi người dùng gửi câu hỏi:

1. API kiểm tra quyền đọc và chỉ mục hiện hành của tài liệu đang mở.
2. Hệ thống sử dụng tín hiệu từ khóa và embedding truy vấn khi khả dụng để tìm các đoạn ứng viên. Embedding biểu diễn mức gần nghĩa, không tự tạo câu trả lời.
3. Bộ chọn câu so khớp câu hỏi với câu gốc trong các đoạn, xếp hạng và áp dụng điều kiện chọn đáp án.
4. Khi có câu đạt điều kiện, hệ thống trả câu nguyên văn kèm dẫn nguồn. Khi không có, trả trạng thái thiếu căn cứ. Khi chỉ mục chưa sẵn sàng, trả trạng thái tương ứng thay vì kết luận tài liệu không có đáp án.
5. Người dùng mở đoạn nguồn để kiểm tra lại ngữ cảnh; quyền và phiên bản nội dung được kiểm tra lại lúc mở.

Tóm tắt cơ bản cũng chọn câu đại diện từ nội dung đã lập chỉ mục, giữ nguồn và tái sử dụng kết quả theo phiên bản chỉ mục. Cả hai chức năng không cần LLM sinh văn bản trong luồng hiện tại, nhưng việc lập chỉ mục và truy vấn ngữ nghĩa vẫn có thể phát sinh chi phí embedding.

## 3. Vấn đề đã được người dùng ghi nhận

| Câu hỏi thử nghiệm | Kết quả được báo lại | Vấn đề cần đánh giá |
|---|---|---|
| Cây là gì? | “Ta có thể định nghĩa cây dưới dạng đệ quy như sau:” | Chọn câu dẫn nhập nhưng thiếu phần định nghĩa phía sau |
| Nút lá là gì? | “nút lá là nút không có cha” | Sai kiến thức hoặc gán sai chủ thể; cần đối chiếu văn bản OCR và câu nguồn |
| Nút gốc | “nút không có cha” | Cần giữ chủ thể/ngữ cảnh để đáp án tự đủ nghĩa |
| Cây nhị phân là gì? | “biểu diễn cây nhị phân T” | Chọn cụm liên quan thay vì định nghĩa |
| Kết quả Preorder của cây minh họa là gì? | Chưa đủ căn cứ | Cần kiểm tra đáp án có trong text hay chỉ thể hiện trong hình |

Đây là phản hồi kiểm thử thủ công của người dùng, chưa phải kết quả đo lại trong lần cập nhật tài liệu này. Chưa thể quy tất cả lỗi cho model embedding: lỗi có thể nằm ở OCR, chia đoạn, xử lý tiếng Việt, xếp hạng hoặc chọn câu trả lời.

## 4. Các ý tưởng cải thiện cần giữ lại

### 4.1. Nhận diện câu hỏi tiếng Việt

- Xử lý dấu câu, khoảng trắng, từ lặp và một số lỗi gõ nhẹ; giữ nguyên câu người dùng để đối chiếu.
- Bảo toàn khác biệt có ý nghĩa giữa “lá” và “là”; không dùng bước bỏ dấu rồi loại từ dừng theo cách làm mất khái niệm “nút lá”.
- Nhận diện cụm chủ thể như “nút lá”, “nút gốc”, “cây nhị phân”, “cây tìm kiếm nhị phân”; không coi các cụm có chung từ là cùng một khái niệm.
- Phân biệt nhu cầu định nghĩa, quy tắc, liệt kê, kết quả duyệt cây hoặc giải thích. Khi câu hỏi mơ hồ, đề nghị người dùng chọn ý định thay vì âm thầm sửa nghĩa.

### 4.2. Bảo toàn ngữ cảnh và chọn đáp án đầy đủ

- Ghép lại dòng bị ngắt do trích xuất PDF; giữ tiêu đề với phần định nghĩa, danh sách hoặc kết luận liên quan và vẫn truy nguyên được nguồn.
- Không trả riêng tiêu đề hoặc câu kết thúc bằng “như sau:” nếu thiếu phần giải thích ngay sau đó.
- Xếp hạng theo cả mức liên quan, đúng chủ thể và mức đầy đủ của câu trả lời; giữ điều kiện, phủ định và giới hạn phạm vi.
- Phân biệt “có đáp án” với “có đoạn liên quan”. Không tăng độ tự tin chỉ vì vector gần nhau.
- Với kết quả chỉ nằm trong hình, ghi rõ giới hạn nhận diện; không suy ra thứ tự Preorder khi chưa đọc được cấu trúc cây.

### 4.3. Gợi ý câu hỏi có căn cứ

Đề xuất tạo trước các cặp **câu hỏi gợi ý → câu trả lời đầy đủ → dẫn nguồn** từ định nghĩa, quy tắc và danh sách khi lập chỉ mục. Đây là đề xuất, chưa yêu cầu thêm bảng/cột hoặc chốt nơi lưu. Cần ưu tiên tái sử dụng cấu trúc và API hiện có sau khi khảo sát.

Ví dụ, khi người dùng gõ “cây là gì”, hệ thống có thể gợi ý “Theo tài liệu, cây được định nghĩa đệ quy như thế nào?” và cho xem câu trả lời có nguồn khi chọn. Không dùng riêng câu dẫn “Ta có thể định nghĩa cây dưới dạng đệ quy như sau:” làm một đáp án hoàn chỉnh. Chỉ hiển thị gợi ý khi đã tìm được phần định nghĩa đầy đủ trong chính tài liệu.

Để hạn chế tải, ưu tiên lọc trên một tập gợi ý nhỏ đã tải về cho tài liệu. Nếu cần tìm phía server, dùng debounce khoảng 300–400 ms, trả 3–5 gợi ý, hủy hoặc bỏ qua phản hồi cũ. Không gọi embedding/LLM theo từng phím gõ. Truy vấn ngữ nghĩa đầy đủ chạy khi gửi câu hỏi. Các thông số trên là đề xuất cần đo kiểm.

Gợi ý và cache đáp án phải gắn với tài liệu/phiên bản chỉ mục, bị vô hiệu khi nội dung đổi, đồng thời kiểm tra quyền hiện tại khi đọc. Cache vector truy vấn cần phân biệt model/cấu hình và không chuẩn hóa đến mức làm mất nghĩa tiếng Việt.

## 5. Hỏi đáp nâng cao và lựa chọn model

Tầng nâng cao dự kiến truy xuất ngữ cảnh từ các tài liệu người dùng được phép đọc rồi cung cấp cho LLM để giải thích hoặc tổng hợp, kèm nguồn. “Nhiều nguồn” trước hết là nhiều tài liệu được cấp quyền; chưa đồng nghĩa tự động tìm Internet.

Không mặc định gọi LLM khi tầng cơ bản trả thiếu căn cứ. Trước hết cần phân biệt nội dung chưa xử lý, câu hỏi chưa rõ, tài liệu thiếu đáp án và nhu cầu suy luận thực sự. Giai đoạn đầu có thể để người dùng chủ động chọn hỏi đáp nâng cao; cơ chế chuyển tầng tự động cần được duyệt và đánh giá riêng.

| Phương án cần đánh giá | Các yếu tố quyết định |
|---|---|
| LLM cục bộ | Chất lượng tiếng Việt, RAM/VRAM, tốc độ, số phiên đồng thời, chi phí phần cứng và vận hành |
| LLM qua dịch vụ đám mây | Chất lượng tiếng Việt, giá token, quota, độ trễ, dữ liệu gửi đi và khả năng giới hạn ngân sách |
| Embedding hiện có hoặc thay thế | Khả năng tìm đúng đoạn tiếng Việt, độ trễ, giá lập chỉ mục/truy vấn và chi phí tạo lại vector |

Việc chọn embedding độc lập với việc chọn LLM. Cần sửa và đo chất lượng luồng trích xuất trước khi kết luận phải đổi model. Chưa chọn provider, model, mức ngân sách hoặc cam kết phương án nào rẻ nhất khi chưa có khối lượng sử dụng thực tế.

## 6. Thứ tự triển khai đề xuất và cách đánh giá

1. Lưu bộ câu hỏi người dùng đã thử và đối chiếu OCR/Markdown/chunk với tài liệu gốc; xác định đáp án đúng và ca thiếu căn cứ.
2. Sửa xử lý tiếng Việt, ranh giới đoạn/câu và lựa chọn đáp án đầy đủ; đo lại trước khi thay embedding.
3. So sánh truy xuất từ khóa, vector và kết hợp trên cùng bộ câu hỏi. Chỉ thử model thay thế khi kết quả cho thấy bước tìm đoạn là điểm yếu.
4. Thêm gợi ý câu hỏi có nguồn và đo tốc độ, số truy vấn, số lần gọi provider.
5. Đánh giá nhu cầu hỏi đáp nâng cao và thực nghiệm LLM cục bộ/đám mây trước khi quyết định triển khai.

Bộ thử cần có câu tự nhiên ngắn, có dấu/không dấu, lỗi gõ, phủ định, khái niệm gần nhau và câu không có đáp án. Tách tập hiệu chỉnh khỏi tập đánh giá cuối. Đo riêng tìm đúng đoạn, trả đúng và đủ đáp án, trả sai, từ chối đúng, độ trễ p50/p95 và chi phí. Các ca “nút lá/nút gốc” và “cây nhị phân/cây tìm kiếm nhị phân” phải có kiểm tra hồi quy riêng.

Thử tải gợi ý ở 1, 5 và 10 người dùng đồng thời; p95 dưới 300 ms cho tra cứu gợi ý đã tạo trước là **mục tiêu đề xuất**, chưa phải số đo hoặc cam kết. Không dùng kết quả tìm đúng tài liệu để chứng minh hỏi đáp đã đúng.

## 7. Quan hệ với tài liệu chính thức

- [Bối cảnh và mục tiêu](../../../01-tong-quan/boi-canh-va-muc-tieu.md): lý do hình thành chức năng.
- [Phạm vi sản phẩm](../../../01-tong-quan/pham-vi-san-pham.md): ranh giới hiện tại và tương lai.
- [Kiến trúc AI/vector](../../../03-kien-truc/ai-vector-va-rag-co-ban.md): luồng từ câu hỏi đến câu trả lời.
- [Đặc tả chức năng](../../../05-tinh-nang/10-tra-cuu-ho-tro-AI-va-goi-y-noi-dung.md): hành vi và cách tiếp cận hai tầng.

Bản ghi định hướng này không mô tả việc triển khai LLM và không thay đổi các số liệu nghiệm thu lịch sử. Phần code RAG cơ bản đã triển khai được tách thành báo cáo thực hiện bên dưới.

Phần triển khai RAG cơ bản và gợi ý câu hỏi được ghi tại [báo cáo thực hiện](../../bao-cao/report-codex/bao-cao-cai-thien-rag-va-goi-y-cau-hoi.md). Tài liệu này vẫn giữ vai trò hồ sơ định hướng; các giới hạn và số liệu kiểm thử chính thức nằm trong báo cáo đó.
