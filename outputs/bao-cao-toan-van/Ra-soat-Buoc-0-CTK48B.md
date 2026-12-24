# Rà soát trước khi chỉnh sửa báo cáo DACS · CTK48B

**Bước 0 · Chờ duyệt**  
Bản đối chiếu là `Downloads/Bao-cao-DACS-CTK48B-Rut-gon.docx` lưu lúc 10:22. Số trang dưới đây theo bản kết xuất trực tiếp từ Word bằng LibreOffice, gồm 60 trang A4. Bản PDF cùng tên lưu lúc 09:53 có nội dung cũ hơn. Khi mở bằng Word, một số trang có thể dịch chuyển nên bảng ghi cả tên mục, hình hoặc bảng.

**Phạm vi kiểm tra.** Đã rà toàn văn, gồm bảng và danh mục, so sánh với `DoAn_HDNK.docx` và `mẫu/BaoCaoDoAn.pdf`. Đã kiểm kê 1.037 tệp Git tại `2ef9cd57`, tìm kiếm trên 800 tệp văn bản theo các định dạng mã, dữ liệu và tài liệu, đọc sâu các đoạn liên quan cùng một số tệp cục bộ. Đây là đối chiếu theo từng nhận định trong báo cáo. Chưa chạy lại bộ kiểm thử, chưa đo GIN mới và chưa chỉnh sửa Word. Tên hàm kiểm thử cho biết điều kiện được kiểm tra. Kết quả thực thi chỉ được ghi nhận khi có biên bản hoặc dữ liệu đo tương ứng.

**Kết luận phản biện.** Có thể giữ bố cục năm chương và ba nhóm chức năng. Ưu tiên sửa sai lệch giữa SQL minh họa và lược đồ, giới hạn đúng phạm vi của phép đo, bổ sung bằng chứng cho kho học liệu. Phần truy xuất cần tách rõ việc tìm đúng tài liệu, tìm được đoạn có căn cứ và trả lời đủ ý.

## 1. Bảng đối chiếu 19 yêu cầu

### 1.1. Trích dẫn, số liệu và phạm vi kết luận

