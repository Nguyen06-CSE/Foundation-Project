# Kế hoạch giao AI: tóm tắt Markdown và tiến độ xử lý AI

Ngày lập: 03/12/2026. Trạng thái: **đã thực hiện**; báo cáo kết quả tại `bao-cao-ui-tom-tat-markdown-va-tien-do-ai.md`. Phần kiểm chứng bằng trình duyệt thật vẫn chưa chạy (xem §11).

## 1. Nhiệm vụ

Làm việc trong `/Users/caotiendattx/Developer/Foundation-Project`. Hoàn thiện tóm tắt Markdown và tiến độ xử lý tài liệu trên DocumentCard/DocumentDetail, đồng bộ với thiết kế hiện tại. Giữ vị trí hỏi đáp và nút tóm tắt; tóm tắt nằm trong tab Mô tả. Phạm vi gồm backend tối thiểu cần thiết, frontend, test và báo cáo.

## 2. Luật bắt buộc

1. Đọc `AGENTS.md` áp dụng cho từng thư mục trước khi sửa. Frontend cần đọc `frontend/AGENTS.md` và các tài liệu thiết kế được chỉ định, gồm `frontend/docs/design/DESIGN_SYSTEM.md`, `COMPONENTS.md`, `SCREENS.md` nếu còn ở các đường dẫn này.
2. Dùng skill **ponytail** khi viết/sửa/review code và **graphify** để lần luồng. Đọc SKILL.md; tìm lại đường dẫn nếu skill đã di chuyển. Ghi rõ cách dùng trong báo cáo. Nếu công cụ không chạy, ghi lỗi và phương án đối chiếu mã nguồn; không tuyên bố đã chạy.
3. Tái sử dụng tối đa component, renderer Markdown, service, hook, schema, status helper và design token hiện có. Không thêm thư viện chỉ để làm việc đã có công cụ tương đương.
4. Sửa API hiện có; không tạo endpoint song song chỉ để tránh sửa contract. Không phân tích chuỗi log/emoji làm nguồn trạng thái UI.
5. Không bịa phần trăm, ETA, heartbeat hoặc trạng thái đang chạy. Không dùng coverage trang/mục làm phần trăm embedding.
6. Không thay thuật toán Q&A, related, tag hoặc quota ngoài nhu cầu của task. Không thay đổi mô tả gốc của người dùng, quyền truy cập hay cơ chế publish nguyên tử.
7. Không gọi provider thật hàng loạt, không chạy migration/backfill trên Neon. Test DB dùng DB disposable được xác nhận. Không xóa dữ liệu người dùng, không đọc/in secret. Không tự commit/push.
8. Kiểm tra worktree trước khi sửa; giữ nguyên thay đổi có sẵn. Tại lúc lập kế hoạch, `backend/app/services/embedding_rate_limit.py` và `backend/tests/test_embedding_rate_limit.py` đang có thay đổi chưa commit; không nhận chúng là công việc của mình.
9. Kết thúc phải liệt kê từng file đã sửa/thêm, mục đích, số dòng thêm/xóa, lệnh test và kết quả thực tế. Không báo hoàn thành khi mới build được mà luồng dữ liệu chưa nối đủ.

## 3. Hiện trạng để bắt đầu rà soát

Đây là các điểm đã được đọc sơ bộ, cần xác nhận lại trên checkout lúc thực hiện:

- `backend/app/routers/document_insights.py`: API index-status hiện trả status/coverage.
- `backend/app/services/evidence_search.py`: `run_info()` hiện ánh xạ processing về pending; cần giữ tương thích khi mở rộng.
- `backend/app/services/document_query_service.py`: danh sách trả index_status; cần truyền tiến độ theo batch query, tránh N+1.
- `backend/app/services/index_worker.py`: đã có lease, heartbeat, attempts, quota metadata và log batch; log không đồng nghĩa dữ liệu đã được API cung cấp.
- `frontend/digital-library/src/components/shared/documents/DocumentCard/ProcessingProgress.tsx`: trạng thái còn chung chung.
- `DocumentDetail/hooks/useDocumentInsights.ts`: polling chủ yếu theo pending/retry.
- `DocumentDetail/tabs/AiSummarySection.tsx`: cần rà luồng summary tài liệu, không nhầm với dashboard summary.
- `DocumentDetail/viewers/MarkdownViewer.tsx`: có react-markdown/remark-gfm; kiểm tra khả năng dùng lại trước khi tạo renderer mới.

## 4. Đợt A — Chốt hợp đồng và bản đồ thay đổi

