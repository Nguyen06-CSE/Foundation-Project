---
title: "Tra cứu, hỗ trợ AI và gợi ý nội dung"
sidebar_label: "Tra cứu AI"
sidebar_position: 10
---

# Tra cứu, hỗ trợ AI và gợi ý nội dung

## 1. Mục đích và phạm vi

AI-Vector giúp người dùng tìm tài liệu theo từ khóa lẫn ý nghĩa, tra cứu nội dung có căn cứ, và khai thác các gợi ý hữu ích ngay trong kho cá nhân hoặc kho nhóm. Chức năng đã được tích hợp vào ứng dụng; để vận hành đầy đủ cần có tài liệu đã lập chỉ mục, PostgreSQL với các extension cần thiết và worker/provider embedding được cấu hình.

Tên “AI-Vector” mô tả một nhóm tính năng, không có nghĩa mọi thao tác đều gọi mô hình sinh ngôn ngữ hoặc đều dùng vector:

| Tính năng | Cách hoạt động chính | Kết quả người dùng thấy |
|---|---|---|
| Tìm kiếm kết hợp | Hợp nhất thứ hạng từ khóa và độ tương đồng vector | Danh sách tài liệu, đoạn trích và phương thức khớp |
| Hỏi đáp trên tài liệu | Tìm các đoạn trong tài liệu đang mở, chọn câu gốc phù hợp | Câu trả lời trích từ tài liệu hoặc thông báo chưa đủ căn cứ, kèm nguồn |
| Tóm tắt | Chọn câu đại diện từ các đoạn đã lập chỉ mục, loại ý trùng và lưu vào index run | Một đoạn tóm tắt, phạm vi nội dung đã đọc và nguồn |
| Gợi ý nhãn (tag) | Đối chiếu nhãn hiện có và heading trong các đoạn | Nhãn có thể chọn hoặc tên nhãn mới để người dùng xem xét |
| Tài liệu liên quan | Dùng heading của tài liệu hiện tại để tìm nội dung toàn văn tương ứng | Tối đa năm tài liệu có đoạn nguồn liên quan |
| Thống kê chủ đề | Tổng hợp lượt đọc, môn/khoa và nhãn trong 7 hoặc 30 ngày | Các chủ đề và hoạt động đọc của người dùng |

Hỏi đáp và tóm tắt hiện là **RAG trích xuất**: câu trả lời/tóm tắt lấy từ câu gốc trong tài liệu. Đây không phải chế độ viết câu trả lời tự do bằng LLM. Gợi ý tag, tài liệu liên quan và thống kê cũng không phải nội dung do mô hình tự sinh.

## 2. Thành phần và điểm vào

### Cơ sở lựa chọn cách tiếp cận

AI ngày càng được sử dụng như một trợ lý học tập, giúp người học đặt câu hỏi và tiếp cận kiến thức theo nhu cầu. Trong thư viện số, hỏi đáp và tóm tắt giúp rút ngắn thao tác tìm nội dung trong học liệu dài, đồng thời giữ liên kết đến nguồn để kiểm chứng. Hệ thống ưu tiên tận dụng nội dung đã có thay vì gọi mô hình sinh văn bản cho mọi yêu cầu, qua đó hạn chế chi phí vận hành và các lần xử lý không cần thiết.

Định hướng chức năng gồm hai tầng:

| Tầng | Nhu cầu và cách xử lý | Trạng thái |
|---|---|---|
| Cơ bản | Câu hỏi có đáp án trực tiếp trong tài liệu; truy xuất đoạn, chọn câu gốc và trả kèm dẫn nguồn. Tóm tắt chọn các câu đại diện. | Đã có luồng trích xuất; chất lượng nhận diện và lựa chọn đáp án còn cần cải thiện |
| Nâng cao | Cần giải thích, suy luận hoặc tổng hợp nhiều nguồn; dự kiến kết hợp truy xuất tài liệu được phép đọc với LLM để tạo câu trả lời có căn cứ. | Định hướng phát triển, chưa triển khai hoặc chốt model/local/cloud |

