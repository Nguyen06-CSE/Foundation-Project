---
title: Tổng Quan Dự Án Thư Viện Số
sidebar_label: 📌 Tổng quan
sidebar_position: 1
---

# 📌 TỔNG QUAN DỰ ÁN THƯ VIỆN SỐ (FOUNDATION PROJECT)

Chào mừng bạn đến với phân hệ tài liệu tổng quan của **Foundation Project** — Nền tảng quản lý, lưu trữ và chia sẻ học liệu số phân tầng dành cho môi trường giáo dục đại học.

Phân hệ này cung cấp bức tranh toàn cảnh về dự án: từ bài toán thực tiễn cần giải quyết, mục tiêu kỹ thuật, ranh giới phạm vi sản phẩm cho đến hệ thống thuật ngữ chuẩn hóa được sử dụng xuyên suốt tài liệu và mã nguồn.

---

## 🗺️ Danh Mục Tài Liệu Trong Phân Hệ

| Tài liệu | Nội dung trọng tâm | Đối tượng tham chiếu |
| :--- | :--- | :--- |
| [**Bối Cảnh & Mục Tiêu Dự Án**](./boi-canh-va-muc-tieu.md) | Phân tích bài toán quản trị học liệu tại trường đại học, mục tiêu SMART và tiêu chí đánh giá thành công | Hội đồng chấm, Giảng viên, Nhóm phát triển |
| [**Phạm Vi Sản Phẩm & 3 Kho Lưu Trữ**](./pham-vi-san-pham.md) | Ranh giới 3 kho lưu trữ cốt lõi (Cá nhân, Nhóm, Học liệu), vai trò người dùng và ma trận phân quyền | Quản trị viên, QA, Hội đồng |
| [**Từ Điển Thuật Ngữ Kỹ Thuật**](./thuat-ngu.md) | Giải thích các khái niệm kỹ thuật Anh - Việt: FTS, GIN, Deduplication, SHA-256, RBAC, Soft Delete... | Lập trình viên mới, Độc giả tài liệu |

---

## 🎯 Điểm Nhấn Khác Biệt Của Đồ Án

1. **Mô hình 3 Kho Lưu Trữ Độc Lập**: Tách biệt rõ ràng giữa nhu cầu cá nhân (*Private*), cộng tác nhóm nghiên cứu (*Workspace*) và kho học liệu thẩm định toàn trường (*Community Library*).
2. **Khử Trùng Lặp Tệp Tin Nhị Phân (SHA-256 Deduplication)**: Tối ưu hóa dung lượng lưu trữ cục bộ bằng kỹ thuật lưu trữ đơn bản (Single Instance Storage).
3. **Bộ Máy Tìm Kiếm Toàn Văn Tích Hợp (PostgreSQL FTS & GIN Index)**: Tìm kiếm văn bản tiếng Việt không dấu hiệu năng cao mà không phát sinh chi phí vận hành cụm tìm kiếm độc lập.
4. **Localhost-First**: Phần lõi có thể cài đặt và chạy trên máy cá nhân; các chức năng semantic/AI có thể bật thêm provider embedding.

## 🧭 Lộ trình đọc để bảo vệ đồ án

1. Đọc bối cảnh, mục tiêu và phạm vi trong phân hệ này.
2. Dựng hệ thống theo [hướng dẫn local](../02-huong-dan-local/README.md).
3. Giải thích kiến trúc tại [03-kien-truc](../03-kien-truc/README.md), dữ liệu tại [04-co-so-du-lieu](../04-co-so-du-lieu/README.md).
4. Trình diễn nghiệp vụ trong [05-tinh-nang](../05-tinh-nang/README.md), đặc biệt phân hệ AI/vector số 10.
5. Kết luận bằng [06-kiem-thu-va-han-che](../06-kiem-thu-va-han-che/README.md), rồi mở bằng chứng gốc từ [99-luu-tru](../99-luu-tru/README.md).

## Đường đọc theo vai trò

- **Hội đồng/giảng viên:** bối cảnh → phạm vi 3 kho → [luồng tài liệu đi qua hệ thống](../07-co-che-cot-loi/README.md) → tính năng → QA.
- **Lập trình viên mới:** phạm vi → [cài đặt local](../02-huong-dan-local/README.md) → kiến trúc → API và CSDL.
- **QA/nghiệm thu:** phạm vi quyền → tính năng cần kiểm → [kịch bản kiểm thử](../06-kiem-thu-va-han-che/kich-ban-kiem-thu.md) → bằng chứng trong archive.

Phân hệ này là nội dung định hướng hiện hành. Các quyết định, kế hoạch hoặc báo cáo cũ được đánh dấu và tập trung tại [kho lưu trữ](../99-luu-tru/README.md).
