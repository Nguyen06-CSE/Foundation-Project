import { AlertCircle, Loader2 } from "lucide-react";

interface ProcessingProgressProps { status?: string | null }
const PENDING = new Set(["pending", "queued", "processing", "indexing", "retry"]);
const FAILED = new Set(["failed", "error"]);

export function ProcessingProgress({ status }: ProcessingProgressProps) {
  if (!status || (!PENDING.has(status) && !FAILED.has(status))) return null;
  const failed = FAILED.has(status);
  return <div className="mt-2 rounded-md border border-gray-100 bg-gray-50/80 px-2 py-1.5" aria-live="polite">
    <div className="flex items-center gap-1.5 text-[10px] font-medium text-gray-500">
      {failed ? <AlertCircle className="h-3 w-3 text-red-500" /> : <Loader2 className="h-3 w-3 animate-spin text-primary-500" />}
      <span>{failed ? "Xử lý thất bại" : "Đang xử lý nội dung · lập chỉ mục"}</span>
    </div>
    {!failed && <div className="mt-1 h-1 overflow-hidden rounded-full bg-gray-200"><div className="h-full w-1/3 animate-pulse rounded-full bg-primary-400" /></div>}
    {failed && <span className="mt-0.5 block text-[10px] text-red-600">Có thể thử lại trong menu tài liệu</span>}
  </div>;
}