Embedding biểu diễn văn bản thành vector để tìm nội dung liên quan; LLM sinh văn bản tạo phần diễn giải. Vì vậy tầng cơ bản không gọi LLM sinh câu trả lời nhưng vẫn có thể phát sinh chi phí embedding. Một câu hỏi ngắn chưa chắc đơn giản, và một câu hỏi dài vẫn có thể có đáp án trực tiếp. Việc chuyển tầng phải dựa trên yêu cầu và căn cứ tìm được, không chỉ độ dài câu hỏi hoặc việc bộ chọn đáp án trả thiếu căn cứ.

Tầng nâng cao sẽ ưu tiên các model có chất lượng tốt đối với tiếng Việt. Quyết định chạy cục bộ hay dùng dịch vụ đám mây cần dựa trên đánh giá nhu cầu, phần cứng, độ trễ, số người dùng đồng thời và tổng chi phí. Chưa cam kết tự động gọi LLM khi tầng cơ bản không trả lời được. Xem [định hướng và các ý tưởng cải thiện](../99-luu-tru/ke-hoach/AI-Vector/dinh-huong-hoi-dap-hai-tang-va-nhan-dien-cau-hoi.md).

### Các thành phần hiện có

```mermaid
flowchart LR
    U[Người dùng] --> UI[Giao diện thư viện]
    UI --> API[FastAPI]
    API --> AUTH[Kiểm tra quyền và tài liệu hiện hành]
    AUTH --> PG[(PostgreSQL)]
    PG --> FTS[FTS trên nội dung/đoạn]
    PG --> VEC[pgvector]
    API --> EMB[Embedding API tương thích OpenAI]
    EMB --> API
    FTS --> RANK[Truy xuất và xếp hạng]
    VEC --> RANK
    RANK --> API
    API --> UI
    UI --> U

    DOC[Tài liệu mới hoặc nội dung được cập nhật] --> RUN[document_index_runs]
    RUN --> WORKER[Worker lập chỉ mục]
    WORKER --> CHUNKS[document_chunks: nội dung, vị trí, FTS, vector]
    CHUNKS --> PG
```

### API và giao diện

| Nghiệp vụ | API chính | Vị trí giao diện |
|---|---|---|
| Tìm kiếm kết hợp | `GET /search/full?mode=hybrid&q=...` | Trang kết quả tìm kiếm |
| Hỏi đáp | `POST /documents/{id}/questions` | Tab **Hỏi đáp cùng AI** |
| Gợi ý câu hỏi | `GET /documents/{id}/question-suggestions` | Các nút gợi ý trong ô hỏi |
| Tóm tắt | `GET /documents/{id}/summary` | Tab **Mô tả**, mục **Tóm tắt AI** |
| Trạng thái chỉ mục | `GET /documents/{id}/index-status` | Tab thông tin/insights của tài liệu |
| Đọc một đoạn nguồn | `GET /documents/{id}/chunks/{chunk_id}` | Citation và liên kết **Mở ngữ cảnh** |
| Gợi ý nhãn | `GET /documents/{id}/tag-suggestions` | Khu vực **Nhãn dán** khi chỉnh sửa |
| Tài liệu liên quan | `GET /documents/{id}/related` | Tab **Hỏi đáp cùng AI** |
| Thống kê của tôi | `GET /stats/me?days=7` hoặc `days=30` | Trang thống kê |

Các API insight kiểm tra quyền truy cập trước khi trả nội dung. Citation gắn với đoạn và lần lập chỉ mục đang hoạt động, không chỉ trỏ đến một câu chữ không rõ nguồn.

## 3. Luồng A — Nạp và lập chỉ mục tài liệu

Đây là luồng nền, thường chạy sau khi tải tài liệu lên hoặc khi nội dung/checksum thay đổi. Người dùng không cần đợi worker chạy đồng bộ trong lúc đang gửi câu hỏi.