| Mục | Vị trí | Lỗi hoặc điểm cần kiểm tra | Bằng chứng | Cách sửa đề nghị |
|---|---|---|---|---|
| 01 | Tr. 28, 35–40, 42–43, 45–46, 51–53, 55–58 | Câu chỉ dẫn biên tập xen vào phần mô tả hệ thống. Nhiều đoạn lặp giới hạn kết luận. | Tr. 35 dùng tên nội bộ “PA3”, tr. 36 “không nên vẽ”, tr. 37 “bản rút gọn”, tr. 38–40 “cần ghi rõ”, “Báo cáo nên”, tr. 45 “Quy ước này”, tr. 51–52 “báo cáo gốc”, “kịch bản gốc”, tr. 55 “Diễn giải an toàn”, tr. 57 “Tổng hợp an toàn”, tr. 58 “Khi chuyển kết quả sang báo cáo”. | Thay lời dặn bằng phát hiện cụ thể và điều kiện thử. Chuyển tên nội bộ thành mô tả phép thử. Chỉ giữ tên kỹ thuật nguyên dạng trong đường dẫn chứng cứ. Giữ giới hạn có căn cứ tại đúng kết quả. |
| 02 | Tr. 8, 12, 15–16, 22–28, 38–39, 46–47, 48–59 | Bảng 11 định nghĩa lại số nguồn. Một số trích dẫn đúng chủ đề nhưng không chứng minh được hành vi của ứng dụng. | [2] ở tr. 8 là Google Drive, ở Bảng 11 lại là PostgreSQL. [3] là bài về hạ tầng OpenAI, không chứng minh mô hình tạo vector. [4] bị đổi từ dự án sang pgvector. | Bỏ Bảng 11 sau khi chuyển thông tin hữu ích sang Bảng 6, 9, 10. Dùng một danh mục và kiểm tra từng câu theo mục 3 dưới đây. |
| 03 | Tr. 8 và sau tr. 60 | Mục 7 thuộc đề cương đang kiêm danh mục của cả báo cáo. Cuối báo cáo chưa có danh mục riêng. | Mẫu Word giữ mục 7 trong đề cương. Mẫu PDF có quy cách tài liệu tham khảo. | Giữ nguyên phần đề cương đã duyệt. Thêm danh mục cuối bài, sắp theo tác giả hoặc tổ chức và chỉ giữ nguồn thực sự dùng. Nếu mục 7 được phép rút gọn, dùng dẫn chiếu đến danh mục cuối. Không tự thay nội dung đã ký. |
| 04 | Tr. 12, 39–40, 46, 55–56, 58–59 | Mục 3.4.7 gọi kết quả là các lượt riêng lẻ, trái với Bảng 14 và kết luận. Có chỗ dùng dấu chấm thập phân. | Hai CSV tại `docs/04-co-so-du-lieu/`. Tính lại cho lô 100 tài liệu, mỗi nhóm có chín giá trị. Xem mục 2.1. | Gọi đúng là trung vị. Nêu 601 → 1 câu SQL, A/C ≈ 26,4 lần. Giữ B làm đối chứng. Tách lần đo tích hợp 9,966 ms và phép làm mới khung nhìn vật hóa. Dùng dấu phẩy thập phân trong văn bản. |
| 05a | Tr. 12, 50–51, 59 | Dễ hiểu phép hoàn tác là kiểm thử giao diện hoặc đại diện cho mọi luồng xóa. | `backend/tests/test_postgresql_pa3.py:206`, `docs/04-co-so-du-lieu/kiem-thu-pa3-xoa-tai-lieu.md:31`. Hàm trong lược đồ thử gặp lỗi khóa ngoại 23503. Lịch sử V2–V6 có số dòng 5 → 0 → 5 sau hoàn tác. | Đặt diễn biến và kết quả tại 4.1. Ghi rõ tình huống được tạo để thử giao dịch. Không giới thiệu dữ liệu tham chiếu của phép thử thành chức năng yêu thích trên giao diện. |
| 05b | Tr. 59, thiếu đối chiếu ở 4.1 | “Chín trường hợp” dễ bị đọc thành chín lần giải tán nhóm độc lập. | `backend/tests/test_document_lifecycle_pg.py:48–80`, `test_dissolution_matrix` và `docs/04-co-so-du-lieu/xoa-va-giai-tan.md:403–427`. Một nhóm có chín tài liệu. Bốn bản chuyển vào thùng rác cá nhân, năm bản nhóm bị xóa. Có đối chiếu bản công khai và bản lưu độc lập. | Thêm bảng ngắn ở 4.1 về cách xử lý và trạng thái sau giao dịch. Ghi “một phép thử gồm chín tài liệu”. Phân biệt còn bản ghi với đã kiểm tra mở được tệp qua giao diện. |
| 05c | Tr. 12, 53–54, 59 | Thiếu dẫn chứng cho lỗi trích thiếu ba bước và nhận định về số người thử. | Biên bản ngày 03/12, tài liệu 1260, lần lập chỉ mục 1337 ghi nhận câu hỏi Preorder chỉ trả câu dẫn. `test_document_insights.py:101` có ca hồi quy ba bước với dữ liệu khác. Chưa tìm thấy biên bản người tham gia. | Đưa lỗi lịch sử và ca hồi quy vào 4.2. Không kết luận đã sửa dứt điểm trên chính tài liệu 1260. [CẦN BỔ SUNG: số người, thời điểm, nhiệm vụ và ghi nhận dùng thử] hoặc bỏ nhận định về số người. |
| 06a | Tr. 12, 28–34, 48–51, 59 | Kho học liệu có kiểm duyệt xuất hiện trong phạm vi nhưng chưa được mô tả và kiểm chứng tương xứng. | UC02 và `backend/app/routers/library.py:764–820,1170–1259,1314–1343`. Có logic nộp, kiểm tra quyền, kiểm tra hồ sơ đang chờ, khóa dòng khi duyệt, tạo bản công khai gắn môn, ghi kết quả hoặc từ chối. | Thêm vào nhóm quản lý tài liệu. Nêu chủ sở hữu, người duyệt, phạm vi khoa, liên kết bản nguồn và bản công khai. Bổ sung nhánh bị từ chối, nộp trùng và duyệt lại. |
| 06b | Kịch bản TC-LIB-01/02 và mục 3.6, 4.1 | **Tài liệu kiểm thử và mã khác nhau.** Chưa đủ bằng chứng công bố đã đạt trọn luồng. | `docs/06-kiem-thu-va-han-che/kich-ban-kiem-thu.md:60–72` ghi `/library/submit`, HTTP 201, `is_community_shared`. Router khai báo `/library/submissions/`, không chỉ định 201, tạo `documents.is_public=True` và lưu `published_document_id`. | [CẦN BỔ SUNG: phiên bản API dùng để bảo vệ và biên bản thực thi nếu có]. Tách kết quả kiểm tra lược đồ, quyền xem, vòng đời khỏi kế hoạch kiểm thử nộp → duyệt → công khai. Không tự chọn giữa hai mô tả. |

### 1.2. Kiến thức PostgreSQL và thiết kế

