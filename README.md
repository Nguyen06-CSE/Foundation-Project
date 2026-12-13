<div align="center">

# Foundation Project

### Nền tảng quản lý, lưu trữ và chia sẻ học liệu số dành cho môi trường giáo dục đại học

**Foundation Project** hướng đến việc tập trung hóa học liệu, hỗ trợ quản lý tài liệu cá nhân, cộng tác theo nhóm và xây dựng thư viện số dùng chung có quy trình thẩm định.

</div>

---

## Giới thiệu

Trong môi trường đại học, tài liệu học tập thường được chia sẻ phân tán qua các nhóm trò chuyện, dịch vụ lưu trữ đám mây cá nhân hoặc thiết bị lưu trữ rời. Cách thức này khiến học liệu khó được kế thừa qua các học kỳ, phát sinh nhiều bản sao trùng lặp và thiếu một quy trình thống nhất để kiểm soát chất lượng, nguồn gốc cũng như quyền chia sẻ tài liệu.

**Foundation Project** được xây dựng nhằm giải quyết những vấn đề đó thông qua một nền tảng quản lý học liệu tập trung. Hệ thống cung cấp các không gian lưu trữ theo mục đích sử dụng, hỗ trợ tìm kiếm toàn văn, xem trước tài liệu trực tiếp và quy trình nộp duyệt trước khi tài liệu được công khai trong thư viện cộng đồng.

## Mục tiêu dự án

- **Tập trung hóa học liệu:** cung cấp một nơi thống nhất để lưu trữ, quản lý, tra cứu và chia sẻ tài liệu học tập.
- **Tổ chức lưu trữ theo nhu cầu:** phân tách rõ không gian cá nhân, không gian cộng tác nhóm và thư viện dùng chung.
- **Hạn chế dữ liệu trùng lặp:** sử dụng SHA-256 để nhận diện nội dung tệp và tránh lưu nhiều bản nhị phân giống nhau.
- **Tăng khả năng tra cứu:** hỗ trợ tìm kiếm toàn văn, bao gồm từ khóa tiếng Việt có dấu và không dấu, cùng các tiêu chí lọc liên quan.
- **Kiểm soát chất lượng học liệu:** áp dụng quy trình nộp, thẩm định và xuất bản tài liệu lên thư viện cộng đồng.
- **Ưu tiên triển khai cục bộ:** hướng đến khả năng cài đặt và vận hành trên máy cá nhân hoặc máy chủ nội bộ, không phụ thuộc vào dịch vụ lưu trữ đám mây thương mại.

## Các không gian lưu trữ chính

Hệ thống hiện được tổ chức thành **3 kho lưu trữ cốt lõi**:

| Kho lưu trữ | Mục đích | Một số chức năng tiêu biểu |
|---|---|---|
| **Kho cá nhân** (*Personal Repository*) | Không gian riêng tư để mỗi người dùng quản lý tài liệu học tập, nghiên cứu và ghi chú. | Tải lên tài liệu, quản lý thư mục và thẻ, yêu thích, danh sách đọc, ghi chú, thùng rác và khôi phục tài liệu. |
| **Kho nhóm** (*Workspace Repository*) | Không gian cộng tác dành cho nhóm học tập, nghiên cứu hoặc thực hiện đề tài. | Tạo workspace, mời thành viên, quản lý tài liệu và thẻ nhóm, phân quyền Owner/Admin/Member. |
| **Kho học liệu số** (*Community Library*) | Thư viện dùng chung của cơ sở đào tạo, tổ chức học liệu theo Khoa/Viện và Môn học. | Nộp tài liệu, thẩm định và xuất bản, tạo bộ học liệu, đánh giá tài liệu và ghi nhận lượt tải. |

> **Lưu ý về phạm vi:** Foundation Project sử dụng mô hình 3 kho nêu trên. Lớp học và Khoa/Viện là dữ liệu định danh hoặc dữ liệu phân loại, không phải các kho lưu trữ độc lập.

## Vai trò người dùng

Hệ thống quy định ba nhóm vai trò chính:

