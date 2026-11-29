# Document insights UI feedback

Đã cập nhật DocumentDetail insights:

- Related phân biệt lỗi, loading, chưa lập chỉ mục và empty; empty không bịa chủ đề.
- Khu vực gợi ý tag luôn hiển thị khi mở trình sửa tag, giữ hai nhóm existing/new và không tự ghi dữ liệu.
- Q&A tiếp tục hiển thị lỗi, trạng thái not-ready và citation; summary dùng coverage backend thật, không giả phần trăm.
- Khi summary đang chạy, timer client hiển thị thời gian chờ thực tế; sau 15 giây cảnh báo chậm, không suy diễn worker còn sống hay giả tiến độ phần trăm.
- Tag suggestion error được hiển thị riêng trong vùng suggestions, kèm hướng dẫn retry bằng cách mở lại editor; empty không còn che mất lỗi.

Kiểm tra: `npm run build` tại `frontend/digital-library` thành công (chỉ còn cảnh báo chunk lớn/Vite config hiện hữu).
