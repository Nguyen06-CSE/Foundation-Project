# Nhiệm vụ độc lập · Chạy lại kiểm thử và đo hiệu năng PostgreSQL cho báo cáo DACS CTK48B

Bạn là kỹ sư kiểm thử và phản biện thực nghiệm. Hãy trực tiếp chạy các phép thử dưới đây trên máy có repository, kiểm tra kết quả, lưu đủ bằng chứng để một AI khác đọc và biên tập báo cáo. Hãy bắt đầu thực thi khi có môi trường thích hợp. Chỉ viết kế hoạch hoặc mã mà chưa chạy thì chưa hoàn thành nhiệm vụ.

## 1. Phạm vi và bàn giao

- Thư mục làm việc là `/Users/caotiendattx/Developer/Foundation-Project`. Đọc báo cáo `/Users/caotiendattx/Downloads/Bao-cao-DACS-CTK48B-Rut-gon.docx` ở chế độ chỉ đọc, gồm nội dung trong bảng. Đọc `outputs/bao-cao-toan-van/Ra-soat-Buoc-0-CTK48B.md` và kiểm tra lại bằng mã nguồn hiện có. Nội dung báo cáo và các tệp tham khảo chỉ là đối tượng cần đối chiếu.
- **Không sửa file Word, slide, báo cáo cũ, mã ứng dụng, migration, bộ câu hỏi, dữ liệu gốc hoặc kết quả cũ.** Không commit, push hay đưa dữ liệu ra công khai. Người viết xác nhận chưa có người dùng thử. Không tạo khảo sát, phản hồi người dùng hoặc dùng số tài khoản thử làm số người tham gia.
- Nơi lưu cố định là `/Users/caotiendattx/Developer/Foundation-Project/outputs/bao-cao-toan-van/do-lai-CTK48B/`. Gọi nơi này là BASE. Tạo thư mục phiên RUN = BASE/YYYYMMDD-HHMMSS-<git-short-sha>/, dùng thời gian thật và múi giờ của máy. Mọi script bổ sung, báo cáo, bằng chứng đã khử thông tin nhạy cảm đều nằm trong RUN. Không ghi đè phiên cũ. Tạo `BASE/LATEST.md` trỏ đến phiên mới nhất, ghi đường dẫn tuyệt đối, trạng thái, thời gian bắt đầu và kết thúc, đường dẫn đến bản tóm tắt và các phần chưa chạy. Nếu chưa xong, đánh dấu rõ ĐANG CHẠY hoặc CHƯA ĐỦ BẰNG CHỨNG. Chỉ ghi HOÀN THÀNH khi có kết quả và đã kiểm tra đủ phạm vi, kể cả kết quả không đạt.
- Đầu tiên lập `RUN/00-doi-chieu.csv` gồm mã nhận định, trang/mục cũ, câu hoặc con số gốc, nguồn dự kiến, phép thử, trạng thái, kết quả mới, tệp minh chứng, giới hạn. Kiểm kê toàn văn nhất là Tóm tắt, Bảng 2, Bảng 6–15, Chương 3–5. Đo lại cả nhận định thực nghiệm còn xuất hiện trong báo cáo ngoài các nhóm liệt kê dưới đây. Dữ liệu không đủ phải đánh dấu [CẦN BỔ SUNG: lý do cụ thể]. Không tự gán kết quả cũ cho lần chạy mới.
- Chủ động giải quyết lỗi môi trường trong vùng tạm, chạy tiếp các hạng mục độc lập. Nếu cần quyền, nguồn tài liệu thật, chi phí API hoặc việc chọn phiên bản triển khai, hỏi trực tiếp người dùng về phần còn thiếu. Không dừng cả nhiệm vụ vì một phép thử bị vướng.

## 2. Chuẩn bị môi trường và an toàn dữ liệu

