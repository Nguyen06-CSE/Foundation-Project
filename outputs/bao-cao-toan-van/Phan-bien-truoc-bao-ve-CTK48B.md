# Phản biện trước bảo vệ · CTK48B

## Mở đầu

Ví dụ viết lại nên dùng ngay khi trình bày kết quả. Trong phép thử xóa, hệ thống xóa năm bản ghi lịch sử trước khi xóa tài liệu. Một bản ghi khác vẫn tham chiếu đến tài liệu nên PostgreSQL từ chối lệnh xóa. Khi giao dịch bị hủy, tài liệu và cả năm bản ghi lịch sử đều còn nguyên. Với thống kê, trước đây ứng dụng gửi 601 lệnh SQL để tính lại 100 tài liệu có hoạt động. Xử lý cả lô trong một lần gọi làm thời gian trung vị giảm từ 218,611 ms xuống 8,277 ms, nhanh khoảng 26,4 lần trong phép thử này. Đối chứng một câu SQL gửi trực tiếp cùng lô là 8,227 ms, nên không quy toàn bộ cải thiện cho hàm SQL. Bối cảnh đo là 500 tài liệu và 50.000 sự kiện giả lập, cần giữ nguyên khi dẫn Bảng 2 và mục 3.27.1.

Đã rà toàn bộ trang vật lý 1 đến 32 của DOCX và PDF, lấy số trang in trên báo cáo làm mốc đối chiếu, trong đó trang 15 là Tóm tắt. Việc rà soát tập trung vào độ chính xác của thuật ngữ, sự khớp giữa nội dung và bảng biểu, phạm vi chức năng đã làm, bằng chứng kiểm thử và các tham chiếu sang chương sau. Tôi không chạy lại thí nghiệm nên các nhận xét về số đo chỉ yêu cầu làm rõ cách đo, dữ liệu và bằng chứng hiện có.

Các ưu tiên cần sửa trước khi nộp gồm

- Trang 15 và trang 82 đến 84. Bỏ cách viết coi yêu thích là chức năng đã có. Ở ca xóa lỗi, gọi đây là bản ghi tham chiếu dùng để tạo lỗi khóa ngoại. Tách rõ năm bản ghi lịch sử bị xóa trong giao dịch trước khi hủy với bản ghi tham chiếu gây lỗi. Câu kết luận nên nói ROLLBACK giữ lại năm bản ghi lịch sử như trước giao dịch, không nói hệ thống tự phục hồi theo nghĩa sao lưu. Ca xóa thành công giữ bản độc lập được dẫn riêng ở mục 3.27.1 trang 84, nơi đường dẫn cá nhân vẫn mở được sau khi bản nhóm bị xóa.
- Trang 16 đến 17. Định nghĩa riêng nguồn, quyền, bản lưu và phiên bản. Thêm ví dụ trưởng nhóm có nhiều lần sửa trước khi nộp bài nhưng không gán chức năng quản lý phiên bản cho mọi bản lưu. Với ví dụ nút lá, chỉ nói tìm theo thuật ngữ và xem đoạn, không hứa hệ thống hiểu ngữ nghĩa quá mức.
- Trang 17 đến 19. Đặt bài học thiết kế ngay đầu từng mục nền tảng. Với GitLab, nêu rõ mô hình quan hệ, khóa ngoại và kho tệp riêng. Ví dụ LMS cần được giới hạn ở việc tìm tài liệu cũ trong từng môn và quyền học liệu giảng viên trong khóa tương ứng.
- Trang 20. Bảng 2 có chính xác ba câu. Câu 1 về giữ bản độc lập khi xóa nguồn cần tách hai bằng chứng. Mục 3.27.1 trang 84 chứng minh ca xóa bản nhóm thành công nhưng bản cá nhân vẫn mở được, còn mục 3.26.2 và Bảng 50 ở trang 82 chứng minh ca xóa lỗi làm ROLLBACK giữ lại năm bản ghi lịch sử. Câu 2 về hai người cùng ghi cần nối với mục 3.26.1 trang 82 và HTTP 409, chỉ chứng minh chống ghi đè khi hai yêu cầu cùng dùng V1. Kiểm thử khóa hoặc loại trừ cho hai lượt xem nằm ở Bảng 49 trang 81, không được gộp với ca hai người sửa V1, và chưa phải tải đồng thời. Câu 3 cần tách hai thử nghiệm. Bảng 46 trang 78 đo GIN, còn Bảng 47 trang 80 so sánh SQL lặp với xử lý theo lô và cho thấy 601 lệnh giảm còn 1 lệnh ở 100 tài liệu. Bảng 48 trang 80 là kiểm chứng tích hợp riêng, không dùng chung để tính phần trăm cải thiện. Bảng hiện có đủ khung nhưng chưa chỉ dẫn cụ thể các bằng chứng và kết luận này, nên cần bổ sung dẫn chiếu, không cần đổi cấu trúc bảng.
- Trang 21. Đổi “toàn bộ văn bản của 20 tài liệu” thành “toàn bộ nội dung của 20 tài liệu”, đồng thời nói rõ đây là ví dụ hay phép đo.
- Trang 27 đến 32. Nêu đúng cột tsvector được GIN đánh chỉ mục, tách vai trò GIN tìm ứng viên khỏi việc xếp hạng và tách extension `vector` khỏi dự án pgvector. Kiểm tra các extension `pg_trgm` và `btree_gist` có thật sự dùng trong mã nguồn hay chỉ là khảo sát.

Các vị trí còn xuất hiện yêu thích là trang 34 trong Bảng 15, trang 52 trong Bảng 34, trang 54 trong mục 3.1, trang 82 trong Bảng 50, trang 83 trong Bảng 51 và trang 90 trong phụ lục phân công. Nếu chưa có chức năng người dùng, phải bỏ khỏi danh sách chức năng, ví dụ giao diện và phân công. Chỉ giữ bản ghi phụ thuộc ở trang 82 đến 83 nếu cần làm dữ liệu kiểm thử lỗi khóa ngoại, và gọi đúng là bản ghi tham chiếu dùng để tạo lỗi.

Phạm vi rà soát gồm bìa, thủ tục, đề cương, mục lục, danh mục, tóm tắt, mở đầu, tổng quan và chương 1. Các nhận xét không thay thế cho việc chạy lại benchmark hoặc kiểm tra triển khai thật.

## Phần đầu

### Trang 1 · Bìa

**A01 · Nên sửa · Thống nhất tên đề tài**

Bìa ghi tên đề tài là “TÌM HIỂU CƠ SỞ DỮ LIỆU POSTGRESQL VÀ XÂY DỰNG THƯ VIỆN SỐ QUẢN LÝ TÀI LIỆU”. Cần đối chiếu đúng từng chữ với tên trong đề cương và tên dùng ở đầu các chương. Nếu đây là tên chính thức, đề nghị dùng một cách viết duy nhất trong toàn văn bản.

**A02 · Cần làm rõ · Thông tin thời điểm**

Bìa ghi “Đà Lạt, tháng 12 năm 2026” nhưng các bảng kết quả về sau có mốc ngày 27 và 28 tháng 11 năm 2026. Đề nghị nêu rõ đây là thời điểm đo trước khi hoàn thiện báo cáo, tránh để hội đồng hiểu kết quả được đo sau ngày nộp.

### Trang 2 · Nhận xét của giảng viên hướng dẫn

**A03 · Đã kiểm tra · Trang thủ tục**

Trang là mẫu trống dành cho nhận xét và chữ ký, không có nội dung học thuật cần phản biện.

### Trang 3 · Lời cảm ơn

**A04 · Nên sửa · Câu cảm ơn có nội dung kiểm thử**

Cụm “Những tình huống phát sinh khi tra cứu, chia sẻ và đọc lại tài liệu đã giúp nhóm xác định rõ hơn các trường hợp cần kiểm thử” đưa nhận định về người dùng thử nhưng không cho biết có bao nhiêu người, thử trong điều kiện nào. Đề nghị đổi thành “Các lần dùng thử nội bộ được dùng để bổ sung các tình huống kiểm thử về tra cứu, chia sẻ và đọc lại tài liệu”.

### Trang 4 · Đề cương thực hiện đồ án

**A05 · Cần sửa · Email và dấu tiếng Việt**

Tên “Lưu Ngọc Bạch” và “Ngô Quyền Linh” có dấu tổ hợp khác kiểu hiển thị với các phần còn lại. Cần chuẩn hóa Unicode và cách viết họ tên trước khi in bản nộp.

**A06 · Cần làm rõ · Mục tiêu và phạm vi**

Đề cương nói hệ thống “hỗ trợ người dùng lưu trữ, phân loại, tìm kiếm, xem và tải xuống tài liệu thuận tiện” nhưng chưa nêu phạm vi người dùng, loại tệp và điều kiện truy cập. Đề nghị thêm một câu giới hạn ở lớp học, nhóm học tập hoặc đơn vị quy mô nhỏ như phần tổng quan đã nêu.

### Trang 5 · Nội dung đề tài và kết quả dự kiến

**A07 · Cần sửa · Công cụ giữa đề cương và triển khai**

Đoạn “Theo đề cương, nhóm dùng PostgreSQL, HTML, CSS và FastAPI. Khi triển khai, nhóm xây dựng giao diện bằng React và TypeScript” là thông tin quan trọng nhưng chưa nói lý do thay đổi. Đề nghị thêm “HTML và CSS trong đề cương được hiện thực qua React và TypeScript ở bản triển khai, còn FastAPI và PostgreSQL vẫn được giữ”.

**A08 · Cần làm rõ · Khả năng mở rộng**

