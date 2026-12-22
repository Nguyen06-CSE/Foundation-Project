
# Kế hoạch triển khai theo Phase và phân công cho OpenCode

**Bản nghiệm thu gồm sáu chức năng** cho kho cá nhân và kho nhóm: tìm kiếm kết hợp, hỏi đáp trích dẫn, tóm tắt theo mục, gợi ý tag, tài liệu liên quan và thống kê chủ đề quan tâm. Backend dùng API embedding tương thích OpenAI. Hỏi đáp và tóm tắt cơ bản dùng câu gốc trong tài liệu.

**Codex phụ trách** thiết kế dữ liệu, migration, phân quyền, thuật toán, xử lý đồng thời và nghiệm thu tích hợp. **OpenCode phụ trách** các task có đầu vào và đầu ra rõ ràng như lần theo luồng code bằng Graphify, dựng fixture, viết test từ đáp án đã duyệt, khai báo type, sửa UI theo hợp đồng API, chạy kiểm thử và cập nhật tài liệu bằng Ponytail.

CLI `opencode` có trên máy tại `/opt/homebrew/bin/opencode`. Model ưu tiên cho các task đơn giản là `5.6 luna ligh` theo yêu cầu của bạn. Alias này chưa được xác minh trong cấu hình provider của OpenCode. Phase 0 kiểm tra model khả dụng trước khi giao task đầu tiên. Kế hoạch dưới đây là phân công cho giai đoạn thực hiện.

## Phase 0 — Chốt bộ dữ liệu mẫu và đường cơ sở

**Mục tiêu:** trước khi thêm AI, biết ứng dụng hiện tìm đúng những gì và có dữ liệu để chứng minh phần cải thiện.

- **OpenCode `0A` — Lập bản đồ tích hợp.** Dùng Graphify tìm các luồng upload cá nhân, nhóm, upload nhiều file, tái sử dụng file trùng, đọc Markdown từ local (hoặc kho backup minh hoạ R2 khi triển khai thực tế sau này), tìm kiếm toàn văn, gắn tag và ghi lượt xem. Đối chiếu từng luồng với mã nguồn. Bàn giao bảng gồm điểm vào, hàm xử lý, dữ liệu được ghi và test hiện có.
- **OpenCode `0B` — Chuẩn bị bộ mẫu.** Lập danh mục mặc định 30 tài liệu và 60 câu hỏi tiếng Việt. Có PDF chữ, PDF scan, PDF hỗn hợp, DOCX, PPTX, file trùng và tài liệu cùng chủ đề nhưng khác quyền. Với mỗi câu, ghi tài liệu đúng, câu nguồn, vị trí và trường hợp thiếu đáp án. Chia bộ hiệu chỉnh và bộ đánh giá cuối.
- **Codex — Duyệt đáp án và đo mốc ban đầu.** Kiểm tra thủ công các ca dễ nhầm, đặc biệt *cây nhị phân* và *cây tìm kiếm nhị phân*. Chốt phép đo, sau đó giao OpenCode chạy `/search/full` hiện tại và ghi kết quả.

**Qua Phase khi** có bộ câu hỏi đã duyệt, kết quả tìm kiếm toàn văn ban đầu và danh sách đầy đủ các đường upload phải được tích hợp.

## Phase 1 — Hợp nhất Markdown và `document.content` thành các đoạn có nguồn

**Mục tiêu:** chọn bất kỳ đoạn đã xử lý nào và mở lại đúng nội dung gốc. Đây là nền móng chung cho năm Phase tiếp theo.