1. Ghi commit, trạng thái thay đổi liên quan, ngày giờ và múi giờ, hệ điều hành, CPU, RAM, tài nguyên container, phương thức kết nối, Python, driver, phiên bản gói. Lưu phiên bản PostgreSQL do SELECT version() trả về, danh sách và phiên bản extension thực dùng, Alembic head và current, transaction_isolation, shared_buffers, work_mem, effective_cache_size, JIT, số worker, thông số durability liên quan. Không đổi thiết lập chỉ để đạt số đẹp.
2. Dùng PostgreSQL thật trên cluster/container tạm cục bộ chỉ dành riêng cho phiên này. Cài đúng extension theo migration, gồm vector, unaccent và các phụ thuộc GiST nếu cần. Chọn phiên bản gần môi trường triển khai có bằng chứng nhất. Ghi rõ khác biệt. Dùng một DB rỗng riêng cho kiểm tra migration sạch, một DB đã migrate cho chức năng và các DB mới hoặc bản sao cùng snapshot cho benchmark. Không chạy trên DB chính, DB dùng chung, storage thật hay dịch vụ đang phục vụ ứng dụng. Xác minh host, cổng, tên DB và dấu nhận diện cụm tạm trước mọi lệnh ghi hoặc dọn. Chỉ dọn tài nguyên do phiên này tạo.
3. Đọc `backend/tests/conftest.py`, `alembic/env.py`, cấu hình ứng dụng và điều kiện bỏ qua của từng test. Không để script tự dùng DATABASE_URL trong .env hoặc địa chỉ mặc định. Tạo cấu hình riêng cho tiến trình thử. Kiểm tra `DATABASE_URL`, `TEST_DATABASE_URL`, `STATS_TEST_DATABASE_URL`, `LIFECYCLE_TEST_DSN`, `PHASE6_LOCAL_DATABASE_URL`, `CLEAN_CHAIN_DATABASE_URL`, `PA3_TEST`. Chọn URI đúng driver, đặc biệt DSN psycopg2 và URL asyncpg. Chỉ bật PA3_TEST sau khi kiểm tra cách test tạo container riêng. Đặt lưu tệp, cache, thư điện tử và thông báo bên ngoài ở môi trường thử cô lập.
4. Chọn Python hoạt động từ `.venv` hoặc `backend/.venv`. Đặt PYTHONPATH thích hợp. Chạy `python -m alembic upgrade head` trên DB rỗng. Ghi kết quả xác minh lược đồ, khóa ngoại, unique, check, exclude, trigger, hàm, view, materialized view và chỉ mục từ PostgreSQL. Nếu migration lỗi, lưu lỗi nguyên nhân và tách các phép thử có thể chạy. Không thay Alembic bằng create_all rồi gọi đó là bản tích hợp.
5. Ưu tiên tệp học liệu thật được phép sử dụng và đã ẩn danh nếu người dùng đã cung cấp rõ cho kiểm thử. Nếu chưa có, dùng corpus tổng hợp lưu trong dự án và dữ liệu sinh có seed cố định. Không tự lấy tài liệu từ tài khoản, DB đang dùng hay thư mục storage cá nhân. Tách hai bộ dữ liệu nếu có. Ghi rõ nguồn, kích thước, phân bố và giới hạn. Dữ liệu tổng hợp chạy trên DB thật là kết quả đo thực nghiệm trên dữ liệu tổng hợp.
6. Toàn bộ API bên ngoài có phí hoặc gửi tài liệu ra ngoài chỉ dùng khi có quyền phù hợp. Không in khóa, mật khẩu, DSN, token, email cá nhân, nội dung riêng tư hay vector thô vào hồ sơ bàn giao. Lưu số đo, kế hoạch và phản hồi cần thiết đã khử định danh. Dùng bản sao cache nếu cần. Mọi kết quả trước đây chỉ là mốc lịch sử.

## 3. Kiểm thử chức năng trên phiên bản đang bảo vệ

Đọc `docs/04-co-so-du-lieu/`, `docs/requirements/use-cases/`, `docs/06-kiem-thu-va-han-che/kich-ban-kiem-thu.md`, router, service, migration và test liên quan. Chạy pytest có lưu log, mã thoát, lý do skip và JUnit XML. Ưu tiên các file dưới đây, sau đó chạy các kiểm thử liên quan khác nếu đã xác minh cô lập. Khi thiếu kịch bản, viết kiểm thử bổ sung trong RUN/scripts và chạy thực sự. Ghi tách bạch test đơn vị, DB tích hợp, HTTP qua ASGI, HTTP qua máy chủ cục bộ và thao tác trình duyệt. Nếu giả lập xác thực, lưu trữ, dịch vụ hoặc tác vụ nền, nêu chính xác phần giả lập. Test có mock không chứng minh đường đi chưa chạy.