| Mục | Vị trí | Lỗi hoặc điểm cần kiểm tra | Bằng chứng | Cách sửa đề nghị |
|---|---|---|---|---|
| 07 | Tr. 17, 23, 37–38, 51–52 | Chưa có cặp kế hoạch cùng dữ liệu cho kết luận về GIN. | `phase-06A-artifacts/hybrid_benchmark.md:43,70` có kế hoạch quét tuần tự trên bộ nhỏ 30 tài liệu. Không có đối chứng tháo/tạo GIN cùng điều kiện. | [CẦN BỔ SUNG: phép đo GIN có đối chứng]. Sau duyệt mới đo theo mục 4. Không dùng số trên slide cũ thay cho nhật ký mới. |
| 08 | Tr. 12, 17–18, 53–54, 59 | 45/48 gồm cả dữ liệu hiệu chỉnh. Việc nêu số lượng câu thiếu căn cứ và câu kiểm tra quyền chưa cho biết kết quả. | Dữ liệu ngày 28/11 tách được từng câu theo tập và phương pháp. Hai tệp cùng tên có kết quả khác nhau, xem mục 2.2. | Lấy 24 câu đánh giá làm chính. Giữ 45/48 ở chú thích để giải thích mẫu. Tách lỗi truy xuất khi thiếu căn cứ, rò rỉ quyền và độ đầy đủ của đoạn trả lời. |
| 09a | Tr. 25–26, 36–38, 41–42, 52–55 | Chưa phân biệt cấu hình phép đo với giới hạn thiết kế của cột vector. | Nhật ký 28/11 ghi `gemini-embedding-001`, 3.072 chiều, PostgreSQL 16.16. Migration `f2c3d4e5a6b7` khai báo kiểu `vector` không cố định số chiều. | Ghi mô hình và số chiều theo đợt đo, kèm điều kiện lọc mô hình tương ứng. Không gán 3.072 chiều cho mọi lần chạy hoặc mọi bản ghi. [CẦN BỔ SUNG: cấu hình máy theo từng đợt]. |
| 09b | Tr. 36, 41, 49, 53 | Thiếu điều kiện OCR và cách chia đoạn. | `backend/app/services/chunking.py:23–107`, `file_processor.py:248`. Nhánh đọc trang PDF dùng pdfplumber. Trang không có chữ trong năm trang đầu mới được thử OCR bằng pytesseract, vie+eng, 200 dpi. | Nêu đúng phạm vi nhánh này. Tách đoạn theo dòng trống, đoạn dài hơn 1.600 ký tự ưu tiên ngắt tại khoảng trắng hoặc xuống dòng trong khoảng 800–1.600, nếu cần cắt ở 1.600. Loại nội dung lặp, giữ vị trí nguồn khi xác định được. |
| 10 | Tr. 23–24, 31, 37–38, 51–52 | Lẫn biểu diễn văn bản đã lưu với vector của câu truy vấn. Tên chỉ mục minh họa chưa khớp. | Migration `b7c8d9e0f1a2` dùng `to_tsvector('simple', unaccent(...))` với tiêu đề A, mô tả B, nội dung C. `search_service.py:249` xử lý truy vấn bằng `websearch_to_tsquery('simple', unaccent(...))`. Chỉ mục `ix_documents_search_vector` trong `dae4972dff87`. | Giải thích tách từ, bỏ dấu, đối sánh và vai trò GIN. Phân biệt `tsvector` với vector ngữ nghĩa. Không mô tả cấu hình hiện tại như bộ rút gọn từ tiếng Anh. Tách chỉ mục tài liệu khỏi chỉ mục đoạn. |
| 11 | Tr. 17, Bảng 2, mục 4.3 | Có dùng EXCLUDE nhưng đang đặt cạnh hai người sửa cùng phiên bản nên dễ hiểu sai. | `alembic/versions/d4e5f6a7b8c9_document_activity.py:41–45` có `excl_activity_window` dùng GiST. `test_postgresql_activity.py:72,89` kiểm tra cửa sổ thời gian. | Giữ EXCLUDE ở nghiệp vụ nhật ký. Chặn các khoảng thời gian chồng lấn khi tài liệu, người dùng và hành động trùng nhau, áp dụng khi `dedup_window` khác NULL. Phiên bản dùng khóa dòng, kiểm tra phiên bản dự kiến và UNIQUE. |
| 12 | Tr. 28–30, Bảng 5–6 | Viện dẫn UC01, UC07 và ADR-003/006 nhưng thiếu sơ đồ, đặc tả và giải nghĩa. | `docs/requirements/use-cases/` có UC01–UC07. `docs/03-kien-truc/quyet-dinh-kien-truc/` có hai quyết định về FTS và truy xuất kết hợp. Mẫu HDNK có sơ đồ use case trong Chương 3. | Thêm sơ đồ tác nhân theo quyền. Thêm đặc tả gọn cho UC01, UC02, UC04, UC07 gồm tiền điều kiện, luồng chính, ngoại lệ và hậu điều kiện. Các thao tác thống kê gắn với quyền xem và tác vụ nền, không tự tạo mã UC trong nguồn. Giải thích ADR là bản ghi quyết định kiến trúc hoặc bỏ ký hiệu. |
| 13 | Tr. 33–36, Hình 2 | Thiếu nhật ký, hồ sơ đóng góp và môn học. Một số đầu nối chưa cho thấy vai trò của từng khóa ngoại. | Các migration `c9d0e1f2a3b4`, `e0f1a2b3c4d5`, `e5f6a7b8c9d0` và `test_batch2_integrity_constraints.py:75–81`. | Vẽ hai cụm dễ đọc. Ghi riêng hai liên kết từ `community_submissions` đến `documents` qua bản nguồn và bản công khai, người nộp và người duyệt đến `users`, `subjects` đến `faculties`. Bổ sung `download_logs` và quan hệ với tài liệu, người dùng, không gian. Phân biệt FK với đường tổng hợp sang `document_stats`. Kiểm tra SET NULL, CASCADE và số lượng ở từng đầu sau migration cuối. |

