import fs from 'node:fs/promises';
import { FileBlob, SpreadsheetFile } from '@oai/artifact-tool';

const outDir = '/Users/caotiendattx/Developer/Foundation-Project/outputs/wbs-2026-12-09';
await fs.mkdir(outDir, { recursive: true });

function copyStyle(sheet, sourceRow, destRow, cols) {
  sheet.getRange(`A${sourceRow}:${cols}${sourceRow}`).copyTo(sheet.getRange(`A${destRow}:${cols}${destRow}`), 'all');
}

// General WBS: preserve the supplied workbook and append the modules missing from version 1.
{
  const input = await FileBlob.load('/Users/caotiendattx/Downloads/PhanRaCongViec_TongQuat.xlsx');
  const wb = await SpreadsheetFile.importXlsx(input);
  const ws = wb.worksheets.getItem('WBS Tổng quát');
  const rows = [
    ['12','Backend','Kho học liệu cộng đồng','Quản lý Khoa/Môn học; nộp tài liệu; kiểm duyệt approve/reject; công khai học liệu; đánh giá và bình luận',16,'Cao Khôi Nguyên','Tốt','Nộp → duyệt → công khai'],
    ['13','Backend','Tìm kiếm, xem trước & xử lý nội dung','Full-text search; OCR; thumbnail; xem trước PDF/DOCX/XLSX/PPTX/Markdown/code; tìm theo tiêu đề/nội dung/ngữ nghĩa',22,'Cao Khôi Nguyên','Tốt','Có xử lý nền'],
    ['14','Backend','AI / Vector / RAG','Lập chỉ mục chunks; embedding; pgvector; hybrid search; hỏi đáp trích xuất có citation; tóm tắt evidence-based; gợi ý câu hỏi',16,'Cao Khôi Nguyên','Đang hoàn thiện','RAG căn bản, có kiểm tra thiếu căn cứ'],
    ['15','Backend','Chia sẻ, nhân bản & liên kết tài liệu','Chia sẻ trực tiếp/kèm lời nhắn; thu hồi; Copy-on-Share/Fork; link tạm thời; kiểm tra quyền theo owner/group/community',14,'Ngô Quyền Linh','Tốt',''],
    ['16','Backend','Vòng đời, hoạt động & thống kê','Soft delete; khôi phục; purge 30 ngày; log xem/tải; trending score; document_stats; thông báo',18,'Lưu Ngọc Bạch','Tốt','APScheduler/background jobs'],
    ['17','Frontend','Kho học liệu, tìm kiếm & AI','Trang community library; bộ lọc; kết quả hybrid/semantic; tóm tắt; Q&A; gợi ý câu hỏi; citation/source',20,'Cao Khôi Nguyên','Đang hoàn thiện',''],
    ['18','PostgreSQL','CSDL nâng cao & vector','unaccent, pg_trgm, tsvector, GIN, pgvector, Partial Unique Index, Compound B-Tree, JSONB, document_stats, migration Alembic',15,'Cao Khôi Nguyên','Tốt',''],
  ];
  // Keep a visible boundary between the original (Lần 1) and appended (Lần 2) work.
  ws.getRange('A17:H17').values = [['LẦN 2 — CÔNG VIỆC BỔ SUNG / CẢI TIẾN',null,null,null,null,null,null,null]];
  ws.mergeCells('A17:H17');
  ws.getRange('A17:H17').format = { fill:'#70AD47', font:{bold:true,color:'#FFFFFF'}, horizontalAlignment:'center', verticalAlignment:'center' };
  let start = 18;
  for (let i=0;i<rows.length;i++) { const r=start+i; copyStyle(ws,16,r,'H'); ws.getRange(`A${r}:H${r}`).values=[rows[i]]; }
  // artifact-tool copies the source row's trailing blank as a scalar in some imported workbooks;
  // restore the original blank notes column explicitly.
  ws.getRange('H5:H16').values = Array.from({length:12},()=>[null]);
  ws.getRange('A18:H24').format.fill = '#E2F0D9';
  const st = wb.worksheets.getItem('Cấu trúc');
  const add = [
    [2,'1.7','Kho học liệu cộng đồng',16],[2,'1.8','Tìm kiếm, xem trước & xử lý nội dung',22],[2,'1.9','AI / Vector / RAG',16],[2,'1.10','Chia sẻ, nhân bản & liên kết tài liệu',14],[2,'1.11','Vòng đời, hoạt động & thống kê',18],[2,'2.5','Kho học liệu, tìm kiếm & AI',20],[1,'3','PostgreSQL',15],[2,'3.1','CSDL nâng cao & vector',15]
  ];
  let sr=19; for (const row of add) { copyStyle(st,18,sr,'D'); st.getRange(`A${sr}:D${sr}`).values=[[row[0],row[1],row[2],row[3]]]; sr++; }
  const xlsx=await SpreadsheetFile.exportXlsx(wb); await xlsx.save(`${outDir}/PhanRaCongViec_TongQuat_bo_sung.xlsx`);
  const p=await wb.render({sheetName:'WBS Tổng quát', range:'A1:H25', format:'png', scale:1}); await fs.writeFile(`${outDir}/tongquat-preview.png`, new Uint8Array(await p.arrayBuffer()));
}