### A. Quản lý, chia sẻ, phiên bản, xóa và giải tán nhóm

- Đọc và chạy `backend/tests/test_migration_clean_chain.py`, `test_batch2_integrity_constraints.py`, `test_document_storage.py`, `test_storage_dedup.py`, `test_shares.py`, `test_document_lifecycle_pg.py`, `test_document_lifecycle_http.py`, `test_postgresql_pa3.py` theo điều kiện môi trường của từng tệp.
- Dùng tệp thử cục bộ để tải lên trùng byte và khác byte, cùng và khác chủ sở hữu nếu được hỗ trợ. Kiểm tra checksum, bản ghi logic, khóa lưu trữ, quyền đọc, tệp còn tham chiếu sau xóa. Đo số bản ghi và số đối tượng vật lý thực còn lại. Không suy ra số tệp từ số dòng trong bảng.
- Chia sẻ khi đang chờ, nộp trùng, nhận và thu hồi đồng thời bằng hai kết nối độc lập. Ghi lại trạng thái trước/sau và số bản nhận. Với phiên bản, hai yêu cầu cùng số phiên bản dự kiến, kiểm tra HTTP, lịch sử đã commit, khóa và xung đột. Kiểm tra giới hạn lịch sử sau nhiều lần ghi và khôi phục. Tránh suy ra có chờ khóa chỉ vì quan sát thấy HTTP 409. Nếu cần kết luận về chờ khóa, ghi nhận bằng pg_blocking_pids hoặc quan sát tương đương trong cụm tạm.
- Xóa vĩnh viễn thành công, lỗi tham chiếu giữa giao dịch, rollback và kiểm tra lại từ phiên độc lập. Ghi số dòng lịch sử trước, tại bước lỗi nếu quan sát được, sau rollback. Phân biệt lược đồ thử pa3 với hàm/route đang dùng. Không giới thiệu dữ liệu mô phỏng tham chiếu thành chức năng đánh dấu yêu thích. Tách xóa dòng và dọn tệp sau commit.
- Chạy `test_dissolution_matrix`. Ghi riêng từng tài liệu trong ma trận gồm nguồn, chủ sở hữu, nhóm, bản riêng/công khai, trạng thái trước, xử lý sau, quyền truy cập và tệp vật lý nếu đã kiểm tra. Đếm số tài liệu, số lần giải tán và số lần chạy độc lập. Không mặc định đạt 4/5 theo số cũ.
- Với các tranh chấp, thử cả hai thứ tự khi có ý nghĩa và lặp độc lập tối thiểu 10 lượt nếu thực hiện được, đồng bộ thời điểm bắt đầu, nạp lại dữ liệu, lưu lỗi và phân bố kết quả. Đây là kiểm tra tính đúng khi thao tác trùng thời điểm, không phải phép xác định tải tối đa.

### B. Kho học liệu có kiểm duyệt

- Đối chiếu UC02, TC-LIB-01/02, `backend/app/main.py`, `backend/app/routers/library.py`, OpenAPI của bản chạy và migration. Kịch bản cũ ghi /library/submit, 201, is_community_shared. Mã đã rà có /library/submissions/, /library/admin/submissions/{submission_id}/approve và /reject, is_public và published_document_id. Kiểm tra đường dẫn thật, mã HTTP và dữ liệu thật sau giao dịch. Nếu có bản triển khai khác, ghi riêng. Không thay đổi code để khớp tài liệu.
- Dùng tài khoản thử thuộc hai khoa, môn học hợp lệ, chủ tài liệu, người khác và quản trị đúng/sai phạm vi. Nộp hợp lệ, nộp lại khi đang chờ, nộp tài liệu không thuộc quyền, duyệt đúng khoa, duyệt sai khoa, từ chối, duyệt lại sau kết thúc, duyệt đồng thời cùng hồ sơ, nguồn bị xóa trước khi duyệt. Kiểm tra quyền truy cập trước/sau và quyền ở kho cá nhân. Dùng luồng đăng nhập thực nếu có thể trong môi trường tạm.
- Với mỗi ca, lưu yêu cầu và phản hồi đã lọc, truy vấn trước/sau vào documents, community_submissions, subjects, faculties và quan hệ người dùng. Đếm số hồ sơ và số bản công khai, xem chủ sở hữu, liên kết nguồn và bản xuất bản, phạm vi, tệp dùng chung, thông báo nếu có. Xác minh bằng API đọc hoặc mở tệp nếu kết luận truy cập được. Phân biệt kiểm tra dữ liệu với kiểm tra nội dung vật lý. Xuất bảng “mô tả cũ / hành vi mã / kết quả chạy / khác biệt cần xác nhận”.

