# Kiểm thử AI/vector và kết quả nghiệm thu

> Đây là bản tổng hợp để bảo vệ đồ án. Log, ảnh và báo cáo nguyên bản nằm trong `docs/99-luu-tru`.

## 1. Chiến lược và phạm vi

Fixture/evaluation nằm tại `backend/tests/evaluation/`. Regression trước nghiệm thu chọn 91 test từ indexing, insights, embedding, hybrid, Phase 4/5, preview và documents. Sau các thay đổi trạng thái/UI, bộ kiểm thử trọng tâm đạt `54 passed, 12 warnings`; frontend TypeScript và production build thành công.

Các con số trên là kiểm thử mã nguồn, không đồng nghĩa nghiệm thu trình duyệt toàn hệ thống.

## 2. Ma trận kết quả

| Hạng mục | Kỳ vọng | Kết quả/bằng chứng |
|---|---|---|
| Indexing/worker | Một run active ở trạng thái `ready` | Có bằng chứng local cho tài liệu mẫu; cần worker chạy liên tục khi test upload |
| Semantic/QA/summary | Có căn cứ và citation | Đã có fixture/unit/service test |
| Quyền | Owner/editor đọc được, reader/revoked bị lọc | Có handler/contract test; ma trận live cần ghi rõ môi trường |
| Benchmark | hit@5, p50, p95 | Có artifact cho các lần chạy; benchmark rộng ngoài fixture còn giới hạn |
| Giao diện | loading/error/empty rõ ràng | Build thành công; cần kiểm tra trình duyệt với worker thật |

## 3. Kết quả vận hành và giới hạn thực tế

Embedding provider trả vector đúng chiều khi gọi thử đơn lẻ. Quota Gemini Free Tier có thể trả `429`, khiến run ở `retry`; worker phải chạy riêng và tôn trọng thời gian chờ provider. Một số tài liệu cũ lỗi `OSError` do thiếu file nguồn trong storage. Đây là giới hạn môi trường/dữ liệu, không nên ghi là lỗi thuật toán RAG.

Runner local `backend/tests/evaluation/run_local_phase6_acceptance.py` từng xác nhận tài liệu mẫu `#1085` ở trạng thái `ready`, một active run, 9 chunks/9 embeddings và coverage đầy đủ. Search keyword/unaccent/hybrid, Q&A answered/insufficient, summary và stats 7/30 đã chạy service-level. Tag/related không có kết quả trong fixture đó; permission matrix thật, upload integration và benchmark relevance rộng vẫn cần tách riêng.

Relevance clarification: query container đúng với fixture `#1085` vì tài liệu chứa câu Docker; không dùng ca này để khẳng định chất lượng semantic trên toàn kho.

## 4. Cách trích dẫn bằng chứng

Đọc [chỉ mục test-case](../99-luu-tru/test-case/README.md), mở kịch bản, ghi môi trường/lệnh chạy, sau đó đối chiếu ảnh/log trong thư mục báo cáo. Không gọi PASS vận hành nếu chưa có DB, provider, worker và thời điểm chạy được ghi lại.
