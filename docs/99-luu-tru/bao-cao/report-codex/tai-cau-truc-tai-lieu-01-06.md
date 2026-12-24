# Báo cáo tái cấu trúc tài liệu 01–06 và 99-lưu-trữ

## 1. Mục tiêu

Tập hợp các tài liệu ý tưởng, kế hoạch, triển khai, lỗi, kiểm thử và nghiệm thu của chức năng AI/vector thành một hệ thống dễ tra cứu, có thể mở đúng bằng chứng khi bảo vệ đồ án.

## 2. Vấn đề trước khi tái cấu trúc

- Hồ sơ AI/vector nằm rải ở `ke-hoach`, nhiều báo cáo Phase, test-case và tài liệu cũ.
- Chưa có chỉ mục trung tâm cho báo cáo và bằng chứng.
- Một số tài liệu dùng tuyên bố “100% offline” trong khi semantic search phụ thuộc provider embedding.
- Hướng dẫn worker bị lặp và chưa nhấn mạnh worker là tiến trình riêng.
- Một số báo cáo test chưa phân biệt unit/service test với nghiệm thu vận hành trên DB/provider thật.

## 3. Cấu trúc sau tái cấu trúc

### 3.1. Sáu phân hệ chính

1. `docs/01-tong-quan`: bài toán, mục tiêu, phạm vi và lộ trình đọc để bảo vệ.
2. `docs/02-huong-dan-local`: cài đặt, cấu hình, khởi động API, frontend và index worker.
3. `docs/03-kien-truc`: kiến trúc tổng thể, backend/frontend, lưu trữ, bảo mật và AI/vector.
4. `docs/04-co-so-du-lieu`: ERD, từ điển dữ liệu, migration và PostgreSQL chuyên sâu.
5. `docs/05-tinh-nang`: đặc tả nghiệp vụ; AI/vector là phân hệ số 10.
6. `docs/06-kiem-thu-va-han-che`: chiến lược test, kết quả, giới hạn và cách trích dẫn bằng chứng.

### 3.2. Kho hồ sơ 99

- `99-luu-tru/README.md`: quy tắc và bản đồ kho.
- `99-luu-tru/ke-hoach/AI-Vector/README.md`: thứ tự đọc kế hoạch.
- `99-luu-tru/bao-cao/README.md`: bản đồ báo cáo Phase và review.
- `99-luu-tru/test-case/README.md`: bản đồ fixture, kịch bản, log và ảnh.
- Các báo cáo nguyên bản, artifact, ảnh và tài liệu legacy được giữ nguyên để truy nguyên.

## 4. Nguyên tắc nguồn chuẩn

Mã nguồn/migration là nguồn chuẩn cho hành vi và schema. `docs/01–06` là tài liệu đọc chính. `docs/99-luu-tru` là hồ sơ lịch sử và bằng chứng, không dùng báo cáo cũ để phủ định kết quả mới nếu thiếu thời điểm/môi trường.

## 5. Kết quả tự đánh giá

- Có đường đọc từ bối cảnh → vận hành → kiến trúc → CSDL → tính năng → kiểm thử.
- Có thể truy từ chức năng AI đến kế hoạch Phase, báo cáo, test-case và ảnh/log.
- Đã loại bỏ tuyên bố “offline tuyệt đối” ở phần tổng quan vận hành; ghi rõ embedding cần provider khi bật semantic/AI.
- Đã ghi rõ worker chạy riêng, quota provider, trạng thái retry và giới hạn tài liệu thiếu file.
- Không xóa báo cáo gốc và không thay đổi bằng chứng; chỉ bổ sung chỉ mục, liên kết và bản tổng hợp.

## 6. Việc còn lại khi đóng gói bảo vệ

Trước khi nộp, cập nhật ngày/commit/môi trường trong báo cáo nghiệm thu cuối, chọn một bộ ảnh trình diễn đại diện và loại bỏ hoặc redact mọi secret còn sót trong hồ sơ legacy.