- **Sinh viên (Student):** quản lý kho cá nhân, tạo hoặc tham gia kho nhóm, tra cứu và tải học liệu cộng đồng, gửi tài liệu đóng góp lên thư viện số.
- **Giảng viên (Teacher):** sử dụng kho cá nhân và kho nhóm; thẩm định, duyệt tài liệu thuộc Khoa/Bộ môn phụ trách; tạo các bộ học liệu chuyên đề.
- **Quản trị viên (Admin):** quản trị người dùng và danh mục Khoa/Môn học, kiểm duyệt học liệu và quản lý các cấu hình, nhật ký hệ thống.

## Điểm nhấn kỹ thuật

- **Backend bất đồng bộ:** Python FastAPI, SQLAlchemy 2.0 AsyncSession và `asyncpg`.
- **Cơ sở dữ liệu:** PostgreSQL, sử dụng các ràng buộc và chỉ mục phù hợp với mô hình dữ liệu.
- **Tìm kiếm toàn văn:** PostgreSQL Full-Text Search (`tsvector`) kết hợp chỉ mục GIN.
- **Khử trùng lặp tệp:** SHA-256 checksum để nhận diện các tệp có nội dung giống nhau và hỗ trợ lưu trữ đơn bản.
- **Triển khai cục bộ:** định hướng Localhost-First, phù hợp cho việc cài đặt và trình diễn trong môi trường nội bộ; các chức năng semantic/AI có thể bật thêm provider embedding.

## Tra cứu ngữ nghĩa và hỗ trợ AI

Foundation Project có một lớp xử lý nội dung và truy xuất dựa trên vector, xây dựng trên PostgreSQL. Sau khi tài liệu được tải lên, hệ thống có thể kết hợp nội dung Markdown do bộ chuyển đổi tài liệu tạo ra với phần văn bản OCR lưu trong `document.content`, loại bỏ phần trùng lặp rồi chia thành các đoạn có thể truy nguyên về mục, trang hoặc slide gốc.

Chức năng hỏi đáp và tóm tắt được xây dựng để hỗ trợ người học khai thác học liệu, tra cứu kiến thức và kiểm chứng nguồn. Để tiết kiệm chi phí vận hành, hệ thống ưu tiên trả lời các câu hỏi cơ bản bằng nội dung đã có trong tài liệu: truy xuất đoạn liên quan bằng từ khóa/vector, xếp hạng câu gốc và trả câu trích dẫn kèm nguồn khi đạt điều kiện của bộ chọn đáp án. Tóm tắt cũng chọn câu đại diện thay vì gọi mô hình sinh văn bản. Chất lượng nhận diện câu hỏi vẫn cần cải thiện; độ tương đồng không bảo đảm đáp án đúng.

Hướng phát triển tiếp theo là hỏi đáp hai tầng: giữ luồng trích xuất cho câu hỏi có căn cứ trực tiếp, bổ sung LLM cho nhu cầu giải thích, suy luận hoặc tổng hợp nhiều nguồn. Chưa quyết định triển khai LLM cục bộ hay qua dịch vụ đám mây; lựa chọn sẽ dựa trên nhu cầu, chất lượng tiếng Việt, hạ tầng và chi phí thực đo. Xem [định hướng và kế hoạch cải thiện nhận diện câu hỏi](docs/99-luu-tru/ke-hoach/AI-Vector/dinh-huong-hoi-dap-hai-tang-va-nhan-dien-cau-hoi.md).

Các chức năng hiện có gồm:

- **Tìm kiếm kết hợp:** kết hợp PostgreSQL Full-Text Search với tìm kiếm ngữ nghĩa bằng `pgvector`; kết quả được hợp nhất bằng Reciprocal Rank Fusion. Người dùng có thể nhận biết tài liệu được tìm thấy bằng tiêu đề, nội dung hoặc ngữ nghĩa.
- **Hỏi đáp căn bản có dẫn nguồn:** trả lời dựa trên các câu hoặc đoạn đã có trong tài liệu, kèm citation để mở lại đúng nguồn. Khi chưa đủ căn cứ, hệ thống trả trạng thái thiếu căn cứ thay vì tự suy đoán.
- **Tóm tắt theo mục:** chọn các câu đại diện từ nội dung đã lập chỉ mục, giữ thứ tự mục và liên kết từng ý với đoạn nguồn. Tóm tắt được hiển thị cùng phần mô tả và không ghi đè mô tả gốc.
- **Gợi ý thẻ (tag):** đề xuất cả tag đã tồn tại trong kho và tag mới dựa trên nội dung tài liệu. Người dùng phải xác nhận trước khi dữ liệu được ghi.
- **Tài liệu liên quan:** tìm các tài liệu có nội dung tương đồng trong phạm vi người dùng được phép đọc, đồng thời loại tài liệu hiện tại và bản sao trùng checksum.
- **Thống kê chủ đề quan tâm:** tổng hợp môn/khoa, tag và hoạt động đọc trong khoảng 7 hoặc 30 ngày để người dùng nhận biết nhóm nội dung thường quan tâm.

Luồng xử lý được thực hiện bởi `index_worker` chạy riêng với API server. Worker lưu trạng thái `pending`, `retry`, `ready`, `empty` hoặc `failed`, ghi các đoạn vào `document_chunks` và chỉ công bố một bộ index active sau khi xử lý thành công. Các chức năng semantic/AI cần provider embedding tương thích OpenAI; tìm kiếm toàn văn vẫn có thể hoạt động độc lập khi provider không khả dụng.

> **Phạm vi hiện tại:** đây là RAG căn bản dựa trên nội dung gốc, chưa phải hỏi đáp sinh văn bản nâng cao. OCR chuyên biệt theo ngôn ngữ và model sinh câu trả lời local/API là hướng mở rộng sau này. Xem [đặc tả AI/vector](docs/05-tinh-nang/10-tra-cuu-ho-tro-AI-va-goi-y-noi-dung.md), [kiến trúc](docs/03-kien-truc/ai-vector-va-rag-co-ban.md) và [hồ sơ nghiệm thu](docs/06-kiem-thu-va-han-che/kiem-thu-ai-vector-va-ket-qua-nghiem-thu.md).

## Đóng góp cá nhân

Đây là đồ án do **một sinh viên thực hiện toàn bộ**, từ phân tích yêu cầu, thiết kế cơ sở dữ liệu và kiến trúc, xây dựng backend/frontend đến tích hợp xử lý tài liệu, kiểm thử và biên soạn tài liệu. Các đóng góp kỹ thuật trọng tâm nằm ở việc vận dụng và kết hợp các công nghệ để giải quyết những bài toán sau:

- **Tìm kiếm học liệu theo nhiều phương án:** triển khai tìm kiếm từ khóa bằng PostgreSQL Full-Text Search (FTS), xử lý tiếng Việt có dấu/không dấu với `unaccent`, đồng thời tích hợp tìm kiếm ngữ nghĩa bằng embedding và `pgvector`. Với tìm kiếm kết hợp (hybrid), sử dụng Reciprocal Rank Fusion (RRF) để hợp nhất thứ hạng từ tiêu đề, nội dung và ngữ nghĩa, thay vì cộng trực tiếp các điểm số khác thang đo. Kết quả được gom theo tài liệu để tài liệu có nhiều đoạn không chiếm ưu thế chỉ vì độ dài; giao diện nhận thông tin về phương thức đã tìm thấy kết quả. Khi provider embedding không khả dụng, hệ thống thông báo phần ngữ nghĩa không sẵn sàng và vẫn phục vụ các phương thức từ khóa đã được chọn. Xem [mã xử lý truy xuất](backend/app/services/evidence_search.py) và [kiểm thử hybrid](backend/tests/test_hybrid_search.py).