Đọc xuyên suốt worker → DB → query/schema → API → service/type → mapper → card/detail. Với summary, đọc API summary tài liệu, cache theo run, hàm chọn câu và renderer. Ghi baseline git trước khi sửa; lập danh sách file và test liên quan.

Mở rộng phản hồi hiện có bằng đối tượng `processing` (tên cuối cùng có thể theo quy ước repo), giữ các field cũ cho client hiện hữu:

| Trường đề xuất | Ý nghĩa |
|---|---|
| run_id | Lần xử lý hiện tại |
| state | queued, running, waiting, failed, ready, empty |
| stage | collecting, embedding, publishing hoặc null khi chưa biết |
| chunks_total / vectors_stored | Tổng đoạn cần vector và số đã lưu bền vững của đúng run/model |
| batch_current / batches_total | Chỉ cung cấp khi xác định chính xác; nếu không thì null |
| reason_code | local_quota, provider_quota, transient_error, missing_source, invalid_config, rejected_request, input_limit, publish_conflict, retry_exhausted, unexpected_error… |
| retry_at / server_time | Mốc đếm ngược theo server, không tự tính lịch retry mới trên client |
| heartbeat_at / last_progress_at | Phân biệt worker còn giữ lease và lần có tiến triển gần nhất |
| can_retry | Khả năng thử lại theo trạng thái và quyền hiện tại |

Tách trạng thái run đang xử lý với bộ active đang phục vụ nếu reindex. Không chọn active cũ rồi che mất tiến độ run mới. Khi chưa có run/worker thiếu cấu hình, không suy diễn từ sự vắng mặt heartbeat rằng provider lỗi.

Chỉ thêm cột sau khi chứng minh không suy ra được từ dữ liệu hiện có. Ưu tiên tổng hợp số đoạn/vector bằng truy vấn nhóm; kiểm tra chi phí trên trang danh sách. Nếu thêm cột, có migration, cập nhật dictionary và test.

## 5. Đợt B — Tóm tắt có cấu trúc Markdown

### Nội dung

- Không nối tất cả câu thành một đoạn lớn. Dùng cấu trúc mục và danh sách ý; giữ câu gốc, thứ tự và citation.
- Bỏ frontmatter và dòng phân cách bảng khỏi ứng viên tóm tắt. Không tùy tiện xóa dấu Markdown có ý nghĩa trong nội dung/code.
- Không biến dòng bảng rời thành bảng sai. Khi không đủ cấu trúc, hiển thị ý trích dẫn có nguồn hoặc dẫn tới bảng gốc.
- Không thêm LLM sinh văn bản. Không tự thêm ý hoặc viết lại làm thay đổi phủ định/điều kiện.
- Ưu tiên render cấu trúc `items` và heading hiện có; nếu thêm `markdown`, giữ field cũ và citation mapping. Xử lý cache summary cũ để không phải re-embedding toàn kho chỉ vì đổi định dạng.

### Giao diện

- Trong tab Mô tả: tiêu đề Tóm tắt AI, nút Sao chép Markdown, mục/ý chính, nguồn từng ý và coverage riêng.
- Mặc định tối đa khoảng 6–8 ý, có Xem thêm/Thu gọn. Không cắt dở Markdown bằng substring.
- Tái sử dụng renderer hiện tại, style typography theo ứng dụng. Không bật raw HTML không an toàn; liên kết an toàn; bảng/code cuộn trong khung, không làm tràn trang.
- Trích dẫn cạnh ý mở đúng document/run/chunk; có thông báo nguồn cũ khi reindex.
- Loading dùng thời gian chờ thật của request, không reset sai khi đổi tab; dọn timer khi đổi tài liệu/unmount. Chậm không đồng nghĩa backend vẫn chạy.
- Giữ bản tóm tắt trước khi tải lại nếu có; lỗi tải lại không xóa kết quả cũ. Chống ghi kết quả request của tài liệu trước vào tài liệu đang mở.

Qua đợt khi fixture frontmatter/bảng/code/tiếng Việt/phủ định hiển thị rõ và mọi citation mở đúng nguồn.

## 6. Đợt C — Tiến độ bền vững ở backend