Cụm “có khả năng mở rộng thêm chức năng khi cần thiết” là kết luận rộng hơn bằng chứng hiện có. Nếu không có phép đo hoặc thiết kế mở rộng cụ thể, đề nghị đổi thành “có thể tiếp tục mở rộng theo các hướng nêu ở phần hướng phát triển”.

### Trang 6 · Kế hoạch thực hiện đồ án

**A09 · Cần sửa · Mâu thuẫn tiến độ và hạn nộp**

Đoạn mở đầu nói hạn nộp toàn văn là 25/12/2026 nhưng đợt 11 kết thúc 15/11. Đề nghị bổ sung một đợt viết, hoàn thiện và nộp báo cáo từ 16/11 đến 25/12 hoặc giải thích 15/11 là mốc bảo vệ dự kiến.

**A10 · Cần làm rõ · Chức năng đánh dấu tài liệu quan trọng**

Kế hoạch đợt 9 nêu “đánh dấu tài liệu quan trọng” nhưng tóm tắt trang 15 không nói tính năng yêu thích và yêu cầu hiện tại xác nhận chức năng này chưa làm. Đề nghị sửa kế hoạch thành “khảo sát khả năng đánh dấu tài liệu quan trọng” hoặc loại mục này khỏi kết quả dự kiến.

### Trang 7 · Tài liệu tham khảo của đề cương

**A11 · Nên sửa · Chuẩn hóa tài liệu tham khảo**

Ba tài liệu tham khảo dùng ba cách trình bày khác nhau và thiếu ngày truy cập cho các địa chỉ web. Đề nghị chọn một chuẩn thống nhất, thêm ngày truy cập nếu khoa yêu cầu và đối chiếu các số trích dẫn với danh mục tài liệu tham khảo toàn văn.

### Trang 8 · Mục lục phần đầu

**A12 · Cần sửa · Kiểm tra số trang mục lục**

Mục lục ghi “DANH MỤC HÌNH ẢNH” ở trang 11, “DANH MỤC BẢNG BIỂU” ở trang 12 và “DANH MỤC KÝ HIỆU VÀ CHỮ VIẾT TẮT” ở trang 14. Cần kiểm tra lại sau lần dàn trang cuối vì phần đầu có trang đánh số vật lý và trang in hiển thị khác nhau.

**A13 · Nên sửa · Tên đề mục dài và không đồng nhất**

Các tiêu đề “Tìm kiếm theo ý nghĩa” và “Tìm theo nghĩa” xuất hiện ở nhiều nơi. Đề nghị chọn “Tìm kiếm theo ngữ nghĩa” hoặc một thuật ngữ khác có định nghĩa rõ và dùng thống nhất trong mục lục, nội dung, bảng và kết quả.

### Trang 9 · Mục lục chương 2

**A14 · Cần làm rõ · Tham chiếu đến phần sau**

Mục lục liệt kê “Thiết kế vòng đời của bản lưu” và các mục kiểm thử sau đó nhưng chưa thể hiện phần nào là chức năng đã làm, phần nào là thiết kế hoặc dự kiến. Đề nghị giữ tiêu đề và bổ sung trong nội dung nhãn phạm vi tương ứng, không để mục lục tạo cảm giác tất cả đều đã triển khai.

### Trang 10 · Mục lục chương 3

**A15 · Cần sửa · Phân biệt kết quả và kế hoạch**

Các mục “Tóm tắt và hỏi đáp có dẫn nguồn”, “Tính lại số người xem và điểm xu hướng” và “Kiểm thử giải tán nhóm” được trình bày như các phần đã hoàn thành. Cần kiểm tra từng mục với mã nguồn và minh chứng, nếu chỉ là thiết kế hoặc thử nghiệm giới hạn thì sửa tiêu đề hoặc câu mở đầu để nói đúng mức.

### Trang 11 · Danh mục hình ảnh

**A16 · Cần làm rõ · Hình chưa xuất hiện trong phần đầu**

Danh mục liệt kê Hình 1 đến Hình 14 nhưng các hình nằm ở các chương sau. Cần rà từng số hình, tên hình và số trang sau khi xuất bản PDF để tránh danh mục lệch trang.

### Trang 12 · Danh mục bảng biểu

**A17 · Cần sửa · Lỗi ký tự và số trang**

Cuối danh mục có chuỗi “…8344” ở dòng Bảng 55. Đây là dấu hiệu lỗi dàn trang hoặc ký tự thừa. Cần xóa phần thừa và kiểm tra toàn bộ số trang của Bảng 55 trở đi.

**A18 · Cần làm rõ · Bảng 2 và các bảng kết quả**

Bảng 2 được giới thiệu là câu hỏi nghiên cứu và bằng chứng đối chiếu. Cần đối chiếu từng câu hỏi với bảng kết quả tương ứng ở chương 3, chỉ giữ kết luận khi có số liệu hoặc bản ghi kiểm chứng cụ thể.

### Trang 13 · Danh mục hình ảnh và bảng biểu tiếp nối

**A19 · Nên sửa · Tên gọi bảng và hình**

Danh mục dùng cả “bản tài liệu”, “bản lưu”, “phiên bản” và “bản sao”. Đề nghị thêm một quy ước thuật ngữ trước chương 1, sau đó sửa tên bảng để người đọc không nhầm bản ghi mô tả với tệp vật lý.

### Trang 14 · Danh mục ký hiệu và chữ viết tắt

**A20 · Cần làm rõ · Viết tắt chưa có ngữ cảnh**

Các từ như WAL, GIN, RRF, HNSW, ACID, API và CRUD cần có tên đầy đủ bằng tiếng Việt hoặc tiếng Anh ngay lần đầu trong danh mục. Cần kiểm tra thêm các chữ viết tắt xuất hiện trong chương 1 có đủ trong danh mục hay không.

## Phần nội dung trang 15 đến 32

### Trang 15 · Tóm tắt

**A21 · Cần sửa · Không gán tính năng yêu thích chưa làm**

Trích “Trong phép thử xóa một tài liệu còn được đánh dấu yêu thích” xác nhận có chức năng yêu thích trong khi nhóm đã xác nhận chưa làm tính năng này. Đề nghị thay bằng “Trong phép thử, một bản ghi tham chiếu được dùng để tạo lỗi khóa ngoại khi xóa tài liệu. Trước khi giao dịch hủy, năm bản ghi lịch sử đã bị xóa trong cùng giao dịch. Sau ROLLBACK, năm bản ghi lịch sử trở lại như trước”. Cần nêu rõ bản ghi tham chiếu chỉ là dữ liệu kiểm thử gây lỗi, không phải chức năng yêu thích.

**A22 · Cần sửa · Giải thích tính nguyên tử khi khôi phục**

Không nên viết “khôi phục đủ năm bản ghi lịch sử” theo cách dễ bị hiểu là hệ thống tự đoán và tự phục hồi dữ liệu. Đề nghị viết “Khi lỗi khóa ngoại xảy ra sau bước xóa năm bản ghi lịch sử, toàn bộ giao dịch bị hủy. Đọc lại sau ROLLBACK cho thấy năm bản ghi lịch sử vẫn còn như trước giao dịch”. Câu này phân biệt tính nguyên tử của giao dịch với cơ chế sao lưu hoặc khôi phục tệp và không gọi năm bản ghi lịch sử là bản ghi tham chiếu gây lỗi.

**A23 · Cần sửa · Thống kê cần nói rõ số lần thực thi**

Trích “thời gian trung vị để tính lại thống kê cho 100 tài liệu có hoạt động giảm từ 218,611 ms xuống 8,277 ms. Một câu SQL xử lý cùng lô do ứng dụng gửi trực tiếp mất 8,227 ms”. Đề nghị thêm ngay sau đó “Số đo đầu tiên là nhiều lần chạy SQL rời cho 500 tài liệu và 50.000 sự kiện giả lập, số đo thứ hai là một lần xử lý theo lô cho 100 tài liệu có hoạt động. Số đo 8,227 ms là đối chứng một câu SQL cùng lô”. Cần nêu số lần lặp, cách lấy trung vị và điều kiện bộ đệm.

**A24 · Cần làm rõ · Giới hạn chênh lệch 8,277 và 8,227 ms**

Hai số đo sau xử lý theo lô chỉ lệch 50 ms. Đề nghị giải thích dễ hiểu rằng chênh lệch này có thể đến từ phần gọi hàm hoặc phần chuẩn bị dữ liệu của ứng dụng, không được kết luận rằng cơ sở dữ liệu luôn nhanh hơn ứng dụng. Cần dẫn đến bảng kết quả có thời gian và số câu lệnh của từng cách.

**A25 · Cần làm rõ · Kết quả tìm kiếm không đồng nghĩa chất lượng trả lời**

Trích “đưa tài liệu phù hợp vào năm kết quả đầu ở 21 câu” mới đo việc tìm đúng tài liệu. Đề nghị thêm “Chỉ số này không chứng minh câu trả lời đầy đủ hoặc đúng. Phần trả lời cần được đánh giá riêng theo đoạn nguồn và đáp án đã biết”.

### Trang 16 · Mở đầu

**A26 · Cần sửa · Phân biệt nguồn, quyền và bản lưu**

Trích “thư viện cần quản lý cả nguồn tài liệu và quan hệ giữa người dùng với từng bản lưu”. Đề nghị định nghĩa ngay trong trang này rằng nguồn là tài liệu gốc hoặc tài liệu được tham chiếu, quyền là điều kiện đọc hoặc thao tác, còn bản lưu là bản ghi người dùng có thể mở lại. Ba khái niệm này không đồng nghĩa với quản lý phiên bản.

**A27 · Cần làm rõ · Không gán quản lý phiên bản cho mọi bản lưu**