- **Hỏi đáp có căn cứ và truy nguyên nguồn:** xây dựng luồng truy xuất phục vụ RAG căn bản, từ thu thập nội dung Markdown/văn bản trích xuất, loại trùng, chia đoạn đến lưu vị trí nguồn. Phần hỏi đáp lựa chọn câu gốc phù hợp và trả kèm dẫn nguồn; phần tóm tắt giữ thứ tự mục và liên kết về đoạn tài liệu. Hệ thống phân biệt tài liệu chưa lập chỉ mục với trường hợp đã xử lý nhưng không đủ căn cứ trả lời. Phạm vi hiện tại là truy xuất và trích xuất nội dung, chưa tích hợp mô hình sinh câu trả lời nâng cao hay tự huấn luyện mô hình embedding. Xem [kiến trúc AI/vector](docs/03-kien-truc/ai-vector-va-rag-co-ban.md) và [kiểm thử hỏi đáp, dẫn nguồn](backend/tests/test_document_insights.py).

- **Lập chỉ mục nền và xử lý lỗi vận hành:** xây dựng worker chạy riêng với API, quản lý vòng đời lập chỉ mục, chia lô gọi embedding và xử lý giới hạn tần suất của provider. Cơ chế khóa công việc và duy trì quyền xử lý giúp tránh hai worker cùng nhận một tác vụ; checksum được dùng để nhận biết nội dung thay đổi. Bộ chỉ mục mới chỉ được công bố sau khi xử lý thành công, đồng thời có cơ chế thử lại hoặc ghi nhận thất bại. Xem [worker](backend/app/services/index_worker.py) và [kiểm thử lập chỉ mục](backend/tests/test_document_indexing.py).

- **Kết hợp chia sẻ dữ liệu với kiểm soát quyền và vòng đời tệp:** tổ chức mô hình ba kho, kiểm tra quyền truy cập tài liệu trong các luồng truy xuất và dẫn nguồn, đồng thời dùng SHA-256 để nhận diện nội dung trùng lặp. Khi xóa dữ liệu, kiểm tra các tham chiếu còn lại trước khi xóa tệp vật lý để tránh ảnh hưởng đến tài liệu đang dùng chung tệp. Xem [thiết kế phân quyền](docs/03-kien-truc/bao-mat-va-phan-quyen.md) và [kiểm thử lưu trữ, tham chiếu tệp](backend/tests/test_storage_dedup.py).

- **Xây dựng công cụ kiểm chứng giải pháp:** thiết kế bộ dữ liệu đánh giá có tài liệu nhiều định dạng, bản sao trùng nội dung, câu hỏi có đáp án, ngoài quyền và không có căn cứ; xây dựng runner so sánh FTS, vector và hybrid trên cùng dữ liệu. Bên cạnh các ca chức năng, bộ kiểm thử còn bao phủ lỗi provider, chỉ mục cũ, tác vụ đồng thời và dẫn nguồn không còn hợp lệ. Xem [bộ đánh giá tìm kiếm](backend/tests/evaluation/README.md).

## Kết quả đạt được

Sản phẩm đã hiện thực các phân hệ kho cá nhân, kho nhóm và kho học liệu cộng đồng cùng các chức năng tra cứu, chia sẻ và xử lý nội dung được giới thiệu ở trên. Các bằng chứng dưới đây làm rõ mức độ kiểm chứng của những phần kỹ thuật trọng tâm; số liệu được trích từ hồ sơ đã lưu, không phải kết quả chạy lại tại thời điểm chỉnh sửa README.

| Hạng mục | Kết quả và phạm vi xác minh | Minh chứng |
|---|---|---|
| Kiểm thử mã nguồn AI/vector | Hồ sơ ghi nhận bộ kiểm thử trọng tâm đạt **54 passed, 12 warnings** sau các thay đổi trạng thái/UI; kiểm tra TypeScript và production build frontend thành công. Đây là kết quả của bộ kiểm thử được chọn, không đại diện cho nghiệm thu toàn hệ thống. | [Hồ sơ nghiệm thu](docs/06-kiem-thu-va-han-che/kiem-thu-ai-vector-va-ket-qua-nghiem-thu.md) |
| Lập chỉ mục và khai thác nội dung | Lần nghiệm thu được ghi nhận cho tài liệu mẫu `#1085` có một bộ chỉ mục active ở trạng thái `ready`, **9 đoạn/9 embedding**; tìm kiếm, hỏi đáp có/thiếu căn cứ, tóm tắt và thống kê 7/30 ngày đã được chạy ở mức service. | [Kết quả vận hành mẫu](docs/06-kiem-thu-va-han-che/kiem-thu-ai-vector-va-ket-qua-nghiem-thu.md) |
| Kiểm soát truy xuất theo quyền | Trong benchmark tìm kiếm, cả ba phương án ghi nhận **0/6 truy vấn ngoài quyền làm lộ tài liệu bị cấm**. Kết quả giới hạn trong các tình huống của bộ dữ liệu thử. | [Báo cáo benchmark](backend/tests/evaluation/reports/hybrid_benchmark.md) |
| Kiểm thử các tình huống lỗi | Đã xây dựng ca kiểm thử fallback khi provider lỗi, nguồn trích dẫn cũ, mất quyền xử lý tác vụ, tranh chấp giữa worker và xóa tệp còn tham chiếu. Việc có ca kiểm thử được phân biệt với kết quả chạy nghiệm thu thực tế. | [Bộ kiểm thử backend](backend/tests/) |