- Ghi hoặc suy ra stage/counter theo run hiện hành; chỉ tăng vectors_stored sau commit thành công.
- `stored` là sự kiện batch thành công; không biến thành trạng thái tài liệu hoàn tất.
- 100% vector chưa bằng ready: chỉ ready sau publish thành công. Publish retry phải giữ vector đã lưu.
- Quota nội bộ khác quota provider: reason_code riêng, cùng state waiting, retry_at lấy từ lịch thực tế.
- Phân loại lỗi thiếu nguồn, đọc storage, cấu hình, API từ chối, đầu vào vượt giới hạn, lỗi tạm thời, hết lượt và publish conflict. Không đưa raw exception/key/nội dung tài liệu vào response.
- Worker mất lease: tiến trình cũ không được cập nhật tiến độ của lease mới. Không hiện “đã chuyển worker” nếu chỉ biết heartbeat cũ.
- Bổ sung test transaction/lease/run mới, count đúng và quyền API trạng thái/retry. Test phải gọi code thật hoặc route/service thật, không chỉ assert một bản SQL chép lại trong test.

## 7. Đợt D — Card, detail và cập nhật trạng thái

### DocumentCard

Một dòng trạng thái + thanh mỏng + Chi tiết. Dùng icon, chữ và màu; không chỉ dựa vào màu.

| Trạng thái | Nội dung đề xuất | Hiển thị |
|---|---|---|
| queued | Đang chờ xử lý | Trung tính, không nói worker đã chạy |
| collecting | Đang đọc nội dung tài liệu | Indeterminate |
| embedding | Đang tạo nguồn tìm kiếm · 24/77 đoạn | Tiến độ vector thật |
| local_quota | Đang chờ lượt xử lý · thử lại sau 58 giây | Vàng, giữ tiến độ |
| provider_quota | Dịch vụ AI đang giới hạn lượt dùng · tự thử lại sau 58 giây | Vàng |
| transient_error | Kết nối gián đoạn · sẽ tự thử lại | Vàng |
| publishing | Đang hoàn tất chỉ mục | Không hiện ready dù vector đủ |
| ready | Sẵn sàng tìm kiếm và hỏi đáp | Badge xanh gọn |
| failed | Không thể xử lý · Xem chi tiết | Đỏ |
| empty | Chưa nhận diện được nội dung | Trung tính, hướng dẫn phù hợp |

Progress = vectors_stored/chunks_total của cùng run/model, chỉ khi total > 0. Ghi nhãn “Tiến độ tạo vector”; không biểu diễn phần trăm toàn pipeline. Tiến độ reset khi có run mới phải thể hiện đang xử lý lại.

### DocumentDetail

Thay phần Chỉ mục nội dung bằng panel thu gọn: Nhận diện nội dung → Tạo nguồn tìm kiếm → Hoàn tất chỉ mục. Chỉ đánh dấu bước đã hoàn thành khi có dữ liệu xác nhận. Coverage “Đã đọc 5/40 trang” tách khỏi tiến độ vector.

Mở Chi tiết xử lý để xem batch, số vector, token ước tính nếu có, thời gian cập nhật và lý do chờ. Phiên bản đầu không cần lưu cả lịch sử log; không dựng timeline quá khứ từ snapshot hiện tại.

### Polling và hành động

- Card dùng dữ liệu API danh sách, rà mọi mapper cá nhân/nhóm/shared/bundle; không một request mỗi card.
- Poll khi có công việc đang chờ/chạy, giảm tần suất khi waiting; pause khi tab ẩn; dừng khi terminal. Tái sử dụng query cache và interval hiện có, tránh subscription trùng.
- Detail dùng index-status hiện có. Đếm ngược phía client dựa trên server_time/retry_at; hết giờ chuyển “Đã đến lượt thử lại, đang chờ worker”.
- Mất mạng: giữ snapshot cuối, báo chưa cập nhật được. Heartbeat quá hạn: thông báo thiếu cập nhật, không tự kết luận failed hoặc tự retry.
- Thử lại gọi endpoint retry hiện có; disabled khi gửi; backend vẫn kiểm tra quyền. Quota waiting không có nút bấm liên tục để né lịch chờ.
- aria-live chỉ thông báo thay đổi stage/lỗi, không đọc countdown mỗi giây; hỗ trợ bàn phím, reduced motion, mobile.

## 8. Đợt E — Kiểm thử và nghiệm thu