- **Codex — Thiết kế dữ liệu.** Tạo migration cho `document_index_runs` và `document_chunks`. Mỗi lần xử lý gắn với tài liệu, checksum và phiên bản bộ nhận diện. Mỗi đoạn lưu văn bản gốc, thứ tự, tên mục, nguồn, vị trí và mức bao phủ. Một tài liệu chỉ có một bộ đoạn đang được phục vụ.
- **Codex — Xử lý nội dung và vòng đời.** Dùng cấu trúc mục của Markdown làm khung, bổ sung phần chữ từ `document.content`, loại nội dung bị lặp giữa hai nguồn. Giữ nguyên dấu, ký hiệu và câu gốc. Với PDF, thu nhận vị trí theo trang khi trích xuất; với DOCX dẫn theo mục; với PPTX dẫn theo slide khi xác định được. Tài liệu cũ chỉ có text vẫn tra được theo đoạn.
- **Codex — Worker và upload.** Ghi tác vụ bền vững trong PostgreSQL, nhận việc bằng `FOR UPDATE SKIP LOCKED`, xử lý retry và thu hồi việc bị gián đoạn. Bao phủ cả nhánh upload tái sử dụng file. Khi thay tệp, ngừng phục vụ dẫn nguồn cũ; chỉ công bố bộ đoạn mới sau khi ghi đủ. Backfill tài liệu cũ phải tiếp tục được sau khi dừng.
- **OpenCode `1A` — Fixture và test.** Chuẩn bị các cặp Markdown/text bị trùng, chỉ có một nguồn, thiếu trang, có bảng và có dấu tiếng Việt. Viết test đối chiếu văn bản, thứ tự và vị trí theo đầu ra Codex đã duyệt.
- **OpenCode `1B` — Trạng thái giao diện.** Sau khi chốt API `GET /documents/{id}/index-status`, thêm type và hiển thị *Đang xử lý*, *Sẵn sàng*, *Đã đọc một phần*, *Chưa có nội dung* và *Có thể thử lại* trong màn hình chi tiết.

**Qua Phase khi** mở lại đúng nguồn trên bộ mẫu, thấy rõ giới hạn như *“Đã đọc 5/40 trang”*, và việc khởi động lại worker hoặc xử lý file trùng không tạo thêm bộ đoạn đang hoạt động.

## Phase 2 — Embedding qua API và tìm kiếm kết hợp trong PostgreSQL

**Mục tiêu:** từ trang kết quả, người dùng tìm được cả thuật ngữ chính xác lẫn câu diễn đạt khác và mở thẳng đoạn liên quan.

- **Codex — Tích hợp pgvector và provider.** Kiểm tra extension trên máy PostgreSQL, thêm migration và cấu hình backend cho URL, API key, model, số chiều. Kiểm tra bằng một yêu cầu tiếng Việt. Gửi embedding theo lô, lưu tiến độ, xử lý timeout và `429`. Khi đổi model, chỉ chuyển truy vấn sang bộ vector mới sau khi lập chỉ mục xong.
- **Codex — Truy vấn và phân quyền.** Mở rộng `GET /search/full` với `mode=keyword|hybrid`, giữ mặc định hiện tại cho client cũ. Kết hợp thứ hạng từ khóa và cosine bằng Reciprocal Rank Fusion. Lọc tài liệu đã xóa và quyền cá nhân/nhóm ở cả hai nhánh, gom đoạn theo tài liệu trước khi phân trang. Khi API gián đoạn, trả kết quả từ khóa cùng trạng thái dự phòng.
- **OpenCode `2A` — Client và màn hình tìm kiếm.** Theo schema đã chốt, cập nhật `searchService`, kiểu kết quả, lựa chọn *Từ khóa / Kết hợp*, đoạn trích và nút *Mở đoạn*. Tích hợp trên màn hình kết quả đầy đủ; giữ trải nghiệm tìm nhanh hiện tại.
- **OpenCode `2B` — Chạy benchmark.** Chạy cùng bộ câu hỏi ở ba chế độ toàn văn, vector và kết hợp. Thu tỷ lệ đúng trong top 5, p50/p95 và `EXPLAIN (ANALYZE, BUFFERS)`. Codex dùng kết quả để quyết định có cần HNSW ở quy mô demo hay không.

**Qua Phase khi** tìm được tài liệu bằng thuật ngữ, câu không dấu và câu diễn đạt lại; API lỗi vẫn tìm được bằng từ khóa; người vừa rời nhóm không còn nhận được đoạn trích hoặc mở dẫn nguồn của nhóm.

## Phase 3 — Hỏi đáp cơ bản và tóm tắt trích dẫn

**Mục tiêu:** đọc câu trả lời hoặc một ý trong tóm tắt và kiểm tra ngay được căn cứ trong tài liệu đang mở.