**So sánh các phương án tìm kiếm.** Báo cáo ngày **27/11/2026** sử dụng bộ dữ liệu tổng hợp gồm **30 tài liệu và 60 câu hỏi**: 48 câu có đáp án, 6 câu ngoài quyền và 6 câu không có căn cứ. Hit@5 là tỷ lệ câu hỏi có ít nhất một tài liệu đúng trong 5 kết quả đầu, được tính trên 48 câu có đáp án.

| Phương án | Hit@5 | Thời gian truy xuất p50 | Thời gian truy xuất p95 |
|---|---:|---:|---:|
| Từ khóa (FTS) | 89,58% | 288,42 ms | 476,94 ms |
| Ngữ nghĩa (vector) | 89,58% | 80,92 ms | 135,28 ms |
| Kết hợp (hybrid/RRF) | 100% | 129,25 ms | 176,94 ms |

Trong lần đo này, hybrid tìm được tài liệu đúng trong top 5 cho toàn bộ câu hỏi có đáp án của bộ thử. Thời gian trên chỉ đo bước truy xuất với **embedding đã được cache**, không phải thời gian từ thao tác trên giao diện đến khi hiển thị kết quả. Xem [báo cáo chi tiết](backend/tests/evaluation/reports/hybrid_benchmark.md) và [dữ liệu kết quả JSON](backend/tests/evaluation/reports/hybrid_benchmark.json).

**Giới hạn của kết quả:** ở cùng benchmark, vector và hybrid vẫn trả kết quả cho cả 6 câu không có căn cứ, trong khi FTS không trả kết quả cho các câu này. Vì vậy, có kết quả tương đồng không đồng nghĩa có bằng chứng trả lời; bước kiểm tra căn cứ của hỏi đáp cần được đánh giá riêng. Bộ dữ liệu còn nhỏ và tổng hợp, nên chưa thể suy rộng thành chất lượng tìm kiếm trên kho học liệu thực tế. Hồ sơ nghiệm thu cũng còn ghi nhận các phần cần xác minh thêm: ma trận quyền trên môi trường chạy thật, tích hợp tải lên, kiểm thử trình duyệt với worker và đánh giá độ liên quan trên dữ liệu rộng hơn.

## Giao diện ứng dụng

Các hình ảnh dưới đây minh họa những màn hình chính và các chức năng tiêu biểu của Foundation Project.

Hình ảnh được bố trí theo dạng bảng **2 cột**, giúp tăng kích thước hiển thị và thuận tiện quan sát chi tiết giao diện. Các ảnh sử dụng đường dẫn tương đối từ thư mục gốc repository.

