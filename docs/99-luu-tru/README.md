# Kho lưu trữ hồ sơ phát triển và nghiệm thu

Thư mục này lưu các tài liệu phát sinh trong quá trình phát triển Foundation Project. Đây là **kho hồ sơ**, không phải nơi đọc chính. Nội dung đã được tổng hợp và liên kết từ `docs/01` đến `docs/06`.

## Cấu trúc hồ sơ

| Nhóm | Nội dung |
|---|---|
| `ke-hoach/` | Ý tưởng, yêu cầu, kế hoạch Phase và quyết định phạm vi |
| `bao-cao/` | Báo cáo thực hiện, review, lỗi, nghiệm thu và bàn giao |
| `test-case/` | Fixture, kịch bản thao tác, log và ảnh chụp |
| `minh-chung-tai-nguyen-su-dung/` | SQL, log và bằng chứng bổ sung |
| `deployment-cu/` | Tài liệu triển khai lịch sử; ưu tiên `docs/02` hiện hành |
| `tai-lieu-du-an-cu/`, `tai-lieu-ky-thuat-cu/` | Tài liệu legacy, chỉ dùng để đối chiếu |

## Hồ sơ AI/vector

- Ý tưởng: [`ke-hoach/AI-Vector/ke-hoach-trien-khai-AI.md`](./ke-hoach/AI-Vector/ke-hoach-trien-khai-AI.md)
- Kế hoạch Phase: [`ke-hoach/AI-Vector/ke-hoach-AI-chi-tiet.md`](./ke-hoach/AI-Vector/ke-hoach-AI-chi-tiet.md)
- Vận hành: [`ke-hoach/AI-Vector/huong-dan-van-hanh-AI-vector.md`](./ke-hoach/AI-Vector/huong-dan-van-hanh-AI-vector.md)
- [Báo cáo cải thiện RAG và gợi ý câu hỏi](./bao-cao/report-codex/bao-cao-cai-thien-rag-va-goi-y-cau-hoi.md)
- Kiểm thử trình duyệt: [`test-case/bao-cao-test-thu-cong-phase-06A-sv-an/report.md`](./test-case/bao-cao-test-thu-cong-phase-06A-sv-an/report.md)
- Xác minh PostgreSQL local: [`test-case/phase-06A-06B-local-db-verification.md`](./test-case/phase-06A-06B-local-db-verification.md)

## Quy ước bằng chứng

Mỗi báo cáo cần ghi thời điểm, môi trường, phiên bản, lệnh chạy, kết quả thực tế, tệp bằng chứng và giới hạn. Không dùng “PASS toàn hệ thống” nếu mới chỉ chạy unit/service test.