| Hạng mục | Codex | OpenCode |
|---|---|---|
| **Hỏi đáp** | Triển khai `POST /documents/{id}/questions`. Truy xuất trong một tài liệu, xếp hạng câu hoặc cụm câu, giữ điều kiện và phủ định. Hiệu chỉnh ngưỡng để phân biệt *có đáp án* với *chỉ có đoạn liên quan*. | **`3A`** — Dựng ô hỏi mặc định, kết quả trích nguyên văn, nút mở nguồn và trạng thái thiếu căn cứ theo mẫu API. |
| **Tóm tắt** | Triển khai `GET /documents/{id}/summary`. Chọn câu đại diện từng mục, loại ý trùng, giữ thứ tự và lưu theo lần xử lý. Mỗi ý mang định danh đoạn nguồn. | **`3B`** — Hiển thị tóm tắt theo mục, phạm vi đã đọc và liên kết nguồn. Viết test hiển thị với tài liệu chỉ nhận diện được một phần. |
| **Mở dẫn nguồn** | Triển khai `GET /documents/{id}/chunks/{chunk_id}`. Kiểm tra quyền hiện tại, đoạn thuộc đúng tài liệu và đúng lần xử lý. | **`3C`** — Dùng chung thao tác mở nguồn giữa tìm kiếm, hỏi đáp và tóm tắt. Hiển thị thông báo khi người dùng đang mở liên kết của phiên bản cũ. |

**Qua Phase khi** câu trả lời về phần tử lớn nhất giữ đủ điều kiện *“trong cây tìm kiếm nhị phân”*; tài liệu chỉ nói về cây nhị phân thông thường trả trạng thái thiếu căn cứ; mọi ý tóm tắt đều mở được câu nguồn. Cả hai chức năng chạy được chỉ với API embedding.

## Phase 4 — Gợi ý tag và tài liệu liên quan

**Mục tiêu:** tận dụng bộ đoạn đã có để người dùng phân loại nhanh tài liệu và tìm được tài liệu đáng đọc tiếp.

- **Codex — Thuật toán gợi ý tag.** Qua `GET /documents/{id}/tag-suggestions`, trả hai nhóm *tag có sẵn* và *tag mới*. Xếp hạng theo tên mục, cụm từ tiêu biểu và mức gần nghĩa. Chỉ xét tag được phép dùng trong kho hiện tại, loại tag đã gắn và các biến thể trùng. Mỗi gợi ý kèm đoạn làm căn cứ. Khi người dùng xác nhận, dùng luồng tạo/gắn tag hiện hữu và kiểm tra lại quyền sửa.
- **Codex — Tài liệu liên quan.** Qua `GET /documents/{id}/related`, dùng các đoạn đại diện để tìm trong phạm vi đọc được. Loại tài liệu hiện tại, bản trùng checksum và tài liệu trong thùng rác. Mỗi kết quả trả một cặp đoạn cho thấy mối liên hệ.
- **OpenCode `4A` — UI tag.** Bổ sung gợi ý vào khu vực tag hiện tại. Người dùng có thể chọn tag sẵn có, sửa tên tag đề xuất hoặc bỏ qua. Chỉ gửi lệnh ghi sau khi xác nhận.
- **OpenCode `4B` — UI tài liệu liên quan.** Dựng danh sách tài liệu, mục liên quan và thao tác mở đoạn. Chuẩn bị ca kiểm thử theo ma trận quyền Codex cung cấp.

**Qua Phase khi** người dùng gắn được cả hai loại tag; bỏ qua gợi ý không ghi dữ liệu; người chỉ có quyền đọc không thể gắn tag; kết quả liên quan không tiết lộ tag riêng hoặc nội dung nhóm khác.

## Phase 5 — Thống kê chủ đề quan tâm

**Mục tiêu:** dashboard giải thích được người dùng thường đọc hoặc mở từ tìm kiếm những chủ đề nào, kèm số liệu và thời gian cụ thể.