### 1.3. Cấu trúc, hình ảnh và diễn đạt

| Mục | Vị trí | Lỗi hoặc điểm cần kiểm tra | Bằng chứng | Cách sửa đề nghị |
|---|---|---|---|---|
| 14 | Tr. 19–27 | Dài ở khái niệm nhập môn, thiếu liên hệ giữa phiên đọc, tranh chấp và quyết định chọn chỉ mục. | `backend/app/routers/document_versions.py`, `test_document_lifecycle_http.py:253–279` và kế hoạch truy vấn đã lưu. Chưa thấy cấu hình mức cô lập riêng trong mã ứng dụng được rà. | Gộp dữ liệu, CSDL, hệ quản trị. Dành chỗ cho MVCC, mức cô lập, khóa dòng và cách đọc kế hoạch. Kiểm tra mức cô lập khi đo mới. Phân biệt lý thuyết với cấu hình đã đo. |
| 15 | Tr. 31–46 | Nội dung về quyền, dữ liệu cũ, tìm kiếm dự phòng và thống kê bị lặp giữa 3.2, 3.4, 3.5, 3.6. Các đuôi 3.4.3a/b và 3.5.3a gây lệch thứ tự. | Tr. 38 có hai mục chữ cái, tr. 42 có 3.5.3a đứng trước 3.5.3 ở tr. 43. | Gộp cache vào tìm kiếm, trích dẫn vào hỏi đáp, kiểm tra quyền vào luồng truy xuất. Giữ 3.4.7 cho phương pháp đo. Dùng tiêu đề Word liên tục và cập nhật mọi dẫn chiếu. |
| 16 | Tr. 9–11, 59–60 | Hướng phát triển đứng riêng, mục lục ghi tr. 59 trong khi tiêu đề nằm ở tr. 60. | Bản kết xuất và cấu trúc Chương 5 của mẫu HDNK. | Dùng 5.1 Kết luận, 5.2 Hướng phát triển. Cập nhật mục lục, danh mục hình, bảng và số trang sau khi chèn hình. |
| 17 | Tr. 40, Bảng 9 | Tên CSV và tệp Python bị dịch. Dễ dẫn nhầm mã đo tích hợp cho phép A/B/C. | Có `benchmark-thong-ke.csv`, `benchmark-tich-hop.csv` và `backend/tests/evaluation/benchmark_document_stats.py`. Tệp Python hiện ở máy cục bộ, chưa do Git theo dõi. | Ghi tên nguyên dạng. Liên kết hai CSV theo từng đợt. Chỉ nêu script cho đợt tích hợp. Không cam kết người đọc tải được script từ GitHub. |
| 18 | Tr. 52–53, Hình 7–8 | Hình 7 có thanh dấu trang. Hình 8 có ký tự dạng ô vuông, chưa đủ căn cứ quy lỗi cho phông hoặc OCR. | Đã xem trực tiếp hai trang kết xuất. Nhánh PDF chỉ gọi OCR trong điều kiện cụ thể, có thể đọc trực tiếp lớp chữ. | Cắt viền trình duyệt, phóng phần kết quả của Hình 7 bằng ảnh đang có. Hình 8 ghi nhận giới hạn hiển thị/trích xuất. [CẦN BỔ SUNG: tệp gốc và ảnh đối chiếu nếu muốn xác định lỗi do phông cũ]. |
| 19 | Tr. 12, 26, 53–54, 59–60 | Nhãn “Hỏi đáp cùng AI”, “Tóm tắt AI” có thể khiến người đọc hiểu là mô hình sinh văn bản. | Giao diện `DocumentActionCard.tsx:193`, `QuestionAnswerPanel.tsx:69`. `backend/app/services/evidence_text.py:108,167` chọn phần trả lời và các câu tóm tắt từ nguồn. | Chú thích ngay dưới ảnh về việc truy xuất, chọn đoạn, sắp xếp câu và mở nguồn. Phân biệt mô hình embedding với mô hình sinh. Giữ tích hợp mô hình sinh trong hướng phát triển. |

