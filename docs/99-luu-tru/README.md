# Kho lưu trữ hồ sơ phát triển và nghiệm thu

Thư mục này lưu các tài liệu phát sinh trong quá trình phát triển Foundation Project. Đây là **kho hồ sơ**, không phải nơi đọc chính. Nội dung đã được tổng hợp và liên kết từ `docs/01` đến `docs/06`.

> **Quy tắc ưu tiên:** đọc các phân hệ đánh số và `api/`, `requirements/` trước. Chỉ mở archive khi cần truy nguyên bằng chứng, lịch sử quyết định hoặc tái hiện một phase cụ thể.

> [!NOTE]
> **Về Cloudflare R2:** Mọi tài liệu trong kho hồ sơ nhắc tới Cloudflare R2/S3/MinIO đều nhằm **minh hoạ cho phương án triển khai thực tế sau này với một server lưu trữ backup** (object storage tương thích S3), không phải cấu hình đang chạy. Hiện tại hệ thống lưu trữ tệp 100% local (`STORAGE_BACKEND=local`, không cấu hình `MINIO_*`).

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

## Lối tra cứu hồ sơ

- Cần lịch sử triển khai: bắt đầu tại [`deployment-cu/README.md`](./deployment-cu/README.md), sau đó quay lại [hướng dẫn local hiện hành](../02-huong-dan-local/README.md).
- Cần bằng chứng kiểm thử: xem [`test-case/README.md`](./test-case/README.md) và báo cáo phase liên quan.
- Cần lịch sử AI/vector: xem kế hoạch trong `ke-hoach/AI-Vector/`, rồi đối chiếu [baseline hiện hành](../06-kiem-thu-va-han-che/ai-baseline.md).
