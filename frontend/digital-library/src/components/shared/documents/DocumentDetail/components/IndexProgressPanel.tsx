// src/components/shared/documents/DocumentDetail/components/IndexProgressPanel.tsx

import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import {
  AlertCircle,
  CheckCircle2,
  Circle,
  Loader2,
  RefreshCw,
  Sparkles,
} from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { ProgressBar } from "@/components/ui/ProgressBar";
import { insightService } from "@/services/insightService";
import { formatCoverageUnit } from "@/utils/citation";
import { cn } from "@/utils/cn";
import { formatWait, processingView } from "@/utils/processing";
import { useRetryCountdown } from "@/hooks/useRetryCountdown";
import type { IndexStatus } from "@/types/ai";

interface IndexProgressPanelProps {
  documentId: number;
  indexStatus?: IndexStatus | null;
  isLoading: boolean;
  isError?: boolean;
  errorMessage?: string | null;
}

const COVERAGE_LABEL: Record<string, string> = {
  full: "Đã đọc đầy đủ",
  partial: "Đã đọc một phần",
  empty: "Chưa có nội dung",
  unknown: "Chưa xác định",
};

type StepState = "done" | "current" | "pending" | "failed";

function Step({
  index,
  title,
  detail,
  state,
}: {
  index: number;
  title: string;
  detail?: string | null;
  state: StepState;
}) {
  return (
    <li className="flex items-start gap-2">
      <span className="mt-0.5 shrink-0">
        {state === "done" ? (
          <CheckCircle2 className="h-4 w-4 text-primary-600" />
        ) : state === "current" ? (
          <Loader2 className="h-4 w-4 animate-spin text-primary-500 motion-reduce:animate-none" />
        ) : state === "failed" ? (
          <AlertCircle className="h-4 w-4 text-red-500" />
        ) : (
          <Circle className="h-4 w-4 text-gray-300" />
        )}
      </span>
      <span className="min-w-0">
        <span
          className={cn(
            "block text-xs",
            state === "pending" ? "text-gray-400" : "font-medium text-gray-800",
          )}
        >
          {index}. {title}
        </span>
        {detail && <span className="mt-0.5 block text-[11px] text-gray-500">{detail}</span>}
      </span>
    </li>
  );
}