### 1.4. Sai lệch phát hiện thêm khi kiểm tra các đoạn SQL

| Vị trí | Báo cáo đang ghi | Bằng chứng đối chiếu | Đề nghị chờ duyệt |
|---|---|---|---|
| Tr. 22 | Ví dụ `document_versions` dùng bigint và lược bỏ trường tệp. | `backend/app/models/document_version.py` dùng Integer cho id và document_id, bắt buộc file_path. | Trích đúng phần ràng buộc cần giải thích, ghi rõ nếu lược bớt cột. |
| Tr. 24–25 | Ví dụ cập nhật `documents.status`, ghi `publication_logs`, gọi `count_visible_documents` và tạo `public_documents`. | Chưa tìm thấy các đối tượng này trong migration và mô hình. Trạng thái duyệt thuộc hồ sơ đóng góp. Bản công khai có `is_public`. | Thay bằng ví dụ giao dịch có trong dự án và cặp hàm, khung nhìn vật hóa thực tế. Nếu giữ ví dụ lý thuyết, phải ghi rõ là ví dụ độc lập. |
| Tr. 26 và 52 | Tr. 26 chọn trực tiếp `chunk_id` từ `document_chunks`, tr. 52 dùng `c.id AS chunk_id`. | Migration `ea41b38547bc` tạo khóa chính `id`, khóa ngoại `run_id`. | Dùng tên cột theo lược đồ, thống nhất bí danh. Nếu lược bỏ phần xác định quyền, phải ghi rõ đây là trích đoạn truy vấn. |
| Tr. 50–51, Bảng 12 | `SELECT id, version_no FROM documents … FOR UPDATE` đọc cột không có trong bảng tài liệu. | `backend/app/routers/document_versions.py:55–76` khóa tài liệu cá nhân đủ điều kiện, sau đó đọc `document_versions` theo số giảm dần và so với `expected_version_no`. `test_document_lifecycle_http.py:253–280` yêu cầu hai mã 200 và 409, lịch sử [2, 1]. | Thể hiện hai bước truy vấn trong cùng giao dịch. Hai yêu cầu gửi cùng mốc V1. Sau khi một yêu cầu ghi V2, yêu cầu còn lại phát hiện mốc cũ. Không khẳng định hai giao dịch đồng thời giữ khóa và cùng đọc V1. |
| Tr. 54, 56 | Chưa tách rõ bộ đếm sự kiện với số người xem phân biệt và thống kê môn học. | Migration `d4e5f6a7b8c9` có trigger theo câu lệnh dùng bảng chuyển tiếp và hàm tính lại. `test_schema_sync_shares_and_community_stats.py:178–227` kiểm tra tác vụ làm mới riêng. | Giữ đoạn trigger có thật ở tr. 54. Chỉ ra phần làm ngay khi ghi, phần tính lại theo lô và phần tổng hợp theo môn. Không gắn thời gian của hàm cho tác vụ làm mới khác. |

## 2. Kết quả tính lại từ tệp đã có

### 2.1. Thống kê ở lô 100 tài liệu hoạt động

Dữ liệu gốc thuộc `docs/04-co-so-du-lieu/`. Đối chiếu theo `thu-nghiem-thong-ke.md`. Lọc `active_documents = 100`, tách theo phương pháp và sắp tăng dần chín giá trị `duration_ms`. Trung vị là số thứ năm của dãy đã sắp xếp, không nhất thiết là lượt chạy thứ năm.

| Ngày và nguồn | Phương pháp | Số lệnh từ ứng dụng | Nhỏ nhất (ms) | Trung vị (ms) | Lớn nhất (ms) |
|---|---|---:|---:|---:|---:|
| 19/12 · benchmark-thong-ke.csv | A · Lặp từng tài liệu | 601 | 200,229 | **218,611** | 236,520 |
| 19/12 · benchmark-thong-ke.csv | B · Một câu SQL theo lô | 1 | 7,753 | **8,227** | 8,474 |
| 19/12 · benchmark-thong-ke.csv | C · Gọi hàm xử lý theo lô | 1 | 7,829 | **8,277** | 8,598 |
| 20/12 · benchmark-tich-hop.csv | Hàm sau tích hợp, điều kiện đo riêng | Một lần gọi hàm được đo | 9,183 | **9,966** | 12,041 |