| Ca | Kết quả cần đạt |
|---|---|
| Markdown có frontmatter/bảng/code | Không lẫn YAML hoặc ký hiệu bảng thành đoạn văn khổng lồ |
| Tóm tắt dài và dấu tiếng Việt | Mục/bullet rõ, Xem thêm đúng, copy giữ Markdown |
| Nội dung có điều kiện/phủ định | Không đổi ý nghĩa, citation đúng |
| Nhiều batch | Counter tăng sau lưu; không báo ready trước publish |
| 5/40 trang đã đọc | Coverage và vector progress không đánh đồng |
| Local quota / provider 429 | Hai thông báo khác nhau, countdown đúng server |
| Timeout / hết lượt / thiếu file | Phân loại đúng, có hành động phù hợp |
| Worker chết / mất lease | Không spinner khẳng định còn xử lý vô hạn; lease cũ không ghi đè |
| Reload / đổi tab / đổi document | Phục hồi trạng thái, không timer/request rò rỉ |
| Publish lỗi sau lưu vector | Không mất counter/vector, chưa ready |
| Reindex có active cũ | Hiển thị run mới và khả năng dùng bộ cũ rõ ràng |
| Thu hồi quyền nhóm | Không xem tiến độ/nguồn trái quyền hoặc retry trái phép |
| Danh sách nhiều card | Request theo trang, không N+1; không tải body/chunk về card |
| Mobile / bàn phím | Không tràn khung, thao tác và trạng thái đọc được |

Chạy focused tests tương ứng thay đổi; `npm run build` trong `frontend/digital-library`; test trình duyệt trên dữ liệu local có kiểm soát. Mock quota/timeout để kiểm thử UI thay vì cố tiêu hao quota thật. Ghi rõ ca nào là unit, integration, browser mock hoặc browser backend thật. Test chưa chạy phải ghi chưa chạy.

## 9. Báo cáo bắt buộc

Viết báo cáo cuối vào:

`/Users/caotiendattx/Developer/Foundation-Project/docs/99-luu-tru/bao-cao/bao-cao-ui-tom-tat-markdown-va-tien-do-ai.md`

Lưu ảnh/log đã che dữ liệu nhạy cảm trong thư mục cùng cấp `minh-chung-ui-tom-tat-markdown-va-tien-do-ai/`.

Báo cáo gồm:

1. Yêu cầu, hiện trạng và nguyên nhân.
2. Giải pháp thực hiện và các thành phần tái sử dụng; cách dùng ponytail/graphify.
3. Contract trước/sau, schema/migration nếu có, cách giữ tương thích.
4. Bảng **file | sửa/thêm | mục đích | số dòng thêm | số dòng xóa**. Dùng diff so với snapshot đầu task, không gom thay đổi người khác; tính cả file mới. Ghi tổng số file/dòng. Nếu không tách được thay đổi chồng lấn, ghi rõ thay vì ước lượng.
5. Kiểm thử: lệnh, môi trường, kết quả, thời điểm, ảnh/log và lỗi còn lại.
6. Ma trận từng yêu cầu: đạt/chưa đạt/chưa kiểm chứng, dẫn chứng tương ứng.
7. Tự đánh giá hiệu quả: khả năng đọc tóm tắt, độ chính xác tiến độ, số request, truy vấn DB; chỉ đưa số đo đã đo thật.
8. Hướng dẫn test lại và giới hạn còn tồn tại.

Phản hồi cuối phải dẫn link báo cáo, tóm tắt file/số dòng/test, và điểm chưa hoàn tất. Không chỉ nói “đã xong”.

## 10. Tài liệu tham khảo UX

- https://atlassian.design/components/progress-bar/usage
- https://m2.material.io/components/progress-indicators

Áp dụng nguyên tắc tiến độ xác định khi đo được, nhãn cụ thể và trạng thái kết thúc rõ ràng; dùng thiết kế/token hiện có của dự án.

## 11. Trạng thái sau thực hiện

Đã hoàn thành và kiểm chứng ở mức code/test:

- Migration `b7d8e9f0a1b2` (cột `progress_at`) đã áp lên DB local và DB disposable; 3 endpoint smoke trả 200.
- Chọn run dùng chung `CURRENT_RUN_ORDER`: run đang mở thắng, sau đó run mới nhất — reindex `failed` không còn bị run `ready` cũ che.
- `ProcessingOut` có kiểu; list, detail và `/shares/received` đều trả `processing`.
- Tóm tắt lọc frontmatter/bảng/code, kể cả bảng không có pipe ngoài; fallback chỉ trả câu dẫn nguồn.
- Card cá nhân/nhóm/bundle/shared và detail đều có bề mặt tiến độ; sửa `aria-live`/countdown, giữ snapshot khi refetch lỗi, timer tóm tắt không reset khi đổi tab, chặn `//evil.com`.
- Backend: 251 passed, 2 failed do seed, 13 skipped; focused 20 passed. Frontend build 833ms; 28 assertion logic pass.

Chưa hoàn tất: kiểm chứng bằng trình duyệt thật (ảnh chụp, screen reader, polling khi ẩn tab) — lý do và kịch bản ở báo cáo §9–§10. Cache tóm tắt cũ có thể còn dòng thô tới khi tạo lại cache.