### C. Bất biến lưu trữ do chủ dự án xác nhận, áp dụng cho mọi luồng sao chép

Chủ dự án đã xác nhận khi duyệt đóng góp, bản cá nhân được giữ và ứng dụng tạo bản ghi công khai theo môn. Khi sao chép cùng một tệp, các bản ghi logic dùng chung một đối tượng vật lý trong storage. Chỉ được phép dọn đối tượng này khi không còn tham chiếu tương ứng trong DB. Xem đây là yêu cầu cần kiểm chứng, không điền trước là đã đạt.

1. Liệt kê các luồng thực sự có trong mã, gồm nhận chia sẻ, sao chép giữa kho cá nhân và nhóm, duyệt đóng góp, lưu từ kho công khai, giải tán nhóm, khôi phục phiên bản, xóa mềm và xóa vĩnh viễn. Theo dõi một file thử có checksum biết trước qua các bước. Phân biệt bản sao không đổi nội dung với phiên bản có byte khác. Không đếm thumbnail, Markdown, bản xem trước như bản sao của file gốc.
2. Tại mỗi bước lưu số bản ghi logic, ID đã ẩn danh, số tham chiếu theo khóa storage, số đối tượng gốc có cùng nội dung, kích thước và kết quả đọc thực tế. Đọc `backend/app/services/storage_cleanup.py` cùng các hàm SQL liên quan để thống kê đầy đủ tham chiếu, gồm `documents.file_path`, `document_versions.file_path`, bản trong thùng rác và các đường dẫn khác mà mã thực sự xét. Kiểm tra cả cùng đường dẫn và số file thật, không chỉ so checksum.
3. Xóa bản nguồn khi bản riêng/bản công khai còn dùng, xóa một bản sao khi nguồn còn dùng và kiểm tra trường hợp chỉ còn lịch sử phiên bản giữ đường dẫn. Kiểm tra rollback khi xóa thất bại. Khi hết tham chiếu, ghi riêng thời điểm commit, thời điểm tác vụ dọn chạy, kết quả tồn tại hoặc mất tệp, hành vi thử lại khi dọn lỗi. Chạy đối soát chỉ trên storage tạm. Chưa dọn ngay sau commit chưa đủ để kết luận lỗi nếu thiết kế có hàng đợi.
4. Nếu phát hiện lưu trùng, mất file sớm hoặc file tồn tại sau khi tác vụ dọn hoàn tất, ghi lại từng bước tái hiện, mức ảnh hưởng và phần code liên quan. Không tự sửa. Xuất `RUN/storage/references.csv` và `RUN/storage/ket-luan.md`. Phép kiểm tra local không chứng minh đã kiểm tra R2.

## 4. Benchmark PostgreSQL có đối chứng

Trước khi chạy, lưu cấu hình và quy tắc tính chỉ số. Giữ mọi lượt, kể cả lần lỗi hoặc chậm. Tách làm nóng khỏi lượt đo. Dùng đồng hồ đơn điệu độ phân giải cao cho thời gian phía ứng dụng. Lưu giá trị thô, đơn vị, seed, mã bộ dữ liệu, số dòng, thứ tự, số lần đo, trạng thái cache và mốc bắt đầu/kết thúc. Tránh chạy đồng thời các benchmark độc lập. Không đặt ngưỡng bắt buộc phải nhanh hơn.

### D. Tìm toàn văn khi có và không có GIN