<table>
  <tr>
    <td width="50%">
      <img src="docs/qa-screenshots/01_login_page.png" alt="Trang đăng nhập" width="100%" />
      <p align="center"><sub>01 · Đăng nhập</sub></p>
    </td>
    <td width="50%">
      <img src="docs/qa-screenshots/02_personal_dashboard.png" alt="Dashboard cá nhân" width="100%" />
      <p align="center"><sub>02 · Dashboard cá nhân</sub></p>
    </td>
  </tr>
  <tr>
    <td width="50%">
      <img src="docs/qa-screenshots/03_create_folder_modal.png" alt="Tạo thư mục" width="100%" />
      <p align="center"><sub>03 · Tạo thư mục</sub></p>
    </td>
    <td width="50%">
      <img src="docs/qa-screenshots/04_folder_created_success.png" alt="Tạo thư mục thành công" width="100%" />
      <p align="center"><sub>04 · Tạo thư mục thành công</sub></p>
    </td>
  </tr>
  <tr>
    <td width="50%">
      <img src="docs/qa-screenshots/05_documents_grid_view.png" alt="Tài liệu dạng lưới" width="100%" />
      <p align="center"><sub>05 · Tài liệu dạng lưới</sub></p>
    </td>
    <td width="50%">
      <img src="docs/qa-screenshots/06_documents_list_view.png" alt="Tài liệu dạng danh sách" width="100%" />
      <p align="center"><sub>06 · Tài liệu dạng danh sách</sub></p>
    </td>
  </tr>
  <tr>
    <td width="50%">
      <img src="docs/qa-screenshots/07_upload_document_modal.png" alt="Tải tài liệu lên" width="100%" />
      <p align="center"><sub>07 · Tải tài liệu lên</sub></p>
    </td>
    <td width="50%">
      <img src="docs/qa-screenshots/08_groups_list.png" alt="Danh sách nhóm" width="100%" />
      <p align="center"><sub>08 · Danh sách nhóm</sub></p>
    </td>
  </tr>
  <tr>
    <td width="50%">
      <img src="docs/qa-screenshots/09_create_group_modal.png" alt="Tạo nhóm" width="100%" />
      <p align="center"><sub>09 · Tạo nhóm</sub></p>
    </td>
    <td width="50%">
      <img src="docs/qa-screenshots/10_group_created_detail.png" alt="Chi tiết nhóm" width="100%" />
      <p align="center"><sub>10 · Nhóm đã tạo</sub></p>
    </td>
  </tr>
  <tr>
    <td width="50%">
      <img src="docs/qa-screenshots/11_group_space_detail.png" alt="Không gian nhóm" width="100%" />
      <p align="center"><sub>11 · Không gian nhóm</sub></p>
    </td>
    <td width="50%"></td>
  </tr>
</table>

## Video và hình ảnh động minh họa

Khu vực này tổng hợp các video và ảnh GIF mô tả những luồng hoạt động tiêu biểu của **Foundation Project**. Nội dung được chia thành từng nhóm chức năng để người xem dễ dàng theo dõi quá trình sử dụng hệ thống.

<h3>LUỒNG HOẠT ĐỘNG CỦA TOÀN HỆ THÔNG</h3>
<video controls width="100%">
  <source src="docs/99-luu-tru/vid-minh-hoa-so-do-luong/minh-hoa-luong-hoat-dong-Toan-he-thong.mp4" type="video/mp4">
</video>
<p><sub>Video giới thiệu tổng quan toàn bộ luồng hoạt động của ứng dụng.</sub></p>

<br>