```mermaid
sequenceDiagram
    actor User as Người dùng
    participant UI as Giao diện
    participant API as API
    participant DB as PostgreSQL
    participant W as Index worker
    participant E as Embedding API

    User->>UI: Tải lên hoặc cập nhật tài liệu
    UI->>API: Gửi metadata và nội dung/tệp
    API->>DB: Lưu tài liệu, checksum và tạo index run pending
    W->>DB: Claim run đến hạn (pending/retry)
    W->>DB: Đọc Markdown và nội dung đã trích xuất
    W->>W: Chuẩn hóa, loại trùng, chia chunk và gắn vị trí
    W->>E: Gửi các batch nội dung để tạo embedding
    E-->>W: Trả vector
    W->>DB: Lưu chunk, FTS và vector
    W->>DB: Kiểm tra checksum rồi publish run active
    UI->>API: Đọc trạng thái và coverage
    API->>DB: Đọc index run hiện hành
    DB-->>API: ready/empty/retry/failed và coverage
    API-->>UI: Trả trạng thái chỉ mục
```

### Các bước xử lý

1. **Tạo phiên bản cần lập chỉ mục.** Khi tài liệu mới được lưu hoặc nội dung liên quan thay đổi, hệ thống tạo `document_index_runs` gắn với checksum và đưa run vào hàng đợi.
2. **Worker nhận việc.** Worker claim run `pending` hoặc `retry`, giữ lease để tránh nhiều worker xử lý cùng một run. Lỗi tạm thời có thể đưa run về `retry`; lỗi vượt giới hạn được đánh dấu `failed`.
3. **Thu thập nội dung.** Worker kết hợp Markdown với nội dung đã trích xuất/OCR từ `document.content`, loại phần lặp, giữ cấu trúc heading và vị trí có thể xác định như trang hoặc slide.
4. **Chia đoạn.** Nội dung được chia thành các chunk có thứ tự. Mỗi chunk giữ văn bản gốc và thông tin nguồn để tìm kiếm, trích dẫn và mở lại ngữ cảnh.
5. **Tạo chỉ mục.** PostgreSQL tạo dữ liệu tìm kiếm toàn văn cho đoạn; worker gửi các batch đến embedding provider và lưu vector trong pgvector.
6. **Publish phiên bản hoàn chỉnh.** Worker xác nhận run còn đúng checksum và đủ dữ liệu trước khi đánh dấu active. Nếu tài liệu đã thay đổi giữa chừng, run cũ không được dùng làm nguồn mới.
7. **Báo trạng thái và độ bao phủ.** Giao diện đọc trạng thái cùng coverage (đầy đủ, một phần hoặc rỗng); người dùng có thể thấy khi tài liệu còn đang xử lý hoặc cần thử lại.

**Lưu ý:** `ready` nghĩa là run đã được công bố để tra cứu, không khẳng định OCR đã nhận diện hoàn hảo mọi trang. Coverage và vị trí citation cho biết phạm vi thực tế đã đọc được.

## 4. Luồng B — Tìm kiếm và hỏi đáp khi người dùng tra cứu

Sau khi có index run phù hợp, mỗi yêu cầu được xử lý theo đường riêng: tìm kiếm có thể chạy trên toàn bộ tài liệu người dùng được phép xem; hỏi đáp giới hạn vào tài liệu đang mở.

```mermaid
sequenceDiagram
    actor User as Người dùng
    participant UI as Giao diện
    participant API as API
    participant DB as PostgreSQL
    participant E as Embedding API

    User->>UI: Nhập truy vấn hoặc câu hỏi
    UI->>API: Gửi truy vấn
    API->>DB: Kiểm tra quyền, checksum và active run
    API->>E: Vector hóa truy vấn (khi semantic được bật)
    E-->>API: Vector của truy vấn
    API->>DB: Truy xuất FTS và/hoặc vector trên nội dung được phép
    DB-->>API: Đoạn ứng viên kèm vị trí và xếp hạng
    API->>API: Hợp nhất/xếp hạng; kiểm tra căn cứ và dựng citation
    API-->>UI: Kết quả, câu trả lời hoặc trạng thái chưa đủ căn cứ
    UI-->>User: Hiển thị đoạn trích và thao tác mở nguồn
```

### Tìm kiếm kết hợp

