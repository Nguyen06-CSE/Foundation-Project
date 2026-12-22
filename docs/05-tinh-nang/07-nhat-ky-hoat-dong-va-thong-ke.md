---
title: Phân Hệ 07 — Nhật Ký Hoạt Động & Thống Kê Điểm Xu Hướng
sidebar_label: 07. Nhật Ký & Thống Kê
sidebar_position: 9
---

# Nhật ký hoạt động và sắp xếp trong kho cá nhân

Trong **Kho cá nhân → Sắp xếp**, chọn **lượt xem** để đưa tài liệu có tổng số lần xem cao nhất lên đầu, hoặc **xu hướng** để ưu tiên tài liệu thu hút nhiều tương tác so với tuổi của nó. Danh sách mặc định dùng xu hướng. Việc sắp xếp áp dụng cho toàn bộ kết quả đã lọc trước khi lấy từng trang.

| Kiểu sắp xếp | Giá trị dùng để so sánh | Khi bằng nhau |
|---|---|---|
| Lượt xem (`views`) | `document_stats.view_count` giảm dần | Tài liệu mới hơn, sau đó ID lớn hơn |
| Xu hướng (`trending`) | `document_stats.trending_score` giảm dần | ID lớn hơn |

Thẻ tài liệu ưu tiên hiển thị số lần **chính người dùng** đã xem (`personal_view_count`). Vì dropdown sắp theo tổng lượt xem của bản ghi, số trên các thẻ có thể không giảm đều theo thứ tự hiển thị.

## Từ sự kiện đến điểm xu hướng

1. Backend ghi sự kiện vào `download_logs`. Nếu luồng có chống trùng, PostgreSQL từ chối các khoảng giao nhau cho cùng người, tài liệu và hành động.
2. Trigger `trg_document_activity` cộng bộ đếm cho các dòng vừa chèn. Điểm tức thời tăng 1 khi xem, 3 khi tải, 5 khi lưu và 2 với sự kiện khác.
3. Mỗi giờ scheduler gọi hàm PostgreSQL `refresh_document_stats()`. Hàm chọn tài liệu có hoạt động mới hơn 48 giờ rồi đếm trên toàn bộ lịch sử. Chia sẻ gồm cả đóng góp. Tổng trọng số là `xem + 2 × tải + 3 × lưu + 2 × chia sẻ`. Điểm bằng tổng nhân hệ số gần đây rồi chia cho `(tuổi_giờ + 2)^1,5`. Hệ số là 1,5 nếu hoạt động cuối mới hơn 24 giờ, còn lại là 1.

Xem [ví dụ tính tay và hướng dẫn kiểm tra](../04-co-so-du-lieu/thong-ke-va-tuong-tac.md).

## Chủ đề quan tâm

`GET /stats/me?days=7|30` hỗ trợ chủ đề quan tâm và tracking `from_search`. Chi tiết [tài liệu AI](./10-tra-cuu-ho-tro-AI-va-goi-y-noi-dung.md).