<table>
  <tr>
    <td width="50%" valign="top">
      <h3>01 · Upload tài liệu</h3>
      <img src="docs/99-luu-tru/vid-minh-hoa-so-do-luong/01-upload-dedup-flow.gif" width="100%" alt="GIF luồng upload và chống trùng lặp tài liệu"/>
      <p><sub>Minh họa quá trình tải lên và kiểm tra trùng lặp tài liệu cá nhân.</sub></p>
    </td>
    <td width="50%" valign="top">
      <h3>02 · Không gian NHÓM</h3>
      <img src="docs/99-luu-tru/vid-minh-hoa-so-do-luong/02-Nhom.gif" width="100%" alt="GIF mời thành viên vào không gian nhóm"/>
      <p><sub>Minh họa tạo không gian làm việc nhóm và mời thành viên tham gia.</sub></p>
    </td>
  </tr>
  <tr>
   <tr>
    <td width="50%" valign="top">
      <h3>03 · Không gian Kho Học Liệu</h3>
      <img src="docs/99-luu-tru/vid-minh-hoa-so-do-luong/03-duyet-tai-lieu-kho-hoc-lieu.gif" width="100%" alt="GIF duyệt tài liệu kho học liệu"/>
      <p><sub>Minh họa quy trình đóng góp và kiểm duyệt tài liệu trên Kho Học Liệu.</sub></p>
    </td>
    <td width="50%" valign="top">
      <h3>04 · Chia sẻ tài liệu</h3>
      <img src="docs/99-luu-tru/vid-minh-hoa-so-do-luong/06-chia-se-tai-lieu.gif" width="100%" alt="GIF chia sẻ tài liệu"/>
      <p><sub>Minh họa các tùy chọn chia sẻ và liên kết tài liệu giữa các không gian.</sub></p>
    </td>
  </tr>
  <tr>
   <tr>
    <td width="50%" valign="top">
      <h3>05 · AI - Vector - RAG - Embedding (ngắn gọn)</h3>
        https://github.com/user-attachments/assets/30932341-445d-44d5-8f22-b66fce437a55
      <p><sub>Tóm tắt nhanh luồng xử lý dữ liệu Vector, Embedding và truy xuất RAG.</sub></p>
    </td>
    <td width="50%" valign="top">
      <h3>05 · AI - Vector - RAG - Embedding (đầy đủ)</h3>
      <a href="https://drive.google.com/file/d/17rIYI8ocCyz5TLFYJ1NM7kdT8IZ7TN-f/view?usp=sharing" target="_blank"><b>Mở video trên Google Drive</b></a>
      <video controls width="100%">
        <source src="docs/99-luu-tru/vid-minh-hoa-so-do-luong/10-vector-RAG-detail.mp4" type="video/mp4">
      </video>
      <p><sub>Giải thích chi tiết kiến trúc và quy trình hoạt động của AI - RAG.</sub></p>
    </td>
  </tr>
</table>

## Tài liệu dự án

Foundation Project được xây dựng kèm theo hệ thống tài liệu phục vụ quá trình phân tích, thiết kế, phát triển, kiểm thử và nghiệm thu sản phẩm.

Tài liệu được tổ chức theo từng nhóm nội dung. Các tài nguyên có thể được lưu trực tiếp trong repository hoặc trên những nền tảng bên ngoài như Google Drive, Google Docs và Google Slides.

### 1. Tổng quan và phân tích dự án