- **19/12/2026.** PostgreSQL 18.6 cục bộ, Unix socket, SQLAlchemy 2.0.31 và asyncpg 0.29.0. Bảng tạo theo ORM, 500 tài liệu, 50 người dùng, 50.000 sự kiện giả lập. Có làm nóng và tính thời gian xác nhận giao dịch. Mức 100 là số tài liệu có hoạt động trong 48 giờ.
- **20/12/2026.** PostgreSQL 18.7 trong container, Alembic tới `d4e5f6a7b8c9`, psycopg2. Có trigger khi tạo dữ liệu. Đồng hồ tính từ lúc gọi hàm đến lúc đọc số dòng trả về, không gồm commit. Không dùng kết quả này để tính mức tăng tốc so với A.
- **Diễn giải.** Trung vị A chia cho C xấp xỉ 26,4. Thời gian giảm 96,2% trong điều kiện thử. Trung vị B thấp hơn C 0,050 ms. Bằng chứng ủng hộ giảm số lượt trao đổi và xử lý theo tập. Không đủ cơ sở quy toàn bộ lợi ích cho việc đóng gói SQL thành hàm hay tuyên bố chênh lệch B/C có ý nghĩa thống kê.

### 2.2. Truy xuất ngày 28/11/2026

Nguồn là `docs/99-luu-tru/bao-cao/report-codex/phase-06A-artifacts/hybrid_benchmark.json` và tệp Markdown cùng tên. Bộ dữ liệu tổng hợp có 30 tài liệu, 60 câu. PostgreSQL 16.16, Python 3.11.17. Phép đo thời gian truy xuất dùng vector đã lưu đệm, không bao gồm thời gian tạo embedding.

| Phép kiểm tra | Từ khóa | Vector | Kết hợp | Cách đọc |
|---|---:|---:|---:|---|
| **Hit@5 trên tập đánh giá** | **21/24** | **19/24** | **21/24** | Có tài liệu đích trong năm kết quả đầu. Cao hơn là tốt hơn. |
| Hit@5 trên tập hiệu chỉnh | 22/24 | 24/24 | 24/24 | Không dùng làm bằng chứng độc lập. |
| Gộp hai tập có đáp án | 43/48 | 43/48 | 45/48 | Chỉ dùng để giải thích số cũ. |
| Câu thiếu căn cứ nhưng vẫn trả ứng viên | 0/6 | 6/6 | 0/6 | Tỷ lệ trả nhầm, thấp hơn là tốt hơn. |
| Câu kiểm tra quyền có kết quả bị cấm | 0/6 | 0/6 | 0/6 | Chưa quan sát rò rỉ trong sáu ca này. |

Sáu câu thiếu căn cứ và sáu câu kiểm tra quyền nằm ngoài 48 câu có đáp án. Mỗi nhóm sáu có ba câu hiệu chỉnh và ba câu đánh giá. Nếu chỉ tính ba câu đánh giá tương ứng, số trả nhầm theo thứ tự ba phương pháp là 0/3, 3/3, 0/3. Số ca lộ kết quả bị cấm đều bằng 0/3. Không dùng các tỷ lệ này để đánh giá chất lượng sinh câu trả lời.

**Hai đợt cần tách riêng.** Tệp `backend/tests/evaluation/reports/hybrid_benchmark.json` thuộc 27/11 trên PostgreSQL 18.7. Tìm kết hợp đạt 48/48 nhưng trả ứng viên trong 6/6 câu thiếu căn cứ. Báo cáo ghi ngày 28/11 nên các số ở bảng trên chỉ đối chiếu đúng ngày đó. Không suy ra nguyên nhân khác biệt là phiên bản PostgreSQL.

**Lỗi trả lời thiếu bước.** Biên bản `docs/99-luu-tru/bao-cao/report-codex/bao-cao-test-thuc-te-rag-document-1260.md:57` và ảnh `docs/99-luu-tru/test-case/bao-cao-test-rag-cai-thien/04-preorder-thieu-can-cu.png` ghi nhận lỗi. Đối chiếu `bao-cao-cai-thien-rag-va-goi-y-cau-hoi.md:74` trong cùng thư mục báo cáo và `backend/tests/test_document_insights.py:101`. Ca hồi quy kiểm tra giữ đủ chuỗi ba bước, không thay thế biên bản chạy lại tài liệu 1260.