1. Giao diện gửi truy vấn đến `GET /search/full` với `mode=hybrid`.
2. API thực hiện nhánh từ khóa trên tiêu đề/nội dung và nhánh semantic trên embedding của các đoạn. Chỉ tài liệu được phép đọc, chưa bị xóa và thuộc checksum/model phù hợp mới được xét.
3. Mỗi nhánh xếp hạng tài liệu; Reciprocal Rank Fusion (RRF, hằng số 60) hợp nhất thứ hạng để một tài liệu không bị ưu tiên chỉ vì có nhiều chunk.
4. API trả danh sách phân trang, đoạn trích, citation khi có chunk phù hợp và `match.methods` như `lexical_title`, `lexical_content`, `semantic`. Giao diện dùng các phương thức này làm badge giải thích vì sao tài liệu xuất hiện.
5. Nếu embedding provider không dùng được, tìm kiếm vẫn có thể trả nhánh từ khóa và đánh dấu semantic không khả dụng (`fallback`/`unavailable_match_fields`).

Client cũ không truyền `mode` vẫn dùng tìm kiếm keyword. Chế độ hybrid không thay đổi ý nghĩa của kết quả: một tài liệu được tìm thấy không đồng nghĩa tài liệu chắc chắn trả lời câu hỏi.

### Hỏi đáp có dẫn nguồn

1. Người dùng đặt câu hỏi trong tab **Hỏi đáp cùng AI** của một tài liệu.
2. API kiểm tra người dùng còn quyền đọc tài liệu và tài liệu có active index run khớp checksum hay không. Nếu chưa sẵn sàng, API trả trạng thái `not_ready`.
3. API xếp hạng các chunk trong chính tài liệu đó theo mức liên quan từ vector truy vấn và tín hiệu toàn văn. Quyền và active run được kiểm tra ngay trong truy vấn lấy nội dung.
4. Bộ xử lý so khớp câu hỏi với các câu nguyên văn trong chunk, chọn câu có đủ mức liên quan và giữ citation của chunk. Không gọi mô hình sinh văn bản để tự viết câu trả lời.
5. Nếu có câu đủ căn cứ, UI hiển thị câu gốc và nguồn. Nếu không, UI báo **“Chưa đủ căn cứ trong tài liệu để trả lời câu hỏi này”** thay vì tạo đáp án suy đoán.
6. Người dùng chọn citation hoặc **Mở ngữ cảnh** để quay về đoạn nguồn. Endpoint kiểm tra lại quyền và hiệu lực đoạn tại thời điểm đọc.

#### Cải thiện nhận diện câu hỏi và câu trả lời

Luồng hiện tại đã bổ sung các quy tắc an toàn sau:

- Từ dừng tiếng Việt được loại trước khi bỏ dấu, nên các khái niệm như `lá` không bị đồng nhất với từ chức năng `là`.
- Dòng đánh số Markdown được giữ nguyên; câu dẫn kết thúc bằng dấu hai chấm được ghép với phần liệt kê hoặc mệnh đề ngay sau đó.
- Với câu hỏi dạng định nghĩa, câu có cấu trúc “chủ thể là ...” được ưu tiên hơn câu giới thiệu chỉ nhắc lại thuật ngữ. Câu dẫn “như sau:” được giữ khi nó đi cùng mệnh đề định nghĩa kế tiếp.
- Truy vấn toàn văn của hỏi đáp dùng các thuật ngữ nội dung theo phép OR có tiền tố, còn quyền tài liệu, active run và giới hạn truy xuất vẫn được kiểm tra trong SQL.

API `GET /documents/{id}/question-suggestions` tạo tối đa năm gợi ý từ các mệnh đề định nghĩa có trong chunk đang hoạt động. Mỗi gợi ý gồm `question`, `answer` và `citation`; khi index chưa sẵn sàng, API trả `status=not_ready` và danh sách rỗng. Gợi ý chỉ là dữ liệu dẫn đường, không tự gửi câu hỏi và không gọi LLM theo từng phím gõ.

Các quy tắc này là bộ lọc trích xuất có căn cứ, chưa phải bộ hiểu ngôn ngữ tổng quát. Câu hỏi suy luận, hình ảnh không có văn bản, OCR thiếu hoặc mệnh đề không đủ ngữ cảnh vẫn có thể trả `insufficient`.

## 5. Hành vi của các chức năng còn lại

### Tóm tắt theo mục