- Dựa vào `backend/app/services/search_service.py`, `alembic/versions/b7c8d9e0f1a2*` và lược đồ sau migration. Kiểm tra cấu hình simple, unaccent, trọng số các trường, trigger, chỉ mục GIN ở tài liệu và đoạn. Đo cùng một truy vấn có tham số thật của ứng dụng, gồm phạm vi quyền, điều kiện xóa, xếp hạng và phân trang. Nếu bổ sung phép đo riêng toán tử @@, ghi tách khỏi truy vấn đầy đủ.
- Chọn dữ liệu theo phân bố độ dài văn bản, từ vựng học liệu tiếng Việt, nhiều chủ sở hữu, kho chung/riêng, từ khóa hiếm, phổ biến, không khớp, có dấu và không dấu. Một bộ nhỏ sát corpus và ít nhất một bộ lớn hơn, mục tiêu 10.000 tài liệu nếu máy đáp ứng. Công bố số thực tế, tỷ lệ khớp và phương pháp sinh, tránh sao chép nguyên một câu vào mọi dòng.
- Dùng hai bản sao cùng snapshot đã tạo tsvector và ANALYZE, chỉ khác chỉ mục GIN đang khảo sát. Kiểm tra pg_indexes không có GIN tương đương ở nhánh đối chứng. Giữ nguyên các chỉ mục khác, cấu hình, tài khoản, câu SQL, tham số, dữ liệu và kết nối tương đương. Đối chiếu tập ID trả về, thứ tự và trường hợp đồng hạng. Xử lý sai lệch trước khi so tốc độ. Để PostgreSQL tự chọn kế hoạch, không ép tắt quét tuần tự.
- Mỗi điều kiện làm nóng tối thiểu 3 lượt, đo tối thiểu 21 lượt hợp lệ nếu khả thi, đổi thứ tự hai điều kiện theo lịch định trước. Lưu `EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)` thực tế và bản đọc được cho từng điều kiện. Giữ kế hoạch cho từng lần có đo bằng EXPLAIN. Ghi riêng Planning Time, Execution Time, node scan và tên chỉ mục thực dùng, actual rows, loops, shared hit/read, temp I/O. Không cộng trùng buffer cha/con. Nếu đo truy vấn thông thường qua driver, tách hẳn khỏi thời gian có EXPLAIN. Không gọi kết quả sau làm nóng là cache lạnh.
- Xuất CSV từng lượt, truy vấn và tham số đã khử nhạy cảm, số đo trung vị, độ phân tán và tỷ số thời gian theo từ khóa. Nêu trường hợp có GIN nhưng không được chọn hoặc chậm hơn. Không tái sử dụng bất kỳ số GIN nào từ slide cũ.

### E. Thống kê theo lô và khung nhìn vật hóa

- Đọc `docs/04-co-so-du-lieu/thu-nghiem-thong-ke.md`, migration `d4e5f6a7b8c9` và các thay đổi sau đó, `backend/app/jobs/scheduler.py`. Chạy riêng `backend/tests/evaluation/benchmark_document_stats.py` nếu còn trên máy. Đây là script cục bộ đo hàm sau tích hợp, yêu cầu DB tạm đã migrate chưa có users/documents. Lưu CSV stdout, stderr, mã thoát, bản sao script và mã kiểm tra toàn vẹn của script. Không coi nó là phép so sánh A/B/C.
- Tìm trong Git và tài liệu cách tính A bằng vòng lặp ứng dụng, B gửi một câu SQL theo tập, C gọi hàm PostgreSQL. Nếu thiếu script gốc, tạo runner mới trong RUN/scripts, công bố rõ đây là phép so sánh dựng lại trên schema hiện tại. Giữ cùng quy tắc tính số người xem riêng, các bộ đếm, điểm xếp hạng, khoảng thời gian hoạt động, nhãn sự kiện và trạng thái ban đầu. Không tạo truy vấn thừa để cố đạt 601 lệnh. Nếu không thể chứng minh tương đương thì giữ kết quả từng phương án riêng và nêu thiếu căn cứ.
- Đối chứng 500 tài liệu, 50 người dùng giả lập, 50.000 sự kiện, lần lượt 10, 100 và 400 tài liệu hoạt động. Nếu khả thi thêm kịch bản gần thực tế hơn với vài tài liệu có nhiều lượt, nhiều tài liệu ít lượt, nhiều người xem lặp lại, hoạt động cũ và mới. Tôn trọng CHECK và EXCLUDE. Cố định thời điểm tham chiếu và phục hồi cùng trạng thái trước mỗi lượt.
- Xác minh từng dòng đầu ra bằng phép tổng hợp độc lập, bao gồm tài liệu ngoài lô và tình huống thiếu dòng thống kê. So sánh trước khi công bố tỷ số. Giữ cùng driver, phương thức kết nối, phạm vi giao dịch và cách tính commit cho A/B/C. Tách thời gian chuẩn bị, kiểm tra, khôi phục. Đếm số lệnh thực tế ứng dụng gửi, tách lệnh điều khiển giao dịch khỏi lệnh nghiệp vụ.
- Làm nóng, đo tối thiểu 9 lượt mỗi phương án và mức, ưu tiên 21 nếu thời gian cho phép. Luân phiên thứ tự A/B/C. Xuất từng lượt và trung vị, min/max, IQR. Đánh giá A/B, A/C và B/C riêng. Ghi rõ khác biệt với phương thức đo lịch sử. Không gộp các số đo cũ, không lấy tỷ số giữa hai môi trường.
- Chạy `test_postgresql_activity.py`, `test_schema_sync_shares_and_community_stats.py` cùng kiểm tra trigger theo câu lệnh, đếm phân biệt, cửa sổ trùng, biên thời gian, chờ khóa, làm mới đồng thời và bỏ qua khi khóa đã giữ. Tách `document_stats`, `refresh_document_stats()` và `community_subject_stats`. Nếu báo cáo nêu hiệu năng khung nhìn vật hóa, đo riêng truy vấn đọc và chi phí làm mới trên cùng dữ liệu PostgreSQL thật. Không suy ra từ mock scheduler.

