// src/utils/processing.ts

import type {
  ProcessingInfo,
  ProcessingReason,
  ProcessingStage,
  ProcessingState,
} from "@/types/ai";

export type ProcessingTone = "neutral" | "info" | "warning" | "danger" | "success";

export interface ProcessingView {
  state: ProcessingState;
  stage: ProcessingStage;
  label: string;
  detail: string | null;
  tone: ProcessingTone;
  /** Progress is only shown when a real vectors/chunks ratio exists. */
  percent: number | null;
  countdown: boolean;
  canRetry: boolean;
}

const REASON_LABEL: Record<ProcessingReason, string> = {
  local_quota: "Đang chờ lượt xử lý",
  provider_quota: "Dịch vụ AI đang giới hạn lượt dùng",
  transient_error: "Kết nối gián đoạn",
  missing_source: "Không đọc được tệp nguồn",
  invalid_config: "Cấu hình xử lý chưa hợp lệ",
  rejected_request: "Dịch vụ AI từ chối yêu cầu",
  input_limit: "Nội dung vượt giới hạn đầu vào",
  publish_conflict: "Chỉ mục xung đột, đang xếp lại",
  retry_exhausted: "Đã hết số lần thử lại",
  unexpected_error: "Lỗi không xác định",
};

const LEGACY: Record<string, ProcessingState> = {
  pending: "queued",
  queued: "queued",
  processing: "running",
  indexing: "running",
  retry: "waiting",
  failed: "failed",
  error: "failed",
  ready: "ready",
  complete: "ready",
  completed: "ready",
  done: "ready",
  empty: "empty",
};

export function processingView(
  processing: ProcessingInfo | null | undefined,
  legacyStatus?: string | null,
): ProcessingView | null {
  if (!processing) {
    const state = legacyStatus ? LEGACY[legacyStatus] : undefined;
    if (!state) return null;
    return {
      state,
      stage: null,
      label:
        state === "failed"
          ? "Không thể xử lý"
          : state === "ready"
            ? "Sẵn sàng tìm kiếm và hỏi đáp"
            : state === "empty"
              ? "Chưa nhận diện được nội dung"
              : "Đang xử lý nội dung",
      detail: null,
      tone:
        state === "failed"
          ? "danger"
          : state === "ready"
            ? "success"
            : state === "waiting"
              ? "warning"
              : "neutral",
      percent: null,
      countdown: false,
      canRetry: false,
    };
  }

  const total = processing.chunks_total;
  const stored = processing.vectors_stored;
  const percent = total > 0 ? Math.min(100, Math.round((stored / total) * 100)) : null;
  const reason = processing.reason_code;
  // A stale heartbeat means "we have not heard from the worker for a while", not
  // "it failed". Surface it in the visible label instead of hiding it behind the
  // "Chi tiết" toggle, and never downgrade a scheduled retry (which already has
  // its own countdown) or a terminal state.
  const stale = Boolean(processing.heartbeat_stale);

  switch (processing.state) {
    case "queued":
      return {
        state: "queued",
        stage: null,
        label: "Đang chờ xử lý",
        detail: "Tài liệu đã vào hàng đợi, chưa có worker nhận.",
        tone: "neutral",
        percent: null,
        countdown: false,
        canRetry: false,
      };
    case "running":
      if (processing.stage === "collecting") {
        return {
          state: "running",
          stage: "collecting",
          label: stale ? "Kết nối gián đoạn" : "Đang đọc nội dung tài liệu",
          detail: stale
            ? "Chưa nhận cập nhật từ worker trong thời gian dài. Trạng thái có thể đã cũ."
            : "Đang tách nội dung thành các đoạn trích dẫn được.",
          tone: stale ? "warning" : "info",
          percent: null,
          countdown: false,
          canRetry: false,
        };
      }
      if (processing.stage === "publishing") {
        return {
          state: "running",
          stage: "publishing",
          label: "Đang hoàn tất chỉ mục",
          detail: `Đã tạo ${stored}/${total} vector, đang công bố chỉ mục.`,
          tone: "info",
          percent,
          countdown: false,
          canRetry: false,
        };
      }
      // fallthrough
      return {
        state: "running",
        stage: "embedding",
        label: stale
          ? `Kết nối gián đoạn · ${stored}/${total} đoạn`
          : total > 0
            ? `Đang tạo nguồn tìm kiếm · ${stored}/${total} đoạn`
            : "Đang tạo nguồn tìm kiếm",
        detail: stale
          ? "Chưa nhận cập nhật từ worker trong thời gian dài. Trạng thái có thể đã cũ."
          : "Tiến độ tạo vector của lần xử lý hiện tại.",
        tone: stale ? "warning" : "info",
        percent,
        countdown: false,
        canRetry: false,
      };
    case "waiting":
      return {
        state: "waiting",
        stage: processing.stage,
        label: reason ? REASON_LABEL[reason] : "Đang chờ thử lại",
        detail: reason === "local_quota" ? "Lượt xử lý nội bộ đã hết, worker sẽ tự thử lại." : null,
        tone: "warning",
        percent,
        countdown: Boolean(processing.retry_at),
        canRetry: false,
      };
    case "failed":
      return {
        state: "failed",
        stage: processing.stage,
        label: "Không thể xử lý",
        detail: reason ? REASON_LABEL[reason] : null,
        tone: "danger",
        percent,
        countdown: false,
        canRetry: processing.can_retry,
      };
    case "ready":
      return {
        state: "ready",
        stage: null,
        label: "Sẵn sàng tìm kiếm và hỏi đáp",
        detail: total > 0 ? `${total} đoạn đã được lập chỉ mục.` : null,
        tone: "success",
        percent: null,
        countdown: false,
        canRetry: false,
      };
    case "empty":
      return {
        state: "empty",
        stage: null,
        label: "Chưa nhận diện được nội dung",
        detail: "Tệp không có văn bản đọc được. Hãy kiểm tra bản gốc hoặc tải bản có lớp văn bản.",
        tone: "neutral",
        percent: null,
        countdown: false,
        canRetry: false,
      };
  }
}

export function secondsUntil(retryAt: string | null, serverTime: string | null): number | null {
  if (!retryAt || !serverTime) return null;
  const diff = new Date(retryAt).getTime() - new Date(serverTime).getTime();
  return diff > 0 ? Math.ceil(diff / 1000) : 0;
}

/**
 * Poll a document list only while it contains queued/running work; back off
 * while a retry is scheduled and stop when every row is terminal.
 */
export function listPollingInterval(
  items: Array<{ processing?: ProcessingInfo | null; index_status?: string | null }>,
): number | false {
  let interval: number | false = false;
  for (const item of items) {
    const state = item.processing?.state ?? (item.index_status ? LEGACY[item.index_status] : undefined);
    if (state === "queued" || state === "running") return 3000;
    if (state === "waiting") interval = 10000;
  }
  return interval;
}

export function formatWait(seconds: number): string {
  if (seconds <= 0) return "0 giây";
  if (seconds < 60) return `${seconds} giây`;
  const minutes = Math.ceil(seconds / 60);
  return minutes < 60 ? `${minutes} phút` : `${Math.ceil(minutes / 60)} giờ`;
}