- Tóm tắt lấy các câu đại diện từ chunk đang hoạt động, nhóm theo heading/vị trí, hạn chế câu trùng và ghép thành một đoạn văn.
- Mỗi câu trong danh sách chi tiết vẫn giữ citation để người dùng kiểm tra nguồn; response đồng thời trả coverage.
- Kết quả được lưu trong `document_index_runs.summary` để dùng lại. Tóm tắt **không ghi đè** `documents.description`; giao diện hiển thị hai phần cùng nhau.
- Đây là tóm tắt trích xuất, không phải văn bản diễn giải mới được sinh bởi LLM.

### Gợi ý tag

- API so nội dung/heading đã lập chỉ mục với các tag hợp lệ trong đúng kho; tag đã gắn được loại khỏi danh sách gợi ý hiện có.
- Tag mới được đề xuất từ các heading phù hợp của tài liệu và kèm citation/ngữ cảnh khi có.
- Gợi ý chỉ giúp người dùng lựa chọn. Người có quyền chỉnh sửa phải chọn và lưu qua luồng tag hiện tại; xem hoặc bỏ qua gợi ý không tự ghi tag vào tài liệu.

### Tài liệu liên quan

- Hệ thống chọn heading có ý nghĩa từ tài liệu hiện tại rồi tra cứu toàn văn trên các tài liệu khác mà người dùng được phép xem.
- Tài liệu hiện tại, bản trùng checksum và tài liệu không còn hiệu lực bị loại; mỗi kết quả có đoạn nguồn ở tài liệu liên quan và citation của đoạn nguồn khởi phát.
- Tính năng này dựa trên nội dung/FTS và heading trong luồng hiện tại; không nên mô tả là một phép so sánh cosine thuần túy hoặc khẳng định mọi kết quả đều dùng vector.

### Thống kê chủ đề quan tâm

- `days` chỉ nhận `7` hoặc `30`. Dữ liệu gom theo môn học, khoa và tag, đồng thời phân biệt tài liệu cá nhân, lượt đọc, số tài liệu đã đọc và tài liệu mở từ kết quả tìm kiếm.
- Chỉ tổng hợp tài liệu và hoạt động trong phạm vi người dùng được phép xem. Đây là thống kê từ log hoạt động, không phải kết luận do AI tự suy ra.

## 6. Luồng sử dụng trong ứng dụng

### Từ tra cứu đến kiểm chứng nguồn

1. Người dùng mở trang tìm kiếm và nhập từ khóa hoặc mô tả nội dung cần tìm. Khi chọn chế độ kết hợp, hệ thống tìm cả khớp từ khóa lẫn nội dung có ý nghĩa gần với truy vấn.
2. Trang kết quả hiển thị tài liệu phù hợp, đoạn trích và badge phương thức khớp. Người dùng có thể nhận biết kết quả đến từ tiêu đề, nội dung toàn văn hay semantic match, sau đó mở tài liệu hoặc đoạn liên quan.
3. Trong chi tiết tài liệu, người dùng kiểm tra trạng thái index và coverage để biết nội dung đã sẵn sàng và đã được đọc đến mức nào.
4. Tại tab **Hỏi đáp cùng AI**, người dùng đặt câu hỏi cụ thể về tài liệu đang mở. Giao diện hiển thị trạng thái chờ trong lúc API tìm evidence.
5. Nếu có câu đủ căn cứ, câu trả lời và citation xuất hiện cùng nhau. Người dùng mở nguồn để kiểm tra câu gốc trong ngữ cảnh tài liệu. Nếu không đủ căn cứ, giao diện nói rõ thay vì suy đoán.
6. Người dùng có thể xem **Tóm tắt AI** trong tab **Mô tả**; thông tin coverage và thao tác xem nguồn giúp đối chiếu phần nội dung đã dùng.

### Khai thác gợi ý và hoạt động đọc

- Tại khu vực **Nhãn dán**, người dùng có quyền chỉnh sửa mở công cụ quản lý tag, xem gợi ý từ nội dung, chọn tag có sẵn hoặc dùng tên tag mới làm điểm bắt đầu. Thay đổi chỉ được ghi khi người dùng lưu.
- Tại tab **Hỏi đáp cùng AI**, danh sách **Tài liệu liên quan** giúp chuyển tiếp sang tài liệu khác có nội dung toàn văn tương ứng; citation cho biết đoạn nào tạo nên mối liên hệ.
- Tại trang thống kê, người dùng chọn khoảng 7 hoặc 30 ngày để xem chủ đề theo môn, khoa và tag cùng các chỉ số hoạt động đọc.