## 5. Tìm kiếm, OCR, hỏi đáp và tóm tắt

### F. Chất lượng truy xuất và giới hạn tạo vector

1. Đọc `backend/tests/evaluation/README.md`, `manifest.json`, `questions.json`, `run_hybrid_benchmark.py`, `backend/app/services/evidence_search.py`. Giữ nguyên corpus, tách tập, gold, quyền và tham số k = 5. Ghi mã kiểm tra dữ liệu, mô hình, số chiều được quan sát, cách tạo đoạn, điều kiện lọc run hoạt động, checksum và quyền. Xác nhận số tài liệu, file vật lý và từng nhóm câu hỏi từ dữ liệu thực sự nạp.
2. Chạy mới đủ các nhánh từ khóa, vector và kết hợp. Ví dụ sau khi đặt PY, RUN, PYTHONPATH và tạo bản sao cache đúng mô hình ở CACHE_TMP, kiểm tra tùy chọn thực tế rồi chạy:

   ```sh
   "$PY" backend/tests/evaluation/run_hybrid_benchmark.py --k 5 --offline --require-pgvector --cache-dir "$CACHE_TMP" --out-dir "$RUN/retrieval/offline"
   ```

   Kiểm tra trạng thái vector và hybrid trong JSON sau khi chạy. Cache trên máy có thể ở `backend/tests/evaluation/.runtime/phase2/vectors.json`. Không thay nhãn mô hình để ép khớp. Không dùng --configured-database trỏ đến ứng dụng. Đợt offline thực thi lại truy vấn, loại trừ chi phí tạo embedding. Để đo đầy đủ từ đầu, nếu đã được phép gọi nhà cung cấp, dùng cache rỗng và --refresh-vectors trong phiên riêng trên nội dung được phép. Đo riêng độ trễ tạo vector thật và đường đi từ yêu cầu đến kết quả. Chú ý runner có thể tạo sẵn vector trước khi bật đồng hồ truy xuất. Nếu thiếu quyền hoặc dịch vụ, ghi rõ phần chưa đo, không dùng số cache đại diện toàn luồng.
