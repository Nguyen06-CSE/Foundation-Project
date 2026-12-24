// Kiểm chứng logic hiển thị tiến độ: biên dịch utils/processing.ts bằng tsc
// (đúng alias @/ như build thật) rồi chạy trên payload lấy từ API thật.
// Không cần trình duyệt.   node check-processing.mjs
import { execFileSync } from "node:child_process";
import { mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";

const root = resolve(import.meta.dirname, "../../../../frontend/digital-library");
const out = mkdtempSync(join(tmpdir(), "wb-proc-"));

// tsconfig tạm đặt trong chính project để alias @/ -> ./src/* phân giải đúng,
// rồi xoá ngay sau khi biên dịch (không để rác trong repo).
const cfgPath = join(root, "tsconfig.check-tmp.json");
writeFileSync(
  cfgPath,
  JSON.stringify({
    compilerOptions: {
      target: "es2022",
      module: "es2022",
      moduleResolution: "bundler",
      // alias khai báo tương đối (TS 6 không cần baseUrl)
      paths: { "@/*": ["./src/*"] },
      ignoreDeprecations: "6.0",
      outDir: out,
      rootDir: join(root, "src"),
      skipLibCheck: true,
      noEmitOnError: false,
      types: [],
    },
    files: [join(root, "src/utils/processing.ts")],
  })
);

execFileSync(join(root, "node_modules/.bin/tsc"), ["-p", cfgPath], { cwd: root, stdio: "inherit" });
rmSync(cfgPath, { force: true });

const m = await import("file://" + join(out, "utils", "processing.js"));

let pass = 0;
let fail = 0;
const eq = (label, got, want) => {
  const ok = JSON.stringify(got) === JSON.stringify(want);
  ok ? pass++ : fail++;
  console.log(`${ok ? "PASS" : "FAIL"}  ${label}  got=${JSON.stringify(got)}${ok ? "" : "  want=" + JSON.stringify(want)}`);
};

const at = (s) => new Date(Date.UTC(2026, 11, 3, 3, 0, 0) + s * 1000).toISOString();

// 1. Nhãn trạng thái
const labelCases = [
  [{ state: "queued", stage: "collecting", chunks_total: 0, vectors_stored: 0 }, "Đang chờ xử lý"],
  [{ state: "running", stage: "collecting", chunks_total: 0, vectors_stored: 0 }, "Đang đọc nội dung tài liệu"],
  [{ state: "running", stage: "embedding", chunks_total: 4, vectors_stored: 2 }, "Đang tạo nguồn tìm kiếm · 2/4 đoạn"],
  [{ state: "running", stage: "publishing", chunks_total: 4, vectors_stored: 4 }, "Đang hoàn tất chỉ mục"],
  [{ state: "waiting", stage: "collecting", reason_code: "local_quota" }, "Đang chờ lượt xử lý"],
  [{ state: "waiting", stage: "collecting", reason_code: "provider_quota" }, "Dịch vụ AI đang giới hạn lượt dùng"],
  [{ state: "ready", stage: null }, "Sẵn sàng tìm kiếm và hỏi đáp"],
  [{ state: "failed", stage: null }, "Không thể xử lý"],
  [{ state: "empty", stage: null }, "Chưa nhận diện được nội dung"],
];
for (const [p, label] of labelCases) {
  eq(`label ${p.state}/${p.stage ?? "-"}`, m.processingView(p, null).label, label);
}

// 2. Phần trăm chỉ từ số vector thật — không suy ra từ số trang đã đọc
eq("percent 2/4", m.processingView({ state: "running", stage: "embedding", chunks_total: 4, vectors_stored: 2 }, null).percent, 50);
eq("percent collecting = null", m.processingView({ state: "running", stage: "collecting", chunks_total: 0, vectors_stored: 0 }, null).percent, null);
eq("percent ready = null (không giả vờ 100%)", m.processingView({ state: "ready", stage: null, chunks_total: 4, vectors_stored: 4 }, null).percent, null);
eq("percent clamp 100", m.processingView({ state: "running", stage: "publishing", chunks_total: 4, vectors_stored: 9 }, null).percent, 100);

// 3. Đếm ngược chỉ từ cặp server_time / retry_at
eq("countdown 58s", m.secondsUntil(at(58), at(0)), 58);
eq("countdown quá hạn -> 0", m.secondsUntil(at(-5), at(0)), 0);
eq("countdown thiếu dữ liệu -> null", m.secondsUntil(null, at(0)), null);
eq("formatWait 58", m.formatWait(58), "58 giây");
eq("formatWait 180", m.formatWait(180), "3 phút");

// 3b. Heartbeat cũ phải hiện ngay trên nhãn, không giấu trong "Chi tiết"
eq(
  "stale -> nhãn cảnh báo",
  m.processingView({ state: "running", stage: "embedding", chunks_total: 4, vectors_stored: 2, heartbeat_stale: true }, null).label,
  "Kết nối gián đoạn · 2/4 đoạn",
);
eq(
  "stale -> tone warning",
  m.processingView({ state: "running", stage: "embedding", heartbeat_stale: true }, null).tone,
  "warning",
);
eq(
  "stale + collecting",
  m.processingView({ state: "running", stage: "collecting", heartbeat_stale: true }, null).label,
  "Kết nối gián đoạn",
);

// 4. Nhịp polling danh sách
eq("poll running", m.listPollingInterval([{ processing: { state: "running" } }]), 3000);
eq("poll waiting", m.listPollingInterval([{ processing: { state: "waiting" } }]), 10000);
eq("poll ready -> dừng", m.listPollingInterval([{ processing: { state: "ready" } }]), false);
eq("poll hỗn hợp", m.listPollingInterval([{ processing: { state: "ready" } }, { processing: { state: "queued" } }]), 3000);
eq("poll rỗng -> dừng", m.listPollingInterval([]), false);

// 5. Tương thích payload cũ (chỉ có index_status, chưa có processing)
eq("legacy processing", m.processingView(null, "processing").state, "running");
eq("legacy ready", m.processingView(null, "ready").label, "Sẵn sàng tìm kiếm và hỏi đáp");

console.log(`\n${pass} passed, ${fail} failed`);
process.exit(fail === 0 ? 0 : 1);