- **Codex — Chốt cách đếm và API.** Dùng quan hệ `Document → Subject → Faculty` cho môn/khoa và tag đã xác nhận cho chủ đề. Tính riêng số tài liệu trong kho cá nhân, số lượt mở đọc và số tài liệu khác nhau được đọc. Bổ sung sự kiện khi người dùng mở một kết quả tìm kiếm. Mỗi lượt mở từ tìm kiếm đóng góp một lần vào tổng lượt đọc và một lần vào tập con *mở từ tìm kiếm*. Hỗ trợ 7 và 30 ngày, có nhóm *Chưa phân loại*.
- **OpenCode `5A` — Dashboard.** Thêm bộ chọn thời gian, số liệu, biểu đồ dùng thư viện hiện có và trạng thái chưa có hoạt động. Dùng nhãn *“Tài liệu đã mở từ tìm kiếm”* để mô tả đúng chỉ số.
- **OpenCode `5B` — Test dữ liệu cố định.** Chuẩn bị hai người dùng, tài liệu nhiều tag, lượt đọc lặp, lượt mở từ tìm kiếm và tài liệu chưa có môn. Đối chiếu từng con số với bảng kỳ vọng đã duyệt.

**Qua Phase khi** thống kê khớp dữ liệu mẫu, tách đúng lượt đọc và số tài liệu, mỗi người chỉ thấy hoạt động của mình và người dùng hiểu được căn cứ của từng nhận xét.

## Phase 6 — Nghiệm thu trên hệ thống thật và bàn giao đồ án

- **OpenCode `6A` — Kiểm tra hồi quy.** Chạy test backend, build frontend, bộ câu hỏi đánh giá cuối và kịch bản thao tác trình duyệt. Ghi lỗi kèm dữ liệu tái hiện. Các lỗi về quyền, sai nguồn, dữ liệu trùng và sai thống kê chuyển cho Codex xử lý.
- **Codex — Nghiệm thu tích hợp.** Kiểm tra API ngắt giữa lô, worker chết, thay phiên bản, xóa/khôi phục tài liệu, thu hồi quyền nhóm và backfill bị gián đoạn. Đo thời gian upload đến lúc tìm được, độ trễ truy vấn, số lần gọi API, dung lượng PostgreSQL và chi phí theo lượng dùng thực tế.
- **OpenCode `6B` — Tài liệu hóa kết quả đã xác minh.** Cập nhật ERD, từ điển dữ liệu, cấu hình provider, hướng dẫn chạy worker, cách bật/tắt tìm kiếm kết hợp và bảng benchmark. Phân biệt rõ số đo thật với mục tiêu đề xuất.
- **Codex — Chốt báo cáo.** Đối chiếu sáu chức năng với tiêu chí nghiệm thu. Chọn các truy vấn SQL và kế hoạch thực thi minh họa cho vai trò của PostgreSQL. Kết luận trường hợp nào tìm toàn văn tốt hơn, trường hợp nào embedding giúp tìm được tài liệu và chi phí đi kèm.

**Kịch bản bàn giao:** upload giáo trình → theo dõi nhận diện → tìm bằng câu diễn đạt lại → hỏi và mở câu gốc → xem tóm tắt → nhận tag → mở tài liệu liên quan → xem thay đổi trên dashboard cá nhân.

## Trình tự giao việc

1. **Giao OpenCode `0A` và `0B` đầu tiên.** Hai task độc lập và giúp Codex thiết kế dựa trên luồng thật của ứng dụng.
2. **Với mỗi Phase, Codex chốt đầu vào/đầu ra trước khi giao phần UI hoặc test.** Mỗi task OpenCode nhận phạm vi file, mẫu dữ liệu, kết quả mong đợi và lệnh kiểm tra. Các task sửa cùng component được chạy tuần tự.
3. **Phase 1 và 2 là đường phụ thuộc chính.** Sau khi tìm kiếm và mở dẫn nguồn ổn định, Phase 3 và 4 có thể phát triển song song. Phase 5 dùng sự kiện từ màn hình tìm kiếm của Phase 2. Phase 6 bắt đầu khi cả sáu chức năng đã tích hợp.
4. **Sau bản nghiệm thu**, triển khai hai Phase mở rộng độc lập: **Phase 7 — OCR chuyên biệt**, cho chọn bộ nhận diện Việt/Anh và xem thử trước khi lập chỉ mục lại; **Phase 8 — Hỏi đáp nâng cao**, chỉ gọi model local hoặc API sinh văn bản khi người dùng chủ động chọn chế độ này.