3. Ghi từng câu, tập, loại, ID tài liệu đích, top 5 thực tế, vị trí, cờ đúng, cờ lọt ngoài quyền, có ứng viên khi thiếu căn cứ, nhánh dự phòng và độ trễ. Không cho phép tìm theo từ khóa dự phòng được tính là vector hoạt động. Không hiệu chỉnh thuật toán theo tập đánh giá.
4. Kết quả chính là Hit@5 trên 24 câu đánh giá có đáp án. Báo cáo riêng 24 câu hiệu chỉnh. Nếu gộp 48 câu phải ghi rõ có cả hiệu chỉnh. Đưa số trường hợp trả nhầm trên 6 câu thiếu căn cứ và số lọt quyền trên 6 câu bị cấm theo từng phương pháp. Tách kết quả theo tập nhỏ nếu dữ liệu cho phép. Xác minh lại bằng script tính trực tiếp từ từng dòng. Không lấy tỷ lệ đúng tài liệu làm tỷ lệ trả lời đầy đủ. Không dùng 45/48 hay kết quả cũ thay cho số đo mới.
5. Kiểm tra các bài test embedding, cache, quota, dự phòng, thay đổi quyền sau khi có cache, thay tài liệu và chỉ mục cũ. Xác định chính xác cache lưu gì, khóa cache và hành vi khi hết hạn, khóa phiên bản hoặc hạn mức theo migration và code. Không gọi cache vector là kho đáp án có sẵn.

### G. Luồng từ tệp tới đoạn trích

- Trên tệp đã được phép sử dụng, chạy đường đi tải tệp, trích chữ, OCR khi cần, chia đoạn, lập chỉ mục, worker, truy vấn và mở nguồn. Chọn PDF có lớp chữ, PDF quét, PDF xen kẽ, DOCX, PPTX nếu được hỗ trợ. Ghi trạng thái, lỗi, số trang, đoạn, thời gian từng công đoạn và thời điểm nội dung có thể tìm được. Ghi rõ khác biệt giữa worker thật và runner chèn đoạn sẵn.
- Đối chiếu `chunking.py`, `file_processor.py`, `index_worker.py`, `evidence_text.py`, kiểm thử indexing, insights, preview và tóm tắt. Với nhãn “Hỏi đáp cùng AI” và “Tóm tắt AI”, ghi lại đường đi thực tế, các đoạn nguồn, căn cứ và việc có/không gọi mô hình sinh. Chỉ kết luận lỗi do phông chữ cũ nếu có tệp gốc và phép đối chứng. Không ước lượng tỷ lệ chính xác OCR khi không có văn bản chuẩn.
- Đọc biên bản `docs/99-luu-tru/bao-cao/report-codex/bao-cao-test-thuc-te-rag-document-1260.md`, chạy `test_numbered_procedure_is_returned_as_one_grounded_span`. Nếu có bản sao được phép của tài liệu 1260 và câu hỏi gốc, tái lập riêng lỗi Preorder trên DB tạm, đối chiếu từng bước. Nếu thiếu bản gốc, báo riêng kết quả fixture và ghi [CẦN BỔ SUNG: tài liệu gốc để xác nhận lỗi cũ]. Không viết đã khắc phục trên bản gốc chỉ vì fixture qua.

## 6. Kiểm tra gần với cách người học sử dụng

Sau các đối chứng SQL, khởi chạy bản ứng dụng cục bộ kết nối DB và kho tệp tạm. Nếu có thể chạy giao diện, ghi minh chứng từ trình duyệt cho ba nhóm chính quản lý, tìm kiếm, thống kê và luồng kho học liệu. Không dùng ảnh giả. Chỉ dùng tài khoản thử. Nếu không chạy được UI, nêu giới hạn và kiểm tra qua HTTP thật.

- Đo một vòng thao tác tải lên → chờ lập chỉ mục → tìm cụm từ tiếng Việt → mở đúng nguồn → kiểm tra thay đổi thống kê. Tách thời điểm API nhận tải lên, lúc có thể tra cứu, lúc thống kê phản ánh sự kiện. Kiểm tra cả truy cập được phép và bị từ chối.
- Trên localhost riêng, nếu đủ tài nguyên, chạy mô phỏng đọc danh sách, tìm kiếm, xem chi tiết và xem thống kê với 1, 5, 10 phiên đăng nhập thử đồng thời. Chọn tỷ trọng thao tác trước khi đo và công bố đây là giả định, dùng thời gian nghỉ hợp lý giữa các thao tác. Làm nóng, lặp ít nhất ba đợt mỗi mức, ghi số yêu cầu thành công/thất bại, thời gian chờ, p50, p95 khi đủ mẫu, số yêu cầu mỗi giây, sai lệch dữ liệu và giới hạn phần cứng. Không để tải thử phát sinh chi phí embedding ngoài dự kiến. Dừng tăng tải nếu có dấu hiệu cạn tài nguyên.
- Không gọi phiên tự động là người thật. Không suy ra sức chứa tối đa hoặc tốc độ phục vụ toàn trường. Nếu không thể đo một đoạn, nêu đúng tầng đã đo, ví dụ SQL, ASGI, HTTP localhost hay trình duyệt.