### Những gì người dùng không cần làm

- Không cần chờ tạo embedding trong lúc gõ từng truy vấn; embedding tài liệu được tạo trước bởi worker sau khi nội dung được đưa vào hàng đợi.
- Không cần tự chọn chunk. Hệ thống tìm các đoạn ứng viên và gắn thông tin nguồn để người dùng có thể kiểm chứng.
- Không phải chấp nhận mọi gợi ý. Tag, câu trả lời và tài liệu liên quan là hỗ trợ cho người dùng; gợi ý tag cần được xác nhận trước khi ghi.

## 7. Trạng thái, lỗi và giới hạn

| Tình huống | Hành vi |
|---|---|
| Index đang `pending`/`retry` hoặc chưa có active run | Hiển thị trạng thái đang xử lý/chưa sẵn sàng; chưa trả lời dựa trên nội dung chưa lập chỉ mục |
| Nội dung không có hoặc không đủ căn cứ | Hỏi đáp trả `insufficient`; không bịa câu trả lời |
| Embedding provider tạm lỗi khi tìm kiếm | Hybrid có thể trả fallback keyword và cho biết semantic không khả dụng |
| Worker/provider gặp lỗi khi lập chỉ mục | Run có thể chuyển `retry` hoặc `failed`; kiểm tra trạng thái, cấu hình provider và hướng dẫn vận hành trước khi retry |
| Tài liệu đổi checksum | Run cũ không còn là nguồn đang hoạt động; chỉ phục vụ nội dung đã được lập chỉ mục cho phiên bản hiện hành |
| Người dùng mất quyền đọc | API không trả nội dung, citation hay kết quả liên quan vượt quá quyền hiện tại |
| Tài liệu scan/OCR thiếu nội dung | Coverage có thể partial/empty; chất lượng tra cứu phụ thuộc nội dung đã được trích xuất |

Embedding phụ thuộc provider tương thích OpenAI và quota; worker cần được chạy riêng với API server. OCR/convert là đầu vào của lập chỉ mục, không phải phần trăm đảm bảo nhận diện đầy đủ. OCR chuyên biệt và hỏi đáp sinh văn bản nâng cao không thuộc luồng hiện tại.

Tài liệu nghiệm thu lịch sử có thể ghi trạng thái của môi trường tại ngày chạy; khi trình diễn hoặc xác nhận một môi trường cụ thể, kiểm tra trạng thái worker, provider và coverage tại chính môi trường đó. Không dùng kết quả test tự động để thay cho một lần nghiệm thu vận hành trực tiếp.

## 8. Tài liệu liên quan

- [Kiến trúc AI/vector và RAG căn bản](../03-kien-truc/ai-vector-va-rag-co-ban.md) — mô hình dữ liệu, vòng đời index và quyền.
- [Tìm kiếm toàn văn và tra cứu](./04-tim-kiem-va-tra-cuu.md) — keyword, hybrid, RRF và benchmark tìm kiếm.
- [Hướng dẫn vận hành AI/vector](../99-luu-tru/ke-hoach/AI-Vector/huong-dan-van-hanh-AI-vector.md) — cấu hình embedding, worker, retry và troubleshooting.
- [Kiểm thử AI/vector và kết quả nghiệm thu](../06-kiem-thu-va-han-che/kiem-thu-ai-vector-va-ket-qua-nghiem-thu.md) — phạm vi kiểm thử và các giới hạn vận hành đã ghi nhận.
- [Kế hoạch AI/vector chi tiết](../99-luu-tru/ke-hoach/AI-Vector/ke-hoach-AI-chi-tiet.md) — hồ sơ thiết kế sáu chức năng.
- [Backend tìm kiếm bằng chứng](../../backend/app/services/evidence_search.py) và [xử lý câu trích dẫn/tóm tắt](../../backend/app/services/evidence_text.py) — chi tiết hành vi hiện thực.