| Tài liệu | Mô tả | Nguồn |
|---|---|---|
| Bối cảnh và mục tiêu | Lý do hình thành, vấn đề cần giải quyết và mục tiêu dự án. | [Xem tài liệu](docs/01-overview/boi-canh-va-muc-tieu.md) |
| Phạm vi sản phẩm | Phạm vi chức năng và mô hình 3 kho lưu trữ. | [Xem tài liệu](docs/01-overview/pham-vi-san-pham.md) |
| Từ điển thuật ngữ | Giải thích các thuật ngữ nghiệp vụ và kỹ thuật. | [Xem tài liệu](docs/01-overview/thuat-ngu.md) |
| Đặc tả yêu cầu | Yêu cầu chức năng và phi chức năng. | [Google Drive](#) |

### 2. Phân tích và thiết kế hệ thống

| Tài liệu | Mô tả | Nguồn |
|---|---|---|
| Sơ đồ ERD | Mô hình thực thể và quan hệ cơ sở dữ liệu. | [Xem sơ đồ](https://nguyen06-cse.github.io/Foundation-Project/diagrams/so-do-erd.html) |
| Use Case Diagram | Sơ đồ các chức năng theo vai trò người dùng. | [Google Drive](#) |
| Kiến trúc hệ thống | Mô hình tổng thể và cách các thành phần tương tác. | [Google Drive](#) |
| Thiết kế giao diện | Bản thiết kế UI/UX và luồng trải nghiệm người dùng. | [Figma](#) |

### 3. Tài liệu kỹ thuật

| Tài liệu | Mô tả | Nguồn |
|---|---|---|
| Backend | Kiến trúc FastAPI, API và xử lý nghiệp vụ. | [Xem tài liệu](#) |
| Frontend | Cấu trúc React, quản lý trạng thái và tích hợp API. | [Xem tài liệu](#) |
| Database | Thiết kế PostgreSQL, bảng dữ liệu, quan hệ và chỉ mục. | [Xem tài liệu](#) |
| Cơ chế lưu trữ | Quy trình upload, SHA-256, kiểm tra trùng lặp và quản lý tệp. | [Xem tài liệu](#) |
| API Documentation | Danh sách API và hướng dẫn sử dụng. | [Swagger UI](#) |

### 4. Hướng dẫn sử dụng

| Tài liệu | Đối tượng | Nguồn |
|---|---|---|
| Hướng dẫn sinh viên | Quản lý tài liệu cá nhân, nhóm và thư viện cộng đồng. | [Google Drive](#) |
| Hướng dẫn giảng viên | Quản lý học liệu và thẩm định tài liệu. | [Google Drive](#) |
| Hướng dẫn quản trị viên | Quản lý người dùng, danh mục và hệ thống. | [Google Drive](#) |

### 5. Kiểm thử và nghiệm thu

| Tài liệu | Mô tả | Nguồn |
|---|---|---|
| Test Case | Danh sách các trường hợp kiểm thử chức năng. | [Google Drive](#) |
| Kết quả kiểm thử | Tổng hợp kết quả và lỗi phát hiện trong quá trình kiểm thử. | [Google Drive](#) |
| Tiêu chí nghiệm thu | Các tiêu chí đánh giá chất lượng và khả năng vận hành. | [Google Drive](#) |

### 6. Báo cáo và thuyết trình

| Tài liệu | Định dạng | Nguồn |
|---|---|---|
| Báo cáo đồ án | DOCX / PDF | [Google Drive](#) |
| Slide thuyết trình | PPTX / Google Slides | [Google Drive](#) |
| Đề cương đồ án | DOCX / PDF | [Google Drive](#) |
| Tài liệu chuẩn bị bảo vệ | DOCX / PDF | [Google Drive](#) |

### 7. Tài nguyên bổ sung

| Tài nguyên | Mô tả | Nguồn |
|---|---|---|
| Kho mã nguồn | Mã nguồn chính của dự án. | [GitHub Repository](https://github.com/Nguyen06-CSE/Foundation-Project) |
| Thiết kế giao diện | Các bản thiết kế và tài nguyên UI/UX. | [Figma](#) |
| Thư viện số trực tuyến | Truy cập phiên bản demo của ứng dụng. | [Mở ứng dụng](https://macbook-pro-2.taile4a1e8.ts.net/library) |

**Lưu ý:** Những liên kết `#` trong bảng là vị trí chờ cập nhật. Hãy thay thế bằng đường dẫn tài liệu thực tế trước khi công bố README.

## Tiêu chí nghiệm thu định hướng

| Tiêu chí | Mục tiêu |
|---|---|
| Toàn vẹn dữ liệu | Tệp tải lên và tải xuống giữ nguyên SHA-256 checksum. |
| Tiết kiệm dung lượng | Nhiều lần tải lên cùng một nội dung không làm phát sinh nhiều bản lưu vật lý. |
| Hiệu năng tìm kiếm | Hướng đến thời gian phản hồi truy vấn Full-Text Search dưới 100 ms trong môi trường local. |
| Khả năng vận hành độc lập | Có thể khởi chạy và trình diễn phần lõi trên máy cá nhân; semantic/AI phụ thuộc provider embedding nếu được bật. |

---

<div align="center">

**Foundation Project**  
*Nền tảng quản lý và chia sẻ tri thức học thuật.*

</div>

## Truy cập ứng dụng

Bạn có thể truy cập phiên bản triển khai thử nghiệm tại liên kết bên dưới.

[**Thư viện số – Quản lý tài liệu**](https://macbook-pro-2.taile4a1e8.ts.net/library)

> **Lưu ý:** Ứng dụng được triển khai trên máy chủ cá nhân. Đường dẫn chỉ hoạt động khi máy chủ và các dịch vụ liên quan đang được khởi chạy; ứng dụng có thể không truy cập được khi máy chủ tắt.