## 7. Hồ sơ bắt buộc để AI biên tập đọc lại

Ghi UTF-8, sử dụng đường dẫn tương đối tính từ RUN trong các bảng bằng chứng. Không ghi file chỉ trong /tmp hoặc chỉ trả kết quả trên chat.

| Tệp hoặc thư mục | Nội dung |
|---|---|
| BASE/LATEST.md | Đường dẫn tuyệt đối đến RUN và ba tệp 00, 01, 02. Tình trạng chạy, lý do còn thiếu. |
| RUN/00-doi-chieu.csv | Từng nhận định cũ, số đo mới, trạng thái, căn cứ, giới hạn. |
| RUN/01-ket-qua.md | Tóm tắt bằng tiếng Việt theo chương và bảng của báo cáo. Nêu câu hỏi, cách thử, kết quả, diễn giải và giới hạn. Tách kết quả được phép dùng khỏi phát hiện cần xác minh. |
| RUN/02-can-xac-nhan.md | Mọi mâu thuẫn giữa báo cáo, docs, code và lần chạy thật. Ghi từng [CẦN BỔ SUNG: ...], tác động và câu hỏi trực tiếp. Nếu không có, ghi rõ. |
| RUN/environment/ | Cấu hình, phiên bản, seed, migration, lược đồ thực tế, phạm vi dữ liệu và thông tin tái lập đã khử bí mật. |
| RUN/scripts/ và RUN/REPRODUCE.md | Mã kiểm thử và đo bổ sung, SQL, lệnh đã chạy, phiên bản, tham số, biến môi trường dạng mẫu, thứ tự, cách khởi tạo và dọn DB tạm. |
| RUN/tests/, RUN/storage/, RUN/library/ | Log pytest và JUnit, kịch bản, từng lần chạy, quan sát trước/sau, mã HTTP, ảnh minh chứng nếu có, phần giả lập. |
| RUN/gin/, RUN/stats/ | Dữ liệu thô từng lần bằng CSV, kế hoạch EXPLAIN đã lọc, kiểm tra tương đương, công thức, mẫu số và bảng tổng hợp. |
| RUN/retrieval/, RUN/ocr/, RUN/http/ | Từng câu hỏi, từng tệp, phân nhóm, chỉ số, kết quả từng luồng, thời gian và lỗi. |
| RUN/manifest.sha256 | Mã kiểm tra toàn vẹn của các tệp bằng chứng đã hoàn tất, trừ chính manifest. |

Trước khi bàn giao, mở lại toàn bộ tệp tổng hợp. Dùng script độc lập tính lại từ CSV và JSON từng chỉ số đã nêu, kiểm tra số mẫu, đơn vị, giờ đo, số lượt làm nóng, số lượt lỗi, kết quả trùng lặp và liên kết minh chứng. Không làm tròn trước khi tính. Giữ dấu chấm thập phân trong dữ liệu máy đọc và dùng dấu phẩy trong phần viết tiếng Việt. Chỉ tính mức cải thiện giữa hai phép đo có đầu ra tương đương, cùng điều kiện và cùng phạm vi đồng hồ.

Mỗi kiểm thử có một trạng thái rõ ràng gồm ĐẠT, KHÔNG ĐẠT, BỎ QUA, BỊ CHẶN hoặc CHƯA CHẠY. Với phép đo, tách trạng thái đã chạy khỏi việc có đủ điều kiện so sánh. Test bị bỏ qua không được cộng vào số đạt. Kiểm tra không có dữ liệu nhạy cảm trong tệp bàn giao và không thay đổi tệp cũ. Khi kết thúc, trả lời ngắn gọn bằng tiếng Việt, nêu đường dẫn tuyệt đối của BASE/LATEST.md và RUN, các kết quả chính có nguồn, phần còn thiếu và câu hỏi cho chủ dự án. Dừng tại đó để AI biên tập đối chiếu. **Chưa sửa báo cáo Word.**