Đoạn nói người đọc có thể dùng nhầm phiên bản nhưng chưa nêu hệ thống thực sự lưu lịch sử hay chỉ lưu bản độc lập. Đề nghị thêm ví dụ “Trưởng nhóm sắp nộp bài có thể giữ nhiều lần sửa của cùng một tài liệu. Đây là ví dụ về nhu cầu theo dõi phiên bản, không phải bằng chứng rằng chức năng quản lý phiên bản đã có trong mọi kho”.

**A28 · Cần sửa · Tách tìm đúng khỏi chất lượng trả lời**

Trích “nhóm tách kết quả tìm đúng tài liệu khỏi mức độ đầy đủ của câu trả lời” là hướng đúng nhưng chưa có tiêu chí. Đề nghị thêm hai cột đánh giá riêng là tài liệu đúng có nằm trong năm vị trí đầu hay không và đoạn được chọn có chứa đủ dữ kiện của đáp án hay không.

### Trang 17 · Tổng quan

**A29 · Cần sửa · Ví dụ nút lá và giới hạn tìm kiếm**

Trích “sinh viên có thể nhớ khái niệm ‘nút lá’ nhưng quên bài giảng thuộc tuần nào”. Đề nghị viết rõ người dùng phải dò từng bản nếu chỉ dùng tên tệp, còn cách tìm bằng thuật ngữ là lọc các tài liệu có từ hoặc cụm từ khớp rồi xem đoạn trích. Không nên viết theo hướng hệ thống đã hiểu ngữ nghĩa của “nút lá” nếu chưa có thí nghiệm chứng minh.

**A30 · Cần làm rõ · Vai trò GIN và cột được đánh chỉ mục**

Trích “nhóm chọn tổ chức tài liệu theo phạm vi sử dụng, đồng thời lập chỉ mục nội dung”. Đề nghị nói chính xác chỉ mục GIN được tạo trên cột dữ liệu tìm kiếm kiểu tsvector nào, được sinh từ tiêu đề, mô tả hay nội dung đã nhận dạng. Nếu có pgvector thì tách riêng chỉ mục vector, không gọi chung là chỉ mục nội dung.

**A31 · Cần làm rõ · Ví dụ LMS có giới hạn**

Phần so sánh kho dùng chung nên thêm ví dụ “Trong một LMS, người học có thể cần tìm tài liệu cũ trong từng môn học, nhưng quyền xem học liệu giảng viên có thể chỉ có trong khóa học tương ứng”. Đề nghị ghi rõ đây là một kịch bản thiết kế, không khẳng định mọi LMS đều buộc tìm theo từng môn hoặc đều không có tìm kiếm toàn cục.

### Trang 18 · Tổng quan và các hệ thống lớn

**A32 · Cần sửa · Bài học phải đặt ngay đầu từng nền tảng**

Ở mục GitLab, Notion và ChatGPT, bài học thiết kế đang nằm sau phần mô tả. Đề nghị mở từng mục bằng một câu kết luận cụ thể. Với GitLab có thể viết “Bài học áp dụng là tách mô hình quan hệ, khóa ngoại và thông tin quyền khỏi kho tệp riêng. Vì vậy bản ghi tài liệu không được đồng nhất với tệp PDF”. Với Notion và ChatGPT cần viết câu bài học tương ứng ngay đầu mục.

**A33 · Cần làm rõ · Không suy diễn từ hệ thống tham khảo**

Các câu “GitLab lưu” và “Notion chọn” cần có tài liệu tham khảo đúng với khẳng định. Đề nghị kiểm tra nguồn [16] và [17] có thực sự chứng minh chi tiết nêu trong đoạn hay chỉ nói ở mức khái quát. Nếu không đủ bằng chứng, đổi thành “tài liệu công khai được tham khảo mô tả”.

### Trang 19 · Những vấn đề cần giải quyết

**A34 · Cần làm rõ · Quyền hiện hành và kết quả tìm kiếm**

Trích “Kết quả cần loại mục không còn quyền truy cập trước khi xếp hạng và phân trang”. Đề nghị chỉ rõ điều kiện quyền được kiểm tra ở truy vấn nào và có kiểm tra lại khi mở đoạn hay không. Nếu mới là yêu cầu thiết kế, dùng “cần” và không trình bày như kết quả đã đo.

**A35 · Nên sửa · Thuật ngữ tài liệu công bố**

Đoạn dùng “bản đã công bố”, “bản cá nhân” và “tệp”. Đề nghị thêm một câu phân biệt bản ghi tài liệu, bản lưu của người dùng và tệp vật lý để liên kết với mô hình cơ sở dữ liệu ở chương 2.

### Trang 20 · Câu hỏi nghiên cứu và cách kiểm chứng

**A36 · Cần sửa · Kiểm tra đầy đủ Bảng 2**

Bảng 2 cần đối chiếu từng câu hỏi với dữ liệu và kết luận cụ thể. Câu hỏi về xóa nguồn phải trỏ đến tình huống năm bản ghi và kết quả giao dịch. Câu hỏi về hai người cùng ghi phải trỏ đến cả hai yêu cầu và số dòng ghi. Câu hỏi về chi phí truy vấn phải trỏ đến ba cách đo, số câu lệnh, thời gian và cùng bộ dữ liệu. Nếu đối chiếu đã đúng thì giữ nguyên, không sửa chỉ vì hình thức.

**A37 · Cần làm rõ · Bằng chứng cho chất lượng trả lời**

Đoạn cuối nói “đoạn được chọn có đủ thông tin trả lời hay không” nhưng chưa nêu ai hoặc tiêu chí nào chấm. Đề nghị ghi rõ nhóm dùng đáp án dành riêng cho đánh giá, chấm theo việc đoạn nguồn có chứa dữ kiện cần thiết, và không gọi đây là đánh giá chất lượng ngôn ngữ nếu không có người chấm độc lập.

### Trang 21 · Cơ sở lý thuyết

**A38 · Cần sửa · Cụm từ toàn bộ văn bản**

Trích “việc truyền toàn bộ văn bản của 20 tài liệu làm tăng lượng dữ liệu phải xử lý”. Đề nghị đổi thành “việc truyền toàn bộ nội dung của 20 tài liệu làm tăng lượng dữ liệu phải xử lý”. Từ “văn bản” dễ bị hiểu là cả báo cáo, không phải nội dung được trích từ từng tài liệu.

**A39 · Cần làm rõ · Ví dụ 20 tài liệu**

Đây là ví dụ minh họa hay phép đo thực tế. Nếu chỉ minh họa, thêm “giả sử”. Nếu là phép đo, cần dẫn bảng có kích thước nội dung, số byte truyền và thời gian. Không nên dùng con số 20 như bằng chứng hiệu năng khi chưa có thiết kế đo.

### Trang 22 · Mô hình quan hệ và khóa

**A40 · Cần sửa · Bảng nhiều đối nhiều**

Bảng 3 minh họa documents, tags và document_tags nhưng chưa nêu khóa chính của bảng nối. Đề nghị bổ sung cặp khóa chính gồm document_id và tag_id, đồng thời ghi khóa ngoại trỏ về hai bảng. Cần kiểm tra các tên cột này có đúng lược đồ thật hay chỉ là tên minh họa.

**A41 · Cần làm rõ · Tách bản ghi và tệp**

Ví dụ hai tài liệu cùng nhãn chưa cho thấy hai bản lưu có thể cùng dùng một tệp vật lý. Đề nghị thêm một dòng mô tả quan hệ đó hoặc bỏ suy luận khỏi phần này và dẫn sang phần thiết kế tệp.

### Trang 23 · Ràng buộc và tính toàn vẹn dữ liệu

**A42 · Cần sửa · Khớp Bảng 4 và Bảng 5 với lược đồ**

Các ví dụ phụ thuộc hàm và quy tắc toàn vẹn cần ghi rõ tên cột, khóa và thao tác vi phạm. Đề nghị đối chiếu từng quy tắc trong Bảng 5 với constraint hoặc trigger tương ứng trong mã nguồn, tránh dùng “toàn vẹn” như kết luận chung.

### Trang 24 · Giao dịch và ACID

**A43 · Cần làm rõ · ACID trong ví dụ thực tế**

Bảng 6 cần chỉ rõ cột minh họa cho atomicity, consistency, isolation và durability. Đặc biệt durability không nên được suy ra chỉ từ việc câu lệnh trả về thành công nếu chưa nói điều kiện ghi bền và môi trường thử nghiệm.

### Trang 25 · Truy cập đồng thời và WAL

**A44 · Cần sửa · Phân biệt phiên bản dòng với quản lý phiên bản**

Đoạn “Phiên bản dòng trong PostgreSQL còn khác với phiên bản tệp mà người dùng có thể mở lại” là đúng hướng. Đề nghị nhấn mạnh PostgreSQL dùng phiên bản dòng nội bộ cho MVCC, còn lịch sử tệp phải do ứng dụng lưu riêng. Không gọi MVCC là tính năng lịch sử phiên bản tài liệu.

**A45 · Cần làm rõ · WAL không phục hồi thao tác đã xác nhận**

Đoạn về WAL cần giữ câu “khởi động lại máy không tự đảo ngược thao tác đã xác nhận”. Đề nghị bổ sung rằng WAL phục hồi trạng thái nhất quán của cơ sở dữ liệu sau sự cố, không phải thùng rác, bản sao lưu hoặc cơ chế hoàn tác nghiệp vụ.

### Trang 26 · Đối chiếu tệp và bản ghi sau sự cố

**A46 · Cần sửa · Quy trình xử lý tệp mồ côi**

Bảng 8 ghi “tìm bản sao có cùng mã băm để phục hồi” nhưng chưa nói ai quyết định phục hồi và có kiểm tra quyền hay không. Đề nghị đổi thành “đưa vào hàng đợi rà soát, đối chiếu mã băm và chỉ khôi phục đường dẫn khi có quy trình được ủy quyền”.