## 3. Rà nguồn và số trích dẫn

Các số dưới đây là số cũ ở tr. 8 để tiện tra cứu. Chưa đánh lại số trên Word.

| Số cũ và đường dẫn cần kiểm tra | Vị trí | Phạm vi dùng được và điểm cần sửa |
|---|---|---|
| [1] [GitLab – kiến trúc](https://docs.gitlab.com/development/architecture/) | Tr. 16, 28 | Giữ cho mô hình lưu trữ GitLab. Kiểm tra checksum và phân quyền của thư viện bằng mã dự án. |
| [2] [Google Workspace – bộ lọc Drive](https://workspaceupdates.googleblog.com/2022/02/search-chips-in-google-drive-generally-available.html) | Tr. 15, 28 | Dùng cho bộ lọc tìm kiếm. Câu về quyền xem, nhận xét, chỉnh sửa cần nguồn riêng hoặc lược bỏ. Không dùng cho checksum. |
| [3] [OpenAI – mở rộng PostgreSQL](https://openai.com/index/scaling-postgresql/) | Tr. 16, 46 | Giữ cho kiến trúc đọc và ghi. Không dùng để chỉ nhà cung cấp embedding của đồ án. |
| [4] [Kho mã của nhóm](https://github.com/Nguyen06-CSE/Foundation-Project) | Tr. 12, 48–49, 51, 54–56, 59 | Cần chủ dự án xác nhận quyền đọc từ tài khoản hội đồng hoặc bản bàn giao. Tách đường dẫn CSV, JSON, migration và test trong phần đối chiếu. Không suy ra kho riêng tư chỉ vì chưa kiểm chứng được truy cập công khai. |
| [5] [PostgreSQL – ràng buộc](https://www.postgresql.org/docs/16/ddl-constraints.html) | Tr. 22, 28, 50 | Phù hợp cho FK, CHECK, UNIQUE và EXCLUDE. Tên cột, giới hạn năm phiên bản và hàm cắt lịch sử cần migration và test. |
| [6] [PostgreSQL – khóa tường minh](https://www.postgresql.org/docs/16/explicit-locking.html) | Tr. 24, 49, 51 | Giữ cho nguyên lý khóa. Quyền người dùng và mã HTTP phải đối chiếu router, test. |
| [7] [PostgreSQL – chỉ mục tìm kiếm toàn văn](https://www.postgresql.org/docs/16/textsearch-indexes.html) | Tr. 23, 38, 51 | Dùng cho GIN. Hành vi dự phòng và giao diện xem đoạn khớp cần mã ứng dụng hoặc hình. |
| [8] [pgvector](https://github.com/pgvector/pgvector) | Tr. 26, 38, 52 | Dùng cho kiểu vector và toán tử khoảng cách. Công thức trộn hạng của dự án nằm ở `backend/app/services/evidence_search.py:219–220`. |
| [9] [PostgreSQL – khung nhìn vật hóa](https://www.postgresql.org/docs/16/rules-materializedviews.html) | Tr. 24, 39, 54, 56 | Dùng cho nguyên lý. Điều phối, khóa, trigger, số đếm và thời gian thực tế phải dẫn về dự án. |

Các đường dẫn có dấu gạch ngang cần kiểm tra ở dạng liên kết bấm được sau khi Word tự ngắt dòng. Với nội dung mới về MVCC, mức cô lập và EXPLAIN, cần kiểm tra lại từng trang tài liệu PostgreSQL trước khi thêm vào danh mục. Bản tài liệu tham khảo PostgreSQL 16 không xác nhận phiên bản máy đã chạy từng phép thử.

## 4. Phương án đo GIN sau khi được duyệt

1. Dùng cơ sở dữ liệu tạm tách biệt. Ghi lại cấu hình CPU, RAM, hệ điều hành, phiên bản PostgreSQL, mức cô lập, cách sinh dữ liệu, số dòng và phiên bản mã. Tạo cột tìm kiếm theo đúng cấu hình của dự án.
2. Giữ nguyên bộ dữ liệu, truy vấn, người dùng, điều kiện truy cập, từ khóa và cách sắp xếp. Dùng từ khóa ít gặp và phổ biến. So sánh cùng phép tìm toàn văn khi vắng và khi có GIN. So sánh với LIKE sẽ thay đổi cả phép tìm.
3. Cập nhật thống kê bằng ANALYZE và kiểm tra không còn chỉ mục GIN tương đương ở nhánh đối chứng. Giữ lựa chọn tự nhiên của bộ lập kế hoạch. Không ép tắt quét tuần tự.
4. Làm nóng từng điều kiện, lặp cùng số lượt, luân phiên thứ tự nếu có thể. Đối chiếu tập ID và số kết quả. Lưu nguyên văn kế hoạch EXPLAIN (ANALYZE, BUFFERS), thời gian lập kế hoạch, thời gian thực thi và số khối đọc hoặc có sẵn trong bộ đệm.
5. Công bố trung vị theo từng từ khóa và kế hoạch thực tế. Nếu PostgreSQL vẫn chọn quét tuần tự hoặc GIN chậm hơn, giữ nguyên kết quả. Tách thời gian thực thi SQL khỏi thời gian phản hồi của ứng dụng.

## 5. Đối chiếu mẫu và dự toán trang

| Điểm kiểm tra | Hiện trạng | Phương án chờ duyệt |
|---|---|---|
| Lề và chữ | Báo cáo và PDF Khoa cùng lề trên, dưới, trái, phải lần lượt 2,5 / 2,5 / 3,5 / 2 cm. File HDNK dùng 2 / 3,17 / 3 / 2 cm. | Giữ lề theo PDF Khoa, chữ Times New Roman 13, giãn dòng 1,5, căn đều và số trang giữa chân trang. Học cách chia mục của HDNK. |
| Bìa và biểu mẫu | PDF nêu bìa chính và phụ theo M01. Bản hiện tại sau một bìa là nhận xét GVHD ở tr. 2. Phần đề cương ở tr. 4–8, vị trí ký và ngày cần kiểm tra ngắt trang. | Xác nhận bìa phụ có in riêng không. Giữ mẫu bìa và nội dung đề cương. Không tự đổi phần đã ký. |
| Độ dài | 60 trang toàn tệp. PDF nêu khoảng 40–80 trang nội dung chính. Mục tiêu của nhóm là 60–65 trang cả tệp. | Dự kiến giảm 4–6 trang từ lý thuyết nhập môn, phần lặp và Bảng 11. Dùng khoảng 7–9 trang cho use case, ERD, kiểm duyệt, kết quả đo, tài liệu tham khảo và bìa phụ nếu cần. Kiểm soát sau dàn trang, ưu tiên chữ trong hình đọc được. |
| Kiểm tra cuối | Hiện có 15 bảng đánh số và 8 hình nội dung. Số sẽ thay đổi khi bỏ Bảng 11 và chèn sơ đồ. | Mở lại bản sao, cập nhật trường Word, đối chiếu từng chỉ dẫn trong bài với mục lục, danh mục, số hình và bảng. Kiểm tra ngắt trang, đầu nối, độ nét và liên kết sau khi kết xuất. |

## 6. Các quyết định cần người viết xác nhận

1. **Kho học liệu.** [CẦN BỔ SUNG: phiên bản API dùng để bảo vệ]. Có dùng router hiện tại làm căn cứ mô tả và coi TC-LIB-01/02 là kịch bản cần cập nhật không? Có biên bản hoặc ảnh chạy thật khâu nộp, duyệt, từ chối và kiểm tra quyền không? Nếu chưa có, chỉ ghi mức đã triển khai và nêu ca dự kiến.
2. **Thử với người dùng.** [CẦN BỔ SUNG: số người, thời điểm, việc đã làm và ghi nhận]. Nếu không lưu bằng chứng, có đồng ý bỏ nhận định “thử với một số ít người” và giữ giới hạn chưa đo tải đồng thời không?
3. **Môi trường.** [CẦN BỔ SUNG: CPU, RAM, hệ điều hành của máy chạy ngày 28/11, 19/12 và 20/12]. Nếu không còn thông tin, ghi rõ phần không được lưu. Không lấy phần cứng hiện nay gán cho lần đo cũ.
4. **Mẫu Khoa.** Đã có bìa phụ in riêng chưa? Mục 7 của đề cương có được phép đổi thành dẫn chiếu hay cần giữ nguyên văn?
5. **Minh chứng.** [CẦN BỔ SUNG: đường dẫn hoặc cách cấp quyền đọc kho mã cho hội đồng]. Hình 7 chưa cần chụp lại. Với Hình 8, chỉ cần tệp và ảnh đối chiếu nếu muốn khẳng định nguyên nhân là phông chữ.
6. **Đối chiếu mã.** Có đồng ý thay các đoạn SQL minh họa ở tr. 22–26, 51 theo lược đồ đang dùng và tách hai đợt truy xuất 27–28/11 như bảng trên không?

**Sau khi duyệt**, đầu ra dự kiến gồm bản Word sửa trên bản sao, bảng thay đổi trước và sau, danh sách bằng chứng còn thiếu và 10 câu hỏi phản biện kèm câu trả lời gắn với mã. Bảng này là kết quả rà soát trước khi sửa.