// Detailed WBS: append concrete tasks for the implemented modules documented in docs/.
{
  const input = await FileBlob.load('/Users/caotiendattx/Downloads/PhanRaCongViec_ChiTiet.xlsx');
  const wb = await SpreadsheetFile.importXlsx(input);
  const ws = wb.worksheets.getItem('WBS Chi tiết');
  const groups = [
    ['Backend','Kho học liệu cộng đồng','Quản lý danh mục Khoa và Môn học','Cao Khôi Nguyên'],
    ['Backend','Kho học liệu cộng đồng','Nộp tài liệu cá nhân/nhóm vào môn học (`POST /library/submit`)','Cao Khôi Nguyên'],
    ['Backend','Kho học liệu cộng đồng','Danh sách hồ sơ chờ duyệt cho giảng viên/admin','Cao Khôi Nguyên'],
    ['Backend','Kho học liệu cộng đồng','Phê duyệt học liệu và xuất bản bản community','Cao Khôi Nguyên'],
    ['Backend','Kho học liệu cộng đồng','Từ chối hồ sơ kèm lý do và gửi thông báo','Cao Khôi Nguyên'],
    ['Backend','Kho học liệu cộng đồng','Đánh giá sao, bình luận và tổng hợp điểm','Cao Khôi Nguyên'],
    ['Backend','Tìm kiếm & xem trước','Chuẩn hóa tìm kiếm tiêu đề tiếng Việt không dấu/khoảng trắng','Cao Khôi Nguyên'],
    ['Backend','Tìm kiếm & xem trước','Ưu tiên cụm khớp liền mạch và trả snippet có vị trí','Cao Khôi Nguyên'],
    ['Backend','Tìm kiếm & xem trước','Xử lý OCR, thumbnail và markdown trong background job','Cao Khôi Nguyên'],
    ['Backend','Tìm kiếm & xem trước','Xem trước DOCX, XLSX, PPTX, Markdown và code','Cao Khôi Nguyên'],
    ['Backend','AI / Vector / RAG','Chia nội dung thành document_chunks có ordinal, heading, source, location','Cao Khôi Nguyên'],
    ['Backend','AI / Vector / RAG','Tạo embedding theo lô và lưu vector trong PostgreSQL/pgvector','Cao Khôi Nguyên'],
    ['Backend','AI / Vector / RAG','Hybrid search kết hợp full-text và vector semantic','Cao Khôi Nguyên'],
    ['Backend','AI / Vector / RAG','Q&A trích xuất câu gốc kèm citation và trạng thái thiếu căn cứ','Cao Khôi Nguyên'],
    ['Backend','AI / Vector / RAG','Tóm tắt dựa trên evidence, không ghi đè mô tả gốc','Cao Khôi Nguyên'],
    ['Backend','AI / Vector / RAG','Gợi ý câu hỏi từ câu định nghĩa và gắn với run/citation','Cao Khôi Nguyên'],
    ['Backend','Chia sẻ & nhân bản','Thu hồi chia sẻ và trạng thái withdrawn','Ngô Quyền Linh'],
    ['Backend','Chia sẻ & nhân bản','Partial Unique Index chống gửi trùng yêu cầu pending','Cao Khôi Nguyên'],
    ['Backend','Vòng đời & thống kê','Ghi log 12 loại hành động và chống đếm trùng lượt xem','Lưu Ngọc Bạch'],
    ['Backend','Vòng đời & thống kê','Bảng `document_stats` và tính trending score','Lưu Ngọc Bạch'],
    ['Frontend','Kho học liệu, tìm kiếm & AI','Trang Community Library theo Khoa → Môn học → tài liệu','Cao Khôi Nguyên'],
    ['Frontend','Kho học liệu, tìm kiếm & AI','Giao diện nộp duyệt và màn hình admin review','Cao Khôi Nguyên'],
    ['Frontend','Kho học liệu, tìm kiếm & AI','Bộ lọc tìm kiếm: kết hợp / tiêu đề / nội dung / theo nghĩa','Cao Khôi Nguyên'],
    ['Frontend','Kho học liệu, tìm kiếm & AI','Hiển thị tóm tắt, câu hỏi gợi ý, đáp án và nguồn','Cao Khôi Nguyên'],
    ['PostgreSQL','PostgreSQL nâng cao','Cài extension `vector` và lập chỉ mục vector cho document_chunks','Cao Khôi Nguyên'],
    ['PostgreSQL','PostgreSQL nâng cao','Partial Unique Index `uq_document_shares_pending`','Cao Khôi Nguyên'],
    ['PostgreSQL','PostgreSQL nâng cao','Compound B-Tree Index cho download_logs','Cao Khôi Nguyên'],
    ['PostgreSQL','PostgreSQL nâng cao','Bảng tổng hợp `document_stats` phục vụ thống kê/trending','Cao Khôi Nguyên'],
    ['PostgreSQL','PostgreSQL nâng cao','Chuỗi migration Alembic tuyến tính và kiểm tra upgrade head','Cao Khôi Nguyên'],
  ];
  const src=176;
  ws.getRange('A177:J177').values = [['LẦN 2 — CÔNG VIỆC BỔ SUNG / CẢI TIẾN',null,null,null,null,null,null,null,null,null]];
  ws.mergeCells('A177:J177');
  ws.getRange('A177:J177').format = { fill:'#70AD47', font:{bold:true,color:'#FFFFFF'}, horizontalAlignment:'center', verticalAlignment:'center' };
  let r=178; let idx=1;
  for (const [module,group,task,owner] of groups) { copyStyle(ws,src,r,'J'); ws.getRange(`A${r}:J${r}`).values=[[String(idx).padStart(3,'0'),`II-${String(idx).padStart(3,'0')}`,module,group,task,owner,group==='AI / Vector / RAG'||group==='Kho học liệu, tìm kiếm & AI'?'Đang hoàn thiện':'Tốt','docs/','Bổ sung lần II','']]; r++; idx++; }
  ws.getRange('J5:J176').values = Array.from({length:172},()=>[null]);
  ws.getRange('A178:J206').format.fill = '#E2F0D9';
  const sum=wb.worksheets.getItem('Tổng hợp'); sum.getRange('B3').values=[[201]]; sum.getRange('B4').values=[[86]]; sum.getRange('B5').values=[[85]]; sum.getRange('B6').values=[[30]]; sum.getRange('B7').values=[[172]];
  const xlsx=await SpreadsheetFile.exportXlsx(wb); await xlsx.save(`${outDir}/PhanRaCongViec_ChiTiet_bo_sung.xlsx`);
  const p=await wb.render({sheetName:'WBS Chi tiết', range:'A165:J206', format:'png', scale:1}); await fs.writeFile(`${outDir}/chitiet-preview.png`, new Uint8Array(await p.arrayBuffer()));
}
console.log(outDir);