**A47 · Nên sửa · Tính nhất quán của bảng**

Bảng 8 có ba trạng thái còn bản ghi còn tệp, còn bản ghi thiếu tệp và thiếu bản ghi còn tệp nhưng chưa có hàng bản ghi thiếu tệp thiếu tệp. Đề nghị thêm hàng này hoặc nói rõ ngoài phạm vi xử lý.

### Trang 27 · Chỉ mục và đường truy cập

**A48 · Cần làm rõ · GIN không xếp hạng**

Bảng 9 viết GIN “thu hẹp tập ứng viên trước khi xếp hạng” là phù hợp, nhưng cần ghi đúng các đối tượng trong mã dự án. Chỉ mục toàn văn chính là `ix_documents_search_vector` trên `documents.search_vector`, còn nội dung các đoạn có `ix_chunk_fts` trên `document_chunks.search_vector`. Tìm theo tiêu đề dùng GIN trigram trên `documents.title` với `gin_trgm_ops`, còn tìm ngữ nghĩa dùng `document_chunks.embedding` và không nên gọi là GIN. GIN không tự quyết định thứ hạng, thứ hạng đến từ `ts_rank` hoặc logic ứng dụng. Tài liệu PostgreSQL xác định GIN là chỉ mục đảo phù hợp cho giá trị gồm nhiều thành phần và khuyến nghị GIN cho tìm kiếm toàn văn tại [PostgreSQL Text Search Indexes](https://www.postgresql.org/docs/current/textsearch-indexes.html).

**A49 · Cần sửa · Chỉ mục duy nhất có điều kiện**

Cụm “chỉ mục duy nhất có điều kiện” cần nêu điều kiện là trạng thái đang chờ và bộ ba cột chính xác. Nếu dùng partial unique index, ghi đúng tên kỹ thuật này và dẫn đến định nghĩa trong phụ lục lược đồ.

### Trang 28 · Kiểm tra hiệu quả chỉ mục và tìm kiếm toàn văn

**A50 · Cần làm rõ · Quy mô đo GIN**

Đoạn nêu hai truy vấn khớp 200 trong 20.000 dòng giả lập nhưng chưa cho biết mỗi truy vấn dùng cùng điều kiện, cùng bộ đệm và cùng số lần lặp hay không. Đề nghị dẫn sang Bảng 46 hoặc phần 3.22 với các điều kiện đo đầy đủ.

**A51 · Cần sửa · Giới hạn phép đo vector**

Đoạn “với 28 đoạn có vector, PostgreSQL chọn quét tuần tự” không được dùng để kết luận pgvector kém hiệu quả. Đề nghị giữ giới hạn “quy mô này chưa đủ để đánh giá chỉ mục HNSW” và nêu rõ chưa đo khi số đoạn tăng.

**A52 · Cần làm rõ · Cột tạo tsvector**

Đoạn trigger tạo dữ liệu tìm kiếm từ tiêu đề, mô tả và nội dung đã trích xuất cần chỉ rõ cột đích và trigger nào. Nếu nội dung OCR có thể chưa sẵn sàng, cần nói trường hợp trạng thái chờ và cách cập nhật sau đó.

### Trang 29 · Tìm kiếm theo ý nghĩa

**A53 · Cần làm rõ · Từ “ngữ nghĩa”**

Bảng 11 dùng “tìm theo nghĩa” trong khi tiêu đề dùng “tìm kiếm theo ý nghĩa”. Đề nghị thống nhất thành “tìm kiếm theo ngữ nghĩa” và định nghĩa đây là so sánh vector embedding, không phải hệ thống hiểu chắc chắn ý định người hỏi.

**A54 · Cần sửa · Truy vấn cụm từ và bỏ dấu**

Bảng 10 cần nói rõ điều kiện “đủ ba từ, đúng thứ tự và liền nhau” có được thực hiện bằng truy vấn cụm từ hay chỉ là mô tả. Việc unaccent khiến “lá” và “là” có thể trùng cần được trình bày như giới hạn có thể xảy ra, không phải kết quả chắc chắn cho mọi cấu hình.

### Trang 30 · Kết hợp kết quả

**A55 · Cần làm rõ · Tính RRF của ví dụ**

Bảng 12 cần kiểm tra lại số 0,0164, 0,0325 và 0,0161 theo đúng hằng số 60 và công thức đã nêu. Nên ghi công thức trong chú thích bảng và nói rõ tài liệu vắng ở một nhánh nhận điểm bằng không.

**A56 · Nên sửa · Gom đoạn trước phân trang**

Trích “Hệ thống gom đoạn theo tài liệu trước khi phân trang” cần nêu lý do là tránh một tài liệu chiếm nhiều vị trí hiển thị. Nếu đây là quyết định thiết kế chưa kiểm thử, dùng “thiết kế dự kiến” thay cho mô tả hiện trạng.

### Trang 31 · Hàm, trigger và quyền

**A57 · Cần làm rõ · Trigger theo dòng và theo câu lệnh**

Ví dụ “nhóm theo mã tài liệu rồi cập nhật mỗi bộ đếm một lần” cần chỉ rõ trigger nào là statement-level và dữ liệu tập hợp được đọc từ đâu. Không nên suy ra rằng mọi trigger theo câu lệnh đều tự động tối ưu hơn trigger theo dòng.

**A58 · Cần sửa · SECURITY DEFINER**

Đoạn về SECURITY DEFINER cần bổ sung kiểm soát search_path, chủ hàm và quyền EXECUTE. Nếu báo cáo không kiểm tra các điểm này trong mã nguồn, đề nghị viết ở mức nguyên lý và nêu đây là rủi ro cần kiểm soát, không tuyên bố hệ thống đã an toàn.

### Trang 32 · Các phần mở rộng

**A59 · Cần sửa · Tên cài đặt pgvector**

Bảng 13 ghi “vector (pgvector)” trong cột tên cài đặt. Cần phân biệt extension thường được cài bằng tên vector với dự án hoặc thư viện có tên pgvector. Đề nghị ghi “vector” ở tên extension và “pgvector” ở phần chú thích về dự án cung cấp.

**A60 · Cần làm rõ · pg_trgm có thật sự dùng không**

Bảng 13 nói pg_trgm hỗ trợ tìm chuỗi trong tiêu đề với gin_trgm_ops nhưng các phần trước chủ yếu mô tả GIN trên tsvector. Cần dẫn câu lệnh tạo chỉ mục và truy vấn sử dụng pg_trgm. Nếu chỉ khảo sát mà chưa dùng, đổi cột ứng dụng thành “khả năng dự kiến” hoặc bỏ khỏi danh sách extension dùng trong dự án.

**A61 · Cần làm rõ · btree_gist và khoảng thời gian**

Bảng 13 gắn btree_gist với kiểm tra giao nhau của hai khoảng thời gian nhưng chưa có ví dụ tương ứng trong các trang đã xem. Đề nghị dẫn đúng bảng hoặc đoạn triển khai. Nếu không có thao tác kiểm thử, không trình bày như chức năng đã sử dụng.

**A62 · Cần sửa · Ví dụ SQL chỉ là hằng chuỗi**

Đoạn cuối đã nói câu lệnh chỉ làm việc trên một chuỗi hằng. Đề nghị thêm kết luận “Ví dụ này chỉ kiểm tra phép chuẩn hóa và so khớp, chưa đo tác dụng của GIN”. Câu tiếp theo cần dẫn đến đúng truy vấn trên bảng và đúng mục 3.22.

### Phạm vi đã kiểm tra

Đã đọc và đối chiếu nội dung vật lý từ trang 1 đến trang 32 của DOCX và PDF Hoan-chinh, gồm bìa, thủ tục, lời cảm ơn, đề cương, kế hoạch, mục lục, danh mục, tóm tắt, mở đầu, tổng quan và chương 1. Các trang không có nhận xét riêng đã được rà về nội dung, số trang, tiêu đề và tham chiếu chéo.

## Phần giữa

### Trang 33–34 · Quyền và phạm vi chức năng

**B01 · Cần sửa · Mô tả chức năng yêu thích trái phạm vi đã chốt**

Trích đoạn trang 34 “đánh dấu yêu thích” và trang 54 “người dùng có thể đánh dấu yêu thích”. Người dùng đã xác nhận tính năng này chưa làm. Hội đồng sẽ hỏi giao diện, API, bảng dữ liệu và ca kiểm thử nào chứng minh chức năng. Cần bỏ “đánh dấu yêu thích” khỏi Bảng 15, ví dụ trang 34, trang 54 và mọi bảng hoặc mã liên quan trong phần này. Nếu `favorites` chỉ là thiết kế cũ thì ghi rõ không thuộc phiên bản nghiệm thu. Repo vẫn có `backend/app/models/favorite.py`, `backend/app/routers/favorites.py` và migration tạo bảng `favorites`, cần quyết định thống nhất giữa mã nguồn và báo cáo.

**B02 · Cần làm rõ · Chưa tách quyền xem khỏi quyền tải và sao chép**

Bảng 14 dùng cụm “mở, thay đổi hay chia sẻ”, còn các ví dụ sau dùng “bản nhận” và “lưu về kho cá nhân”. Hội đồng sẽ hỏi một quyền cụ thể cho từng thao tác là gì. Nên bổ sung ma trận tối thiểu gồm xem nội dung, tải tệp, tạo bản sao, sửa, xóa và duyệt, kèm tình huống nhóm chuẩn bị nộp bài để phân biệt quyền và bản sao.

### Trang 35–41 · Ca sử dụng và tiêu chí phi chức năng

**B03 · Cần làm rõ · Sơ đồ ca sử dụng thiếu căn cứ đối chiếu**

Hình 1 chỉ có hình minh họa nhưng phần chữ nói UC-01 đến UC-09 “tương ứng” với tài liệu yêu cầu [6, 25, 26]. Hội đồng sẽ hỏi tác nhân nào nối với UC nào và UC-08, UC-09 được thêm theo yêu cầu hay theo thiết kế. Cần thêm bảng ánh xạ tác nhân–UC–nguồn yêu cầu hoặc chú thích trực tiếp trên hình.

**B04 · Cần sửa · Luồng xóa vĩnh viễn chưa nhất quán với “hủy toàn bộ lựa chọn”**

Bảng 20 ghi nếu một tham chiếu chặn xóa thì hoàn tác cả lựa chọn, nhưng trang 63 lại mô tả hàm nhận một danh sách và xóa trong giao dịch. Hội đồng sẽ hỏi danh sách nhiều mục là nguyên tử toàn bộ hay từng mục. Cần nêu rõ một giao dịch cho toàn bộ danh sách, điều kiện lỗi và kiểm thử hai mục trong đó một mục bị khóa.

**B05 · Cần làm rõ · Tiêu chí hiệu năng không có ngưỡng chấp nhận**

Bảng 25 ghi “trung vị thời gian” nhưng không có tải, cỡ mẫu, ngưỡng hoặc phần cứng. Đoạn trang 42 thừa nhận đề cương chưa quy định tải tối đa. Cần đổi thành tiêu chí đo có phạm vi rõ, hoặc ghi đây là số liệu mô tả chứ không phải tiêu chí đạt.

### Trang 42–47 · Kiến trúc và mô hình dữ liệu

**B06 · Cần làm rõ · Tên provider embedding cần đối chiếu theo mốc nghiệm thu**

Trang 42–43 khẳng định thử “gemini-embedding-001”. Trong repo, kiến trúc hiện ghi provider OpenAI-compatible và có gateway/provider cấu hình. Đây có thể là khác biệt theo mốc phiên bản chứ chưa đủ để kết luận sai. Cần đối chiếu cấu hình và log của đúng lần nghiệm thu, rồi viết “provider cấu hình tại thời điểm đo” nếu cần. Đồng thời nêu rõ đoạn nội dung hoặc câu truy vấn nào được gửi ra ngoài.

**B07 · Cần làm rõ · Hình 2 chưa cho thấy ranh giới dữ liệu nhạy cảm và lỗi dịch vụ**

Hình 2 mô tả luồng tới dịch vụ embedding nhưng không thể hiện timeout, retry, thất bại, hoặc đường dữ liệu riêng tư. Hội đồng sẽ hỏi khi API ngoài không khả dụng thì tìm kiếm và hỏi đáp hoạt động ra sao. Cần bổ sung nhánh lỗi và ghi rõ tìm từ khóa vẫn chạy, semantic chỉ là phần phụ thuộc provider.

**B08 · Cần sửa · Mô tả “28 bảng” và Hình 3 khó kiểm chứng**

Trang 44 nói Phụ lục 3 có 28 bảng nhưng Hình 3 chỉ trình bày chín bảng. Không có danh sách tên chín bảng ngay cạnh hình, kiểu khóa hay bội số quan hệ. Cần ghi tên bảng, khóa chính/ngoại được chọn và chỉ ra các bảng còn lại ở phụ lục, tránh để hình bị hiểu là toàn bộ lược đồ.

**B09 · Cần làm rõ · Quan hệ tài liệu, bản vật lý và phiên bản bị nhập nhằng**

Trang 45 và 52 nói hai bản ghi có thể cùng trỏ một tệp, còn Bảng 27 gọi mã tài liệu là “bản riêng” và trang 52 gọi số phiên bản là lần thay đổi. Hội đồng sẽ hỏi mã nào định danh bản được cấp quyền và khi nào dùng mã băm. Cần thêm một tình huống nhóm chuẩn bị nộp bài, phân biệt document id, version no, file path và checksum bằng các giá trị mẫu.

**B10 · Cần làm rõ · Cache embedding chưa nêu ràng buộc quyền và hết hạn**

Trang 47 nói cache không lưu danh sách câu trả lời được phép đọc và quyền được xác định lại. Tuy nhiên chưa nêu cache có bị vô hiệu khi model thay đổi, khi câu hỏi khác chuẩn hóa, hoặc khi dữ liệu bị xóa hay không. Cần trích quy tắc khóa cache và test tương ứng. Repo có test kiểm tra cache theo model trong `backend/tests`, nên dẫn đúng tệp nếu dùng làm bằng chứng.

### Trang 48–53 · Nhật ký, SQL và vòng đời

**B11 · Cần làm rõ · Phân biệt số lượt xem với tổng dòng nhật ký**

Trang 48 nói An hai lượt và Bình một lượt là “ba lượt xem”, còn Bảng 30 có thêm một dòng “Tải xuống”. Đây không nhất thiết là mâu thuẫn vì hai loại hành động có thể đếm riêng. Hội đồng sẽ hỏi bộ đếm xem là 3 hay tổng tương tác là 4. Cần ghi rõ “3 lượt xem và 1 lượt tải xuống, tổng 4 sự kiện”, rồi dẫn cột hoặc hàm tổng hợp tương ứng.

**B12 · Cần làm rõ · GIN, tìm đúng tài liệu và độ đầy đủ của câu trả lời chưa tách rõ**

Trang 49–50 mô tả hàm lọc quyền, còn trang 46–47 mô tả vector. Hội đồng sẽ hỏi GIN tìm “nút lá” bằng nội dung nào, semantic bổ sung gì, và tìm được tài liệu đúng có đồng nghĩa trả lời đầy đủ hay không. Cần kể bài toán trước, sau đó tách ba bước tìm đúng tài liệu, xếp hạng đoạn và kiểm chứng độ đầy đủ. Không dùng “văn bản” khi thực tế là “nội dung” hoặc “đoạn”.

**B13 · Cần làm rõ · Ranh giới thử nghiệm RLS và bản đang dùng**

Trang 50 ghi đã thử RLS trên bảng tạm rồi hoàn tác, sau đó nêu bản đánh giá dùng hàm lọc cùng FastAPI. Như vậy văn bản đã có dấu hiệu phân biệt, nhưng vẫn dễ bị đọc lướt thành RLS đang bật. Hội đồng sẽ hỏi hệ thống hiện tại có RLS hay không. Cần thêm câu trực tiếp “RLS không bật trong bản nghiệm thu” và phân biệt với ràng buộc thử xóa lỗi để minh chứng nguyên tử.

**B14 · Cần làm rõ · Quy tắc khoảng chống trùng chưa chứng minh phạm vi hành động**

Bảng 32 chỉ minh họa xem tài liệu, trong khi trang 50 nói dùng cho “một số thao tác xem”. Hội đồng sẽ hỏi tải xuống, xem chi tiết và sự kiện không chống trùng được áp dụng thế nào. Cần liệt kê action áp dụng, action để NULL và một test cho hai khoảng tiếp giáp.

**B15 · Nên sửa · Điểm trung bình môn chưa nêu mẫu số nghiệp vụ**

Bảng 33 tính 14/10 = 1,4 theo phiếu, nhưng chưa nói rõ điểm thang 5 và tài liệu không có phiếu có được đưa vào mẫu số hay không. Cần nêu công thức, miền giá trị và quy tắc môn không có đánh giá.

**B16 · Cần sửa · Bảng 34 còn mô tả tính năng yêu thích chưa làm**

Dòng “favorites và notes” trong Bảng 34 đưa `favorites` vào chính sách xóa. Vì yêu thích chưa triển khai, dòng này làm báo cáo khẳng định một chức năng chưa có và mâu thuẫn với yêu cầu phạm vi. Cần bỏ dòng favorites hoặc chuyển sang mục ngoài phạm vi, giữ lại notes nếu notes thật sự có trong bản nghiệm thu.

### Trang 54–64 · Xây dựng hệ thống

**B17 · Cần sửa · Hình 5 và mô tả giao diện chưa đủ bằng chứng cho bộ lọc**

Trang 54 dẫn Hình 5 nhưng hình không cho thấy rõ loại tệp, nhãn, quyền tài khoản hoặc trạng thái rỗng. Hội đồng sẽ hỏi bộ lọc chạy ở máy chủ hay chỉ lọc giao diện. Cần chú thích một kết quả thực tế và dẫn endpoint hoặc test chứng minh quyền được lọc ở máy chủ.

**B18 · Cần sửa · Kết quả lô tải chưa có số liệu thực nghiệm**

Trang 55 chỉ nêu ví dụ ba tệp mới, trùng và rỗng, không có mã phản hồi, trạng thái từng tệp hay bằng chứng xử lý theo lô. Cần thêm bảng kết quả cụ thể hoặc ghi rõ đây là kịch bản đặc tả. Không gọi đây là kết quả thử nghiệm nếu chưa có log/test.

**B19 · Cần làm rõ · OCR và trạng thái chỉ mục chưa tách việc tìm tên khỏi tìm nội dung**

Trang 56 nói tài liệu có tên trước khi tìm cụm trong tệp và hình 7 nói vector đang chờ. Hội đồng sẽ hỏi trạng thái nào cho phép tìm tên, FTS, semantic và hỏi đáp. Cần lập bảng trạng thái `pending`, `ready`, `empty`, `failed` với khả năng tương ứng và ghi rằng tìm đúng tài liệu không đồng nghĩa trả lời đủ căn cứ.

**B20 · Cần làm rõ · Đoạn SQL worker là mã giản lược hay mã đầy đủ**

Trang 57 nói điều kiện trạng thái, hạn thử, checksum và xóa mềm được áp dụng trước sắp xếp, nhưng đoạn trích chỉ có `ORDER BY`, `LIMIT`, `FOR UPDATE SKIP LOCKED`. Đây có thể là mã giản lược. Cần ghi rõ “đoạn trích bỏ qua WHERE” và dẫn `backend/app/services/index_worker.py`, hoặc đưa phần `WHERE` tối thiểu để hội đồng kiểm chứng.

**B21 · Cần làm rõ · Hình 9–10 chưa chứng minh cùng một tài liệu và quyền gốc**

Trang 59–60 khẳng định hai mã tài liệu khác nhau và Bình không sửa được bản gốc, nhưng ảnh chỉ cho thấy giao diện. Cần ghi mã tài liệu, tài khoản, HTTP status và test thử lại đường dẫn gốc sau khi nhận. Đây là bằng chứng quyền, không chỉ là bằng chứng bản sao xuất hiện.

**B22 · Cần sửa · Ví dụ thời gian thử nghiệm có nguy cơ sai thời điểm báo cáo**

Trang 59 ghi “lần thử ngày 13/12/2026”. Cần đối chiếu ngày thực tế trong log, commit hoặc ảnh chụp. Nếu không có chứng cứ máy chủ thì đổi thành “một lần thử trên cơ sở dữ liệu tạm” và bỏ ngày chính xác.

**B23 · Cần làm rõ · Duyệt học liệu chưa chứng minh quyền theo khoa và bản công khai**

Bảng 36 mô tả trạng thái nhưng chưa có mã khoa, mã môn, tài khoản quản trị hay trường hợp quản trị khoa khác khoa bị từ chối. Cần thêm một ca kiểm thử chéo khoa và đối chiếu `published_document_id` với đúng môn, không chỉ kiểm tra bản xuất hiện trong danh sách.

**B24 · Cần sửa · Giới hạn năm phiên bản có mâu thuẫn với mục tiêu phục hồi**

Trang 62 nói V2 bị loại khi phục hồi V2 thành V7, đồng thời nói xử lý lại nội dung và ảnh xem trước. Hội đồng sẽ hỏi nếu V2 đã bị trim thì nguồn byte còn ở đâu và mã băm nào được giữ. Cần nêu rõ `V2` còn trong kho tệp hay bản ghi lịch sử bị xóa, cơ chế giữ tệp khi V7 dùng lại, và test sau trim.

**B25 · Cần sửa · Mốc 720 giờ trình bày sai ngữ cảnh tháng có 30 ngày**

Trang 63 dùng ví dụ 1 tháng 4 đến 1 tháng 5 là 720 giờ. Ví dụ này chỉ đúng với tháng 30 ngày, không đúng chung cho mọi tháng. Cần đổi thành “sau đúng 720 giờ, ví dụ 1/4 09:00 đến 1/5 09:00” và ghi rõ đang chọn tháng 4 để minh họa, hoặc dùng mốc giờ cụ thể.

**B26 · Cần làm rõ · Xóa tệp sau commit vẫn có cửa sổ nhất quán**

Trang 64 thừa nhận có khoảng thời gian từ commit đến lúc dọn tệp. Hội đồng sẽ hỏi người dùng thấy bản ghi đã xóa nhưng tệp còn tồn tại bao lâu và tiến trình đối soát bảo đảm không xóa nhầm thế nào. Cần nêu trạng thái job dọn, retry, idempotency và một test lỗi kho lưu trữ sau commit.

**B27 · Cần sửa · Phân quyền hàm dọn tệp chưa có bằng chứng tài khoản kết nối**

Trang 63–64 nói hai role `NOLOGIN`, máy chủ tin cậy truyền danh tính, rồi thừa nhận quyền tài khoản thực tế còn phải rà soát. Đây là hạn chế quan trọng nhưng đang đặt sau mô tả như đã an toàn. Cần dẫn migration hoặc lệnh kiểm tra quyền kế thừa, ghi rõ nội dung nào đã kiểm chứng và nội dung nào chỉ là điều kiện triển khai.

**B28 · Cần làm rõ · Giải tán nhóm chưa bao quát bản công khai và bản đang chờ**

Trang 64 mới nêu chặn thao tác trong thời gian chờ. Hội đồng sẽ hỏi hồ sơ đóng góp đang chờ duyệt, tài liệu đã công bố, bản cá nhân và bản nhóm được phân loại ra sao khi đến hạn. Cần thêm bảng chuyển trạng thái cho bốn loại này và kiểm thử lịch cũ không xử lý nhầm nhóm mới.

Phạm vi đã xem: toàn bộ nội dung trích xuất từ PDF ở trang vật lý 33–64, gồm Bảng 14–39, Hình 1–10, các đoạn SQL và ví dụ. Các trang không nêu riêng không có lỗi độc lập rõ hơn các vấn đề đã gom theo cụm. Các điểm cần đối chiếu chéo ưu tiên là chức năng yêu thích với mã nguồn, provider embedding với cấu hình thực tế, số liệu hoặc ngày thử nghiệm với log, và chính sách phiên bản/xóa với migration và test.

## Phần cuối

### Trang 65 đến 67 · Tra cứu theo tên nội dung và ngữ nghĩa

**C01 · Cần làm rõ · Phạm vi kết quả tìm kiếm chưa được định nghĩa đủ**

Trích đoạn “người dùng chuyển sang tìm trong nội dung và chọn phạm vi cá nhân hoặc nhóm” và câu SQL ở trang 67 chỉ cho thấy một CTE `visible` ở nhánh vector. Hội đồng sẽ hỏi nhánh từ khóa và nhánh kết hợp có dùng đúng cùng bộ lọc quyền hay không, có loại tài liệu công khai, đã xóa và bản cũ theo cùng quy tắc hay không. Cần nêu rõ một định nghĩa `visible` thống nhất cho cả ba phương pháp và chỉ ra truy vấn hoặc test chứng minh.

**C02 · Cần làm rõ · Khẳng định về kết quả gần nghĩa chưa tách tìm đúng tài liệu và đủ câu trả lời**

Trích đoạn “chế độ kết hợp có thể tìm thêm đoạn gần nghĩa” và “sau khi xếp hạng, hệ thống lấy lại văn bản”. Hội đồng sẽ hỏi tiêu chí nào xác định đoạn gần nghĩa là đúng, và ai chịu trách nhiệm xác định câu trả lời đủ dữ kiện. Nên thêm câu “Hit@5 chỉ đo tài liệu đúng trong năm kết quả đầu, không đo đoạn trích đúng và không đo câu trả lời đầy đủ”.

**C03 · Cần làm rõ · Câu lệnh minh họa chưa cho thấy điều kiện ngưỡng và thứ tự cuối cùng**

Đoạn SQL ở trang 67 chỉ có `WHERE c.embedding IS NOT NULL` nhưng phần diễn giải nói “Sau khi lọc theo ngưỡng”. Hội đồng sẽ hỏi ngưỡng nằm ở đâu, giá trị bao nhiêu, có áp dụng trước hay sau `DISTINCT ON` và có giới hạn 100 tài liệu ở câu lệnh thực tế không. Cần đưa đúng câu lệnh rút gọn có điều kiện ngưỡng và `ORDER BY` tương ứng hoặc ghi rõ đây chỉ là trích đoạn không thể dùng để tái lập.

### Trang 68 đến 70 · Tóm tắt hỏi đáp và thiếu căn cứ

**C04 · Cần làm rõ · Ví dụ ngày 15 tháng 5 là dữ liệu giả định nhưng hình có thể bị hiểu là kết quả thực nghiệm**

Trích đoạn “đây là dữ kiện giả định trong đề cương mẫu” và “bộ thử trong hình 13 và 14 dùng dữ liệu mẫu”. Hội đồng sẽ hỏi ngày này có được sinh từ hệ thống hay được chèn sẵn vào tài liệu mẫu. Cần ghi ngay dưới hình hoặc trong chú thích “minh họa trên dữ liệu mẫu, không phải đánh giá độ chính xác hỏi đáp”.

**C05 · Cần sửa · Chưa nêu tiêu chí định lượng cho câu trả lời đủ dữ kiện**

Trích đoạn “trích chọn câu có đủ dữ kiện để trả lời” và “việc xác định đoạn đó có trả lời đủ câu hỏi hay không thuộc bước chọn câu riêng”. Đây là điểm cốt lõi nhưng chưa có tiêu chí hoặc bộ nhãn. Hội đồng sẽ hỏi ai chấm đủ, chấm theo số bước, thực thể, ngày tháng hay vị trí nguồn. Cần bổ sung schema đánh giá gồm câu hỏi, đáp án tham chiếu, đoạn phải dẫn và tiêu chí đạt.

**C06 · Đã kiểm tra · Đã phân biệt thiếu căn cứ với đang xử lý**

Trang 70 nêu rõ hai trạng thái khác nhau và cảnh báo tài liệu có từ trùng nhưng không đủ thông tin. Điểm này phù hợp với phần mã và benchmark hiện có. Tuy nhiên cần giữ nguyên giới hạn rằng đây mới là hành vi trên dữ liệu mẫu, chưa phải độ chính xác tổng quát.

### Trang 71 đến 75 · Nhật ký thống kê và tải danh sách

**C07 · Cần làm rõ · Công thức điểm xu hướng cần ghi ngoặc đơn vị và thời điểm lấy tuổi tài liệu**

Trích đoạn “chia cho lũy thừa bậc 1,5 của tuổi tài liệu tính theo giờ cộng 2” và ví dụ “12 × 1,5 / 8 = 2,25”. Hội đồng sẽ hỏi công thức chính xác là `12×1,5/(2+2)^1,5` hay mẫu số được làm tròn thành 8, vì `4^1,5 = 8` chỉ đúng trong ví dụ. Cần viết công thức có ngoặc, nêu múi giờ và quy tắc khi tuổi bằng 0 hoặc tương tác gần nhất đúng biên 24 giờ.

**C08 · Cần làm rõ · Tác vụ theo giờ và cửa sổ 48 giờ có thể làm chậm phản ánh thống kê**

Trích đoạn “mỗi giờ bộ lập lịch của ứng dụng gọi hàm” và “tác vụ tiếp theo sẽ xét lại nếu tài liệu vẫn thuộc khoảng hoạt động”. Hội đồng sẽ hỏi `unique_viewers` và điểm xu hướng có thể trễ tối đa bao lâu, đặc biệt sau giao dịch bị bỏ qua do `xmin`. Cần nêu SLA hoặc thêm kiểm thử chứng minh lượt mới không bị mất mà chỉ chờ lần chạy kế tiếp.

**C09 · Cần sửa · Mô tả bảng 42 chưa trình bày độ phân tán của năm lần đo**

Bảng 42 chỉ có trung vị và phần trăm giảm. Với năm phép đo, hội đồng sẽ hỏi các lần chạy có dao động lớn không và chênh lệch có vượt nhiễu hệ thống không. Cần đưa từng lần đo hoặc ít nhất min–max/IQR, điều kiện máy chủ, kích thước tệp và thời điểm đo. Không nên dùng kết quả này để suy rộng ngoài tải thử như đoạn giới hạn đã thừa nhận.

**C10 · Cần làm rõ · Lợi ích cache chưa được đo nhưng phần mô tả dễ tạo ấn tượng đã kiểm chứng**

Trích đoạn “TanStack Query giữ kết quả truy vấn” và “để xác định riêng lợi ích của bộ nhớ đệm, cần đo thêm”. Hội đồng sẽ hỏi Bảng 42 có bật cache hay không và số liệu là lần tải lạnh hay tải nóng. Cần ghi rõ cache là điều kiện cấu hình, không phải biến đã được đánh giá, và bổ sung số request thực tế nếu muốn kết luận về cache.

### Trang 76 đến 78 · Đánh giá truy xuất và GIN

**C11 · Cần sửa · Tập câu hỏi 60 câu quá nhỏ để diễn giải ưu thế tổng quát**

Bảng 43 báo cáo 48 câu có đáp án, 6 câu quyền và 6 câu thiếu căn cứ. Bảng 44 còn tách 24 câu hiệu chỉnh và 24 câu đánh giá riêng. Hội đồng sẽ hỏi cách chia tập, mức độc lập của câu và khoảng bất định của Hit@5 45/48. Cần nêu rõ 24 câu đánh giá được khóa trước, không dùng để chỉnh tham số, và trình bày mẫu số cùng khoảng tin cậy hoặc ít nhất cảnh báo rằng chênh lệch 21/24 so với 21/24 không chứng minh cải thiện.

**C12 · Nên sửa · Bảng 43 chưa ghi Hit@1 hoặc chỉ số citation trong phần thân báo cáo**

Báo cáo nguồn trong repo có thêm Hit@1 và Citation@5 nhưng Bảng 43 chỉ đưa Hit@5, MRR@5. Hội đồng sẽ hỏi “đúng” được gán ở cấp tài liệu hay cấp đoạn và có đánh giá citation hay không. Cần đưa định nghĩa nhãn và chỉ số citation vào bảng hoặc loại bỏ mọi diễn giải vượt quá Hit@5.

**C13 · Cần làm rõ · Độ trễ truy xuất không bao gồm thời gian embedding**

Trích đoạn “vector câu hỏi đã lưu sẵn nên số liệu chưa gồm thời gian gọi mô hình”. Đây là giới hạn quan trọng vì người dùng thật phải chờ cả bước tạo vector. Cần đổi tiêu đề/nhãn cột thành “retrieval-only latency” và thêm phép đo end-to-end hoặc ghi rõ không được so sánh trực tiếp với thời gian phản hồi API ở trang 74.

**C14 · Cần làm rõ · Kết quả GIN chưa chứng minh chỉ mục được dùng trong kế hoạch thực thi**

Bảng 46 chỉ có trung vị trước và sau tạo GIN trên 20.000 dòng giả lập. Hội đồng sẽ hỏi có `EXPLAIN ANALYZE`, cache nóng, số lần đo và kích thước chỉ mục hay không. Cần bổ sung kế hoạch thực thi, số lần đo, độ phân tán và điều kiện `LIKE` hoặc `tsquery` chính xác. Hai truy vấn khớp 1% không đại diện cho cụm từ phổ biến.

### Trang 79 đến 81 · Đối chứng xử lý theo lô và giao dịch

**C15 · Cần làm rõ · So sánh A B C đã tách được xử lý theo lô nhưng chưa tách chi phí môi trường**

Bảng 47 dùng Unix socket, còn Bảng 48 dùng container localhost, PostgreSQL 18.6 và 18.7, SQLAlchemy asyncpg và psycopg2. Hội đồng sẽ hỏi có thể so sánh trực tiếp các bảng hay không. Cần ghi rõ chỉ Bảng 47 dùng để kết luận A B C, còn Bảng 48 là xác nhận tích hợp độc lập, không dùng để tính phần trăm cải thiện.

**C16 · Cần sửa · Đơn vị số liệu và cách trình bày 218,611 ms dễ bị đọc nhầm**

Báo cáo quy ước dấu phẩy là phần thập phân và đã giải thích 218,611 ms xấp xỉ 0,219 giây. Tuy nhiên bảng tiếng Việt thường dùng dấu chấm hàng nghìn nên chuỗi này dễ bị đọc là 218 giây. Nên ghi `218,611 ms (0,219 s)` ngay trong Bảng 47 và thêm số lần đo hoặc khoảng dao động.

**C17 · Cần làm rõ · Kiểm thử khóa và xmin chưa chứng minh tải đồng thời hoặc mức cô lập**

Trích đoạn “kết nối thứ hai chờ khóa” và “chưa xác định số người dùng tối đa”. Hội đồng sẽ hỏi isolation level, thời điểm lấy khóa, timeout và hành vi khi khóa tư vấn không lấy được. Cần nêu kết quả `NULL` được API chuyển thành trạng thái nào, có retry hay cảnh báo, và tách rõ tính đúng giao dịch khỏi hiệu năng dưới tải.

### Trang 82 đến 85 · Phiên bản xóa và giải tán nhóm

**C18 · Cần làm rõ · Kiểm tra 923 dòng chỉ đối chiếu metadata chưa kiểm tra tệp vật lý**

Trích đoạn “chưa đọc lại từng tệp vật lý”. Hội đồng sẽ hỏi kết luận “chống ghi đè” và tính nhất quán phiên bản dựa trên cơ sở nào nếu đường dẫn hoặc mã băm trên đĩa đã hỏng. Cần hạ phạm vi kết luận thành nhất quán giữa hai bảng và bổ sung checksum tệp vật lý nếu muốn kết luận phục hồi được tệp.

**C19 · Cần làm rõ · Ca rollback quan sát trạng thái trung gian không phải bằng chứng người dùng không thấy trạng thái đó**

Bảng 50 có dòng “Trong phiên ghi, sau khi xóa lịch sử” rồi đọc lại sau `ROLLBACK`. Hội đồng sẽ hỏi trạng thái trung gian được đọc trên cùng kết nối hay có kết nối khác đọc thử. Cần ghi rõ isolation và thêm kiểm thử từ kết nối thứ hai để chứng minh tính nguyên tử ở góc nhìn bên ngoài.

**C20 · Cần sửa · Thuật ngữ yêu thích đang mô tả như tính năng dù người dùng chưa xác nhận đã làm**

Trang 82–83 dùng lượt yêu thích/favorites như ràng buộc thử nghiệm để làm xóa thất bại. Trang 90 lại ghi phần việc “đánh dấu yêu thích”. Theo phạm vi đã xác nhận, phải bỏ mô tả chức năng yêu thích ở phụ lục và mọi nơi khác. Nếu vẫn cần ca thử, đổi thành “bản ghi phụ thuộc dùng để tạo lỗi khóa ngoại” và giải thích đây là ràng buộc kiểm thử, không phải tính năng đã triển khai.

**C21 · Cần làm rõ · Ma trận giải tán nhóm chưa chứng minh chính sách thời hạn cho mọi trạng thái**

Bảng 52 có chín mã thử và ghi “bản −3 còn khoảng hai ngày” nhưng chưa nêu ngày tạo, thời hạn cấu hình và cách làm tròn. Hội đồng sẽ hỏi tại sao −3 được chuyển còn −2 giữ hạn cũ, và bản công khai xử lý qua nhánh nào. Cần thêm cột thời điểm xóa, hạn gốc, hạn sau chuyển và khóa kiểm tra bản công khai.

**C22 · Cần làm rõ · Kết quả dọn tệp chỉ kiểm tra kho cục bộ**

Trích đoạn “chỉ áp dụng cho kho tạm cục bộ” và trang 85 nói chưa kiểm chứng kho R2 thực hoặc CDN. Cần giữ giới hạn này ngay cạnh kết luận về dọn tệp, không diễn giải như bảo đảm an toàn dữ liệu triển khai. Nên chỉ ra đường chạy transactional outbox vẫn là hướng phát triển, chưa phải chức năng hiện tại.

### Trang 86 đến 89 · Kết luận hướng phát triển và tài liệu tham khảo

**C23 · Cần sửa · Kết luận dùng động từ quá mạnh so với bằng chứng**

Trích đoạn “Khóa dòng và số phiên bản dự kiến ngăn hai lần sửa” và “Bản công khai và bản riêng cần giữ vẫn truy cập được”. Nên đổi “ngăn” thành “đã kiểm tra trong ca thử chống ghi đè” và giới hạn “trong các trạng thái được tạo ở bộ thử”. Bằng chứng hiện có chưa bao phủ tải đồng thời, tệp vật lý, mạng phân phối và toàn bộ vòng đời.

**C24 · Cần làm rõ · Tài liệu tham khảo nội bộ chưa đủ định danh để tái lập**

Các mục [1]–[6], [19], [22]–[27] trỏ tới thư mục, hồ sơ hoặc mã thay đổi nhưng không có đường dẫn tương đối đầy đủ, commit hoặc phiên bản tệp. Hội đồng sẽ hỏi có thể mở đúng bản số liệu nào để kiểm chứng hay không. Cần ghi đường dẫn repo tương đối, commit/tag và tên file chính xác. Với tài liệu PostgreSQL, cần thống nhất bản lý thuyết PostgreSQL 16 với môi trường chạy 18.x.

### Trang 90 đến 94 · Phụ lục phân công và truy vấn đối chiếu

**C25 · Cần sửa · Phụ lục phân công chứa chức năng yêu thích chưa làm**

Trích đoạn trang 90 có cụm “đánh dấu yêu thích”. Người dùng đã xác nhận chưa làm tính năng đánh dấu tài liệu yêu thích. Phải xóa cụm này khỏi phân công và khỏi mọi mô tả chức năng. Không được dùng việc có bảng `favorites` trong ca lỗi khóa ngoại để suy ra tính năng người dùng đã hoàn thiện.

**C26 · Cần làm rõ · Kịch bản trình diễn chưa ghi trạng thái nào là minh họa dữ liệu mẫu**

Phụ lục 2 yêu cầu hỏi hạn nộp rồi hỏi địa điểm thi, nhưng chưa gắn nhãn dữ liệu đề cương mẫu và chưa nói đáp án ngày 15 tháng 5 không phải dữ liệu thực. Cần thêm tiền điều kiện dữ liệu, tài khoản, quyền và kết quả mong đợi cho từng bước để người khác có thể tái lập mà không biến minh họa thành cam kết sản phẩm.

**C27 · Cần sửa · Phụ lục 3 nói 28 bảng nhưng bảng có thể gây nhầm giữa bảng nghiệp vụ và đối tượng quản trị**

Đoạn phụ lục nêu `alembic_version` và materialized view được quản lý riêng nhưng Bảng 56 chỉ liệt kê nhóm 28 bảng. Hội đồng sẽ hỏi tổng số đối tượng thực tế là bao nhiêu và các bảng cache/quota có tham gia kiểm tra quyền hay không. Cần tách rõ 28 bảng nghiệp vụ, bảng quản trị migration và view vật hóa, đồng thời nêu quan hệ khóa chính/ngoại khóa quan trọng thay vì chỉ mô tả bằng lời.

**C28 · Cần làm rõ · Truy vấn đối chiếu nhật ký nên làm rõ cách tránh nhân dòng khi mở rộng phép nối**

Phụ lục 4 dùng `LEFT JOIN download_logs` rồi `count(*) FILTER`. Với một tài liệu có nhiều log, `view_count` của bảng thống kê lặp lại theo từng dòng nhưng chỉ hiển thị một lần do `GROUP BY`, còn phép đếm log vẫn đúng. Hội đồng sẽ hỏi nếu có join bổ sung trong truy vấn thật thì có bị nhân bản không. Nên dùng `count(l.*)` hoặc truy vấn con tổng hợp log trước rồi nối để làm ý định rõ ràng.

**C29 · Cần làm rõ · Truy vấn lịch sử không kiểm tra liên tục số phiên bản**

Phụ lục 5 chỉ phát hiện hơn năm dòng, số trùng hoặc số nhỏ hơn 1. Một lịch sử có các số 1, 3, 5 vẫn qua ba điều kiện. Hội đồng sẽ hỏi số phiên bản thiếu có được phép không. Nếu yêu cầu liên tục, bổ sung kiểm tra khoảng số hoặc nói rõ thiết kế chỉ yêu cầu duy nhất và dương, không yêu cầu không có lỗ hổng.

**C30 · Cần làm rõ · Truy vấn đối chiếu bản mới nhất chưa xác nhận tệp vật lý và trạng thái cạnh tranh**

Đoạn cuối đã thừa nhận phải đối chiếu thêm tệp vật lý và thời điểm cập nhật. Cần nêu truy vấn chạy trong snapshot nào, xử lý thế nào khi phiên bản mới được ghi đồng thời và hành động sửa chữa là gì. Nếu không có cơ chế khóa hoặc snapshot nhất quán, kết quả chỉ là danh sách ứng viên cần điều tra, không phải kết luận sai lệch.

Phạm vi đã xem từ trang vật lý 65 đến 94 trong Word và PDF. Đã đối chiếu các benchmark tìm kiếm, benchmark thống kê, mã `backend/app/services/evidence_search.py`, `backend/app/jobs/scheduler.py`, cùng các tài liệu vòng đời và phiên bản trong repo. Không chỉnh sửa báo cáo gốc.

## Kết luận

1. **Trang 76 và tài liệu benchmark** Vì sao bộ thử có 30 tài liệu nhưng lần đo chỉ có 28 đoạn đã tạo vector? Hai tài liệu hoặc các đoạn còn thiếu có được loại khỏi mẫu tính Hit@5 không? Nhóm cần chỉ ra danh sách mẫu và giải thích mẫu số 48 câu có tương ứng với cùng tập dữ liệu hay không.

2. **Trang 76 và trang 77** Bảng 43 cho thấy hybrid đạt 48/48 câu có đáp án, còn Bảng 44 cho phần đánh giá riêng hybrid chỉ đạt 21/24. Nhóm có thể khẳng định điều gì ngoài việc kết quả tổng hợp có chứa phần hiệu chỉnh? Trả lời an toàn là chưa có bằng chứng hybrid tốt hơn trên 24 câu đánh giá riêng.

3. **Trang 76** Độ trễ p50 129,25 ms của hybrid đã bao gồm tạo embedding chưa? Báo cáo nói vector câu hỏi đã lưu nên chưa bao gồm thời gian gọi mô hình. Nhóm cần trình bày đây là retrieval-only latency và chưa phải thời gian người dùng chờ end-to-end.

4. **Trang 67 và benchmark trong repo** CTE `visible` ở nhánh vector có loại tài liệu công khai bằng `NOT coalesce(d.is_public,false)`, trong khi mô tả hệ thống có kho học liệu công khai. Nhánh tìm kiếm nào cho phép người đọc truy cập tài liệu công khai và ba nhánh có cùng chính sách quyền không? Nhóm cần xác minh bằng test quyền đối với tài liệu công khai, cá nhân và nhóm.

5. **Trang 79** Chênh lệch giữa C 8,277 ms và B 8,227 ms chỉ là 0,050 ms. Có thể kết luận chọn hàm PostgreSQL vì quản trị công thức và tranh chấp, nhưng không nên gọi C nhanh hơn B. Nhóm cần nói rõ lợi ích đo được chủ yếu đến từ xử lý theo lô so với A.

6. **Trang 79 và 80** Hai phép đo dùng môi trường khác nhau gồm PostgreSQL 18.6 với Unix socket ở bảng 47 và PostgreSQL 18.7 qua localhost với psycopg2 ở bảng 48. Vì sao số liệu không được gộp? Trả lời là bảng 48 chỉ xác nhận tích hợp độc lập, không dùng để tính phần trăm cải thiện của bảng 47.

7. **Trang 82** Ca rollback quan sát lúc lịch sử đã bị xóa rồi mới rollback có được đọc từ kết nối khác không? Nếu chỉ đọc trong cùng giao dịch thì chưa chứng minh người dùng khác không thấy trạng thái trung gian. Nhóm cần xác minh isolation level và bổ sung kiểm thử kết nối thứ hai nếu muốn khẳng định tính nguyên tử bên ngoài.

8. **Trang 82 đến 83 và trang 90** `favorites` đang được dùng như bản ghi tham chiếu để tạo lỗi khóa ngoại nhưng phụ lục lại ghi “đánh dấu yêu thích” là phần việc. Đây là tính năng đã làm hay chỉ là dữ liệu ràng buộc thử nghiệm? Theo phạm vi đã xác nhận, phải trả lời đây không phải chức năng nghiệm thu và bỏ mô tả chức năng khỏi báo cáo.

9. **Trang 74 đến 75** Bảng 42 chỉ có năm lần đo và trung vị. Các lần đo được chạy theo thứ tự nào, cache trình duyệt có bật không, và độ dao động ra sao? Nhóm cần cung cấp min–max hoặc dữ liệu gốc rồi giới hạn kết luận ở bộ dữ liệu và điều kiện thử đã nêu.

10. **Trang 86 và 94** Kết luận nói phiên bản và khóa dòng “ngăn” ghi đè, nhưng phụ lục 5 chỉ kiểm tra metadata và không đọc tệp vật lý. Nhóm cần giới hạn kết luận thành đã kiểm tra xung đột phiên bản và đối chiếu đường dẫn mã băm trong cơ sở dữ liệu, chưa chứng minh tệp trên đĩa luôn nguyên vẹn.

11. **Trang 78** Kết quả GIN 0,092 ms và 0,067 ms là trung vị của bao nhiêu lần đo, có `EXPLAIN ANALYZE` chứng minh kế hoạch dùng GIN hay không? Nhóm cần nêu điều kiện truy vấn, cache nóng, kích thước chỉ mục và không suy rộng từ hai truy vấn khớp 1% dữ liệu.

12. **Trang 93 đến 94** Truy vấn đối chiếu log và lịch sử trả về gì khi một tài liệu được cập nhật đồng thời hoặc khi lịch sử có các số 1, 3, 5? Nhóm cần nói rõ đây là truy vấn phát hiện ứng viên, không phải kết luận tự động rằng dữ liệu sai, và xác nhận thiết kế có yêu cầu số phiên bản liên tục hay chỉ yêu cầu duy nhất và dương.
