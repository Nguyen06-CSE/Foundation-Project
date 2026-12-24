import { useState } from "react";
import {
  AlertCircle,
  CheckCircle2,
  CircleSlash,
  Clock,
  Loader2,
  RefreshCw,
} from "lucide-react";
import { cn } from "@/utils/cn";
import { formatWait, processingView } from "@/utils/processing";
import { useRetryCountdown } from "@/hooks/useRetryCountdown";
import type { ProcessingInfo } from "@/types/ai";

interface ProcessingProgressProps {
  processing?: ProcessingInfo | null;
  /** Fallback for older payloads that only carry index_status. */
  status?: string | null;
  onRetry?: () => void;
  isRetrying?: boolean;
  className?: string;
}

const TONE_TEXT = {
  neutral: "text-gray-500",
  info: "text-primary-600",
  warning: "text-amber-600",
  danger: "text-red-600",
  success: "text-primary-600",
};

const TONE_BAR = {
  neutral: "bg-gray-300",
  info: "bg-primary-500",
  warning: "bg-amber-400",
  danger: "bg-red-400",
  success: "bg-primary-500",
};

function StatusIcon({ state }: { state: string }) {
  if (state === "ready") return <CheckCircle2 className="h-3 w-3 shrink-0" />;
  if (state === "failed") return <AlertCircle className="h-3 w-3 shrink-0" />;
  if (state === "empty") return <CircleSlash className="h-3 w-3 shrink-0" />;
  if (state === "waiting") return <Clock className="h-3 w-3 shrink-0" />;
  return <Loader2 className="h-3 w-3 shrink-0 animate-spin motion-reduce:animate-none" />;
}

export function ProcessingProgress({
  processing,
  status,
  onRetry,
  isRetrying = false,
  className,
}: ProcessingProgressProps) {
  const [open, setOpen] = useState(false);
  const view = processingView(processing, status);
  const seconds = useRetryCountdown(processing);

  if (!view) return null;

  const overdue = view.countdown && seconds !== null && seconds <= 0;
  const countdown =
    view.countdown && seconds !== null
      ? overdue
        ? "Đã đến lượt thử lại, đang chờ worker"
        : `thử lại sau ${formatWait(seconds)}`
      : null;

  return (
    <div className={cn("mt-2 rounded-md border border-gray-100 bg-gray-50/80 px-2 py-1.5", className)}>
      <div className={cn("flex items-center gap-1.5 text-[10px] font-medium", TONE_TEXT[view.tone])}>
        <StatusIcon state={view.state} />
        <span className="min-w-0 truncate">
          <span aria-live="polite">
            {view.label}
            {overdue && " · Đã đến lượt thử lại, đang chờ worker"}
          </span>
          {countdown && !overdue && (
            <span aria-hidden="true" className="text-gray-500"> · {countdown}</span>
          )}
        </span>
        {(processing || view.canRetry) && (
          <button
            type="button"
            onClick={(event) => {
              event.stopPropagation();
              event.preventDefault();
              setOpen((value) => !value);
            }}
            className="ml-auto shrink-0 rounded px-1 text-[10px] font-medium text-gray-500 underline-offset-2 hover:text-primary-600 hover:underline focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-primary-500"
            aria-expanded={open}
          >
            Chi tiết
          </button>
        )}
      </div>

      {view.percent !== null && (view.state === "running" || view.state === "waiting") && (
        <div
          className="mt-1 h-1 overflow-hidden rounded-full bg-gray-200"
          role="progressbar"
          aria-label="Tiến độ tạo vector"
          aria-valuemin={0}
          aria-valuemax={100}
          aria-valuenow={view.percent}
        >
          <div
            className={cn("h-full rounded-full transition-all duration-300 motion-reduce:transition-none", TONE_BAR[view.tone])}
            style={{ width: `${view.percent}%` }}
          />
        </div>
      )}
      {view.state === "running" && view.percent === null && (
        <div className="mt-1 h-1 overflow-hidden rounded-full bg-gray-200">
          <div className="h-full w-1/3 animate-pulse rounded-full bg-primary-400 motion-reduce:animate-none" />
        </div>
      )}

      {open && (
        <div className="mt-1.5 space-y-0.5 border-t border-gray-200/70 pt-1.5 text-[10px] text-gray-500">
          {processing ? (
            <>
              <p>
                Vector: {processing.vectors_stored}/{processing.chunks_total || 0} đoạn
                {processing.batch_current && processing.batches_total
                  ? ` · batch ${processing.batch_current}/${processing.batches_total}`
                  : ""}
              </p>
              {view.detail && <p>{view.detail}</p>}
              {processing.heartbeat_stale && (
                <p className="text-amber-600">Chưa nhận cập nhật từ worker, trạng thái có thể đã cũ.</p>
              )}
              {processing.can_retry && onRetry && (
                <button
                  type="button"
                  disabled={isRetrying}
                  onClick={(event) => {
                    event.stopPropagation();
                    event.preventDefault();
                    onRetry();
                  }}
                  className="inline-flex items-center gap-1 rounded px-1 py-0.5 font-medium text-red-600 hover:bg-red-50 disabled:opacity-50"
                >
                  <RefreshCw className={cn("h-2.5 w-2.5", isRetrying && "animate-spin")} />
                  {isRetrying ? "Đang gửi..." : "Thử lại"}
                </button>
              )}
            </>
          ) : (
            <p>{view.detail ?? "Chưa có dữ liệu xử lý chi tiết."}</p>
          )}
        </div>
      )}
    </div>
  );
}