export function IndexProgressPanel({
  documentId,
  indexStatus,
  isLoading,
  isError = false,
  errorMessage = null,
}: IndexProgressPanelProps) {
  const [open, setOpen] = useState(false);
  const queryClient = useQueryClient();
  const processing = indexStatus?.processing ?? null;
  const view = processingView(processing, indexStatus?.status);
  const seconds = useRetryCountdown(processing);
  const coverage = indexStatus?.coverage;
  const retry = useMutation({
    mutationFn: () => insightService.retryIndex(documentId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["document-index-status", documentId] });
      queryClient.invalidateQueries({ queryKey: ["documents"] });
    },
  });

  const total = processing?.chunks_total ?? 0;
  const stored = processing?.vectors_stored ?? 0;
  const collected = total > 0;
  const embedded = collected && stored >= total;
  const published = processing?.state === "ready" || processing?.state === "empty";
  const failed = processing?.state === "failed";
  const running = processing?.state === "running";

  const steps: Array<{ title: string; detail?: string | null; state: StepState }> = [
    {
      title: "Nhận diện nội dung",
      detail: collected ? `${total} đoạn trích dẫn được` : null,
      state: collected ? "done" : running && processing?.stage === "collecting" ? "current" : failed ? "failed" : "pending",
    },
    {
      title: "Tạo nguồn tìm kiếm",
      detail: collected ? `${stored}/${total} đoạn đã có vector` : null,
      state: embedded ? "done" : running && processing?.stage === "embedding" ? "current" : failed && collected ? "failed" : "pending",
    },
    {
      title: "Hoàn tất chỉ mục",
      detail: published ? "Chỉ mục đã được công bố" : null,
      state: published ? "done" : running && processing?.stage === "publishing" ? "current" : failed && embedded ? "failed" : "pending",
    },
  ];

  const coveragePercent =
    coverage && coverage.total > 0 ? (coverage.read / coverage.total) * 100 : 0;

  return (
    <section>
      <div className="mb-3 flex items-center gap-2">
        <Sparkles className="h-4 w-4 text-primary-600" />
        <h3 className="text-sm font-semibold text-gray-900">Chỉ mục nội dung</h3>
        {view && (
          <Badge
            variant={
              view.tone === "success"
                ? "success"
                : view.tone === "danger"
                  ? "danger"
                  : view.tone === "warning"
                    ? "warning"
                    : view.tone === "info"
                      ? "primary"
                      : "default"
            }
          >
            {view.state === "ready"
              ? "Sẵn sàng"
              : view.state === "failed"
                ? "Thất bại"
                : view.state === "empty"
                  ? "Không có nội dung"
                  : view.state === "waiting"
                    ? "Chờ thử lại"
                    : view.state === "queued"
                      ? "Đang chờ"
                      : "Đang xử lý"}
          </Badge>
        )}
      </div>

      {isError && errorMessage && (
        <p
          role="status"
          className="mb-2 rounded-lg border border-yellow-200 bg-yellow-50 p-3 text-xs text-yellow-700"
        >
          {errorMessage}
          {processing ? " Đang hiển thị dữ liệu gần nhất." : ""}
        </p>
      )}
      {isLoading && !processing ? (
        <div className="h-20 animate-pulse rounded-lg bg-gray-100" />
      ) : !processing ? (
        !isError && <p className="text-xs text-gray-500">Chưa có thông tin chỉ mục cho tài liệu này.</p>
      ) : processing.state === "empty" ? (
        <p className="rounded-lg border border-gray-200 bg-white p-3 text-xs text-gray-600">
          Chưa nhận diện được nội dung đọc được từ tệp. Hãy kiểm tra bản gốc hoặc tải bản có lớp văn bản.
        </p>
      ) : (
        <div className="rounded-lg border border-gray-200 bg-white p-3">
          <p className="sr-only" aria-live="polite">
            {view?.label}
            {processing.heartbeat_stale ? ". Chưa nhận cập nhật từ worker." : ""}
          </p>

          <ol className="space-y-2">
            {steps.map((step, position) => (
              <Step
                key={step.title}
                index={position + 1}
                title={step.title}
                detail={step.detail}
                state={step.state}
              />
            ))}
          </ol>

          {view?.countdown && seconds !== null && (
            <p className="mt-2 text-[11px] text-amber-600">
              {seconds <= 0
                ? "Đã đến lượt thử lại, đang chờ worker."
                : `Tự thử lại sau ${formatWait(seconds)}.`}
            </p>
          )}

          {processing.heartbeat_stale && (
            <p className="mt-2 text-[11px] text-amber-600">
              Chưa nhận cập nhật từ worker trong thời gian dài. Trạng thái có thể đã cũ, hệ thống chưa kết luận là lỗi.
            </p>
          )}

          {coverage && coverage.total > 0 && (
            <div className="mt-3 space-y-1 border-t border-gray-100 pt-2">
              <div className="flex items-center justify-between text-[11px] text-gray-500">
                <span>{COVERAGE_LABEL[coverage.state] ?? coverage.state}</span>
                <span>
                  Đã đọc {coverage.read}/{coverage.total} {formatCoverageUnit(coverage.unit)}
                </span>
              </div>
              <ProgressBar value={coveragePercent} />
            </div>
          )}

          <div className="mt-3 flex items-center gap-3">
            <button
              type="button"
              onClick={() => setOpen((value) => !value)}
              aria-expanded={open}
              className="text-[11px] font-medium text-gray-600 underline-offset-2 hover:text-primary-600 hover:underline"
            >
              {open ? "Thu gọn chi tiết" : "Chi tiết xử lý"}
            </button>
            {view?.canRetry && (
              <button
                type="button"
                disabled={retry.isPending}
                onClick={() => retry.mutate()}
                className="inline-flex items-center gap-1 rounded-lg border border-red-200 px-2 py-1 text-[11px] font-medium text-red-600 hover:bg-red-50 disabled:opacity-50"
              >
                <RefreshCw className={cn("h-3 w-3", retry.isPending && "animate-spin")} />
                {retry.isPending ? "Đang gửi..." : "Thử lại xử lý"}
              </button>
            )}
          </div>

          {open && (
            <dl className="mt-2 space-y-1 rounded-lg bg-gray-50 p-2 text-[11px] text-gray-600">
              <div className="flex justify-between gap-3">
                <dt>Lần xử lý</dt>
                <dd>#{processing.run_id}</dd>
              </div>
              <div className="flex justify-between gap-3">
                <dt>Vector đã lưu</dt>
                <dd>
                  {processing.vectors_stored}/{processing.chunks_total} đoạn
                </dd>
              </div>
              {processing.batch_current !== null && processing.batches_total !== null && (
                <div className="flex justify-between gap-3">
                  <dt>Batch</dt>
                  <dd>
                    {processing.batch_current}/{processing.batches_total}
                  </dd>
                </div>
              )}
              <div className="flex justify-between gap-3">
                <dt>Cập nhật tiến độ</dt>
                <dd>
                  {processing.last_progress_at
                    ? new Date(processing.last_progress_at).toLocaleString("vi-VN")
                    : "Chưa có"}
                </dd>
              </div>
              <div className="flex justify-between gap-3">
                <dt>Worker giữ lease</dt>
                <dd>
                  {processing.heartbeat_at
                    ? new Date(processing.heartbeat_at).toLocaleString("vi-VN")
                    : "Không có"}
                </dd>
              </div>
              {view?.detail && (
                <div className="flex justify-between gap-3">
                  <dt>Lý do</dt>
                  <dd className="text-right">{view.detail}</dd>
                </div>
              )}
            </dl>
          )}

          {retry.isError && (
            <p role="alert" className="mt-2 text-[11px] text-red-600">
              Không thể gửi yêu cầu thử lại. Vui lòng thử lại sau.
            </p>
          )}
        </div>
      )}
    </section>
  );
}

export default IndexProgressPanel;
