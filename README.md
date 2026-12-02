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
- **Triển khai cục bộ:** định hướng Local Deployment / Offline-First, phù hợp cho việc cài đặt và trình diễn trong môi trường nội bộ.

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
| Khả năng vận hành độc lập | Có thể khởi chạy và trình diễn các chức năng khi không có kết nối Internet, theo cấu hình triển khai. |

---

<div align="center">

**Foundation Project**  
*Nền tảng quản lý và chia sẻ tri thức học thuật.*

</div>

## Truy cập ứng dụng

Bạn có thể truy cập phiên bản triển khai thử nghiệm tại liên kết bên dưới.

[**Thư viện số – Quản lý tài liệu**](https://macbook-pro-2.taile4a1e8.ts.net/library)

> **Lưu ý:** Ứng dụng được triển khai trên máy chủ cá nhân. Đường dẫn chỉ hoạt động khi máy chủ và các dịch vụ liên quan đang được khởi chạy; ứng dụng có thể không truy cập được khi máy chủ tắt.
