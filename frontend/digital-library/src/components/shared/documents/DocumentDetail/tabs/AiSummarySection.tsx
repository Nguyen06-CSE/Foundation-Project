// src/components/shared/documents/DocumentDetail/tabs/AiSummarySection.tsx

import { Link } from "react-router-dom";
import { useEffect, useRef, useState } from "react";
import { ArrowUpRight, Check, Copy, Loader2, Sparkles } from "lucide-react";
import { ProgressBar } from "@/components/ui/ProgressBar";
import { CitationMeta } from "@/components/shared/ai/CitationMeta";
import { MarkdownText } from "@/components/shared/ai/MarkdownText";
import { citationUrl, formatCoverageUnit } from "@/utils/citation";
import type { IndexStatus, SummaryItem, SummaryResponse } from "@/types/ai";

interface AiSummarySectionProps {
  summary?: SummaryResponse | null;
  isLoading: boolean;
  error?: string | null;
  elapsedMs?: number | null;
  startedAt?: number | null;
  indexStatus?: IndexStatus | null;
  indexError?: string | null;
}

const VISIBLE_ITEMS = 6;

function coverageLabel(state: string): string {
  const labels: Record<string, string> = {
    full: "Đã đọc đầy đủ",
    partial: "Đã đọc một phần",
    empty: "Chưa có nội dung",
    unknown: "Chưa xác định",
  };
  return labels[state] ?? state;
}

function groupByHeading(items: SummaryItem[]): Array<[string, SummaryItem[]]> {
  const groups = new Map<string, SummaryItem[]>();
  for (const item of items) {
    const heading = (item.heading ?? "").trim();
    const group = groups.get(heading);
    if (group) group.push(item);
    else groups.set(heading, [item]);
  }
  return [...groups.entries()];
}

function toMarkdown(items: SummaryItem[]): string {
  return groupByHeading(items)
    .map(([heading, group]) => {
      const lines = group.map((item) => `- ${item.text.trim()}`);
      return heading ? [`### ${heading}`, ...lines].join("\n") : lines.join("\n");
    })
    .join("\n\n");
}

export function AiSummarySection({
  summary,
  isLoading,
  error = null,
  elapsedMs = null,
  startedAt = null,
  indexStatus,
  indexError = null,
}: AiSummarySectionProps) {
  const [waitingMs, setWaitingMs] = useState(0);
  const [expanded, setExpanded] = useState(false);
  const [copied, setCopied] = useState(false);
  const copyTimer = useRef<number | null>(null);

  useEffect(() => {
    if (!isLoading) { setWaitingMs(0); return; }
    const started = startedAt ?? performance.now();
    const update = () => setWaitingMs(Math.max(0, performance.now() - started));
    update();
    const timer = window.setInterval(update, 250);
    return () => window.clearInterval(timer);
  }, [isLoading, startedAt]);

  useEffect(() => () => {
    if (copyTimer.current !== null) window.clearTimeout(copyTimer.current);
  }, []);

  const items = summary?.items ?? [];
  useEffect(() => setExpanded(false), [summary]);

  const visibleItems = expanded ? items : items.slice(0, VISIBLE_ITEMS);
  const groups = groupByHeading(visibleItems);
  const hiddenCount = Math.max(0, items.length - visibleItems.length);
  const markdown = summary?.markdown?.trim() || toMarkdown(items);

  const activeElapsed = isLoading ? waitingMs : elapsedMs;
  const elapsedLabel = activeElapsed === null ? "" : ` (${(activeElapsed / 1000).toFixed(1)}s)`;
  const isPending = Boolean(indexStatus?.processing?.state)
    ? ["queued", "running", "waiting"].includes(indexStatus?.processing?.state ?? "")
    : ["pending", "retry", "queued", "processing", "indexing"].includes(indexStatus?.status ?? "");

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(markdown);
      setCopied(true);
      if (copyTimer.current !== null) window.clearTimeout(copyTimer.current);
      copyTimer.current = window.setTimeout(() => setCopied(false), 2000);
    } catch {
      setCopied(false);
    }
  };

  return (
    <section className="mt-6 border-t border-gray-200 pt-5">
      <div className="mb-3 flex flex-wrap items-center gap-2">
        <Sparkles className="h-4 w-4 text-primary-600" />
        <h4 className="text-sm font-semibold text-gray-900">Tóm tắt AI</h4>
        {!isLoading && !error && elapsedMs !== null && (
          <span className="text-xs text-gray-400">{elapsedLabel.trim()}</span>
        )}
        {!isLoading && items.length > 0 && (
          <button
            type="button"
            onClick={handleCopy}
            className="ml-auto inline-flex items-center gap-1 rounded-lg border border-gray-200 px-2 py-1 text-[11px] font-medium text-gray-600 hover:bg-gray-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary-600"
          >
            {copied ? <Check className="h-3 w-3 text-primary-600" /> : <Copy className="h-3 w-3" />}
            {copied ? "Đã sao chép" : "Sao chép Markdown"}
          </button>
        )}
      </div>

      {!isLoading && indexError && (
        <p
          role="status"
          className="mb-3 rounded-lg border border-yellow-200 bg-yellow-50 p-3 text-xs text-yellow-700"
        >
          {indexError}
        </p>
      )}

      {!isLoading && error && (
        <p
          role="alert"
          className="mb-3 rounded-lg border border-red-200 bg-red-50 p-3 text-xs text-red-600"
        >
          {items.length > 0 || (summary && summary.text)
            ? `Không thể tải lại tóm tắt: ${error}${elapsedLabel}. Đang hiển thị kết quả đã lưu.`
            : `Không thể tạo tóm tắt: ${error}${elapsedLabel}. Vui lòng thử lại.`}
        </p>
      )}

      {isLoading ? (
        <p className="flex items-center gap-2 text-xs text-gray-500">
          <Loader2 className="h-3.5 w-3.5 animate-spin" />
          Đang tạo tóm tắt{elapsedLabel}...{waitingMs >= 15000 ? " Đang mất nhiều thời gian hơn bình thường; bạn có thể thử lại sau." : ""}
        </p>
      ) : summary && (summary.text || items.length > 0) ? (
        <div className="space-y-4">
          <div className="rounded-lg border border-gray-200 bg-white p-4 shadow-2xs">
            {items.length > 0 ? (
              <div className="space-y-3">
                {groups.map(([heading, group], groupIndex) => (
                  <div key={`${heading}-${groupIndex}`}>
                    {heading && (
                      <h5 className="mb-1 text-[11px] font-semibold uppercase tracking-wide text-gray-500">
                        {heading}
                      </h5>
                    )}
                    <ul className="space-y-2">
                      {group.map((item, index) => {
                        const href = citationUrl(item.citation);
                        return (
                          <li key={`${item.citation.chunk_id ?? "c"}-${index}`} className="flex items-start gap-2">
                            <span className="mt-2 h-1 w-1 shrink-0 rounded-full bg-gray-300" />
                            <MarkdownText className="min-w-0 flex-1">{item.text}</MarkdownText>
                            {href && (
                              href.startsWith("/") ? (
                                <Link
                                  to={href}
                                  className="mt-0.5 inline-flex shrink-0 items-center gap-0.5 text-[11px] font-medium text-primary-600 hover:underline"
                                  aria-label="Mở đoạn trích nguồn"
                                >
                                  Nguồn
                                  <ArrowUpRight className="h-3 w-3" />
                                </Link>
                              ) : (
                                <a
                                  href={href}
                                  target="_blank"
                                  rel="noreferrer"
                                  className="mt-0.5 inline-flex shrink-0 items-center gap-0.5 text-[11px] font-medium text-primary-600 hover:underline"
                                  aria-label="Mở đoạn trích nguồn"
                                >
                                  Nguồn
                                  <ArrowUpRight className="h-3 w-3" />
                                </a>
                              )
                            )}
                          </li>
                        );
                      })}
                    </ul>
                  </div>
                ))}
              </div>
            ) : (
              <p className="text-sm leading-relaxed text-gray-800">{summary.text}</p>
            )}

            {items.length > VISIBLE_ITEMS && (
              <button
                type="button"
                onClick={() => setExpanded((value) => !value)}
                className="mt-3 text-[11px] font-medium text-primary-600 underline-offset-2 hover:underline"
                aria-expanded={expanded}
              >
                {expanded ? "Thu gọn" : `Xem thêm ${hiddenCount} ý`}
              </button>
            )}
          </div>

          {items.length > 0 && (
            <details className="group rounded-lg border border-gray-200 bg-gray-50/50 p-3 text-xs">
              <summary className="flex cursor-pointer items-center justify-between font-medium text-gray-600 hover:text-gray-900 select-none">
                <span>Xem nguồn ({items.length} câu trích dẫn)</span>
                <span className="text-gray-400 transition-transform group-open:rotate-180">▼</span>
              </summary>
              <div className="mt-3 space-y-2 border-t border-gray-200/60 pt-3">
                {items.map((item, index) => {
                  const href = citationUrl(item.citation);
                  return (
                    <div
                      key={`${item.citation.document_id}-${index}`}
                      className="rounded-md border border-gray-100 bg-white p-2.5"
                    >
                      <p className="text-xs leading-relaxed text-gray-700">{item.text}</p>
                      <div className="mt-1.5 flex flex-wrap items-center justify-between gap-2">
                        <CitationMeta citation={item.citation} />
                        {href &&
                          (href.startsWith("/") ? (
                            <Link
                              to={href}
                              className="inline-flex items-center gap-1 text-[11px] font-medium text-primary-600 hover:underline"
                            >
                              Mở ngữ cảnh
                              <ArrowUpRight className="h-3 w-3" />
                            </Link>
                          ) : (
                            <a
                              href={href}
                              target="_blank"
                              rel="noreferrer"
                              className="inline-flex items-center gap-1 text-[11px] font-medium text-primary-600 hover:underline"
                            >
                              Mở ngữ cảnh
                              <ArrowUpRight className="h-3 w-3" />
                            </a>
                          ))}
                      </div>
                    </div>
                  );
                })}
              </div>
            </details>
          )}

          <div className="space-y-2">
            <div className="flex items-center justify-between text-xs text-gray-500">
              <span>{coverageLabel(summary.coverage.state)}</span>
              <span>
                {summary.coverage.read}/{summary.coverage.total}{" "}
                {formatCoverageUnit(summary.coverage.unit)}
              </span>
            </div>
            <ProgressBar
              value={
                summary.coverage.total > 0
                  ? (summary.coverage.read / summary.coverage.total) * 100
                  : 0
              }
            />
          </div>
        </div>
      ) : error ? null : isPending ? (
        <p className="text-xs text-gray-500">
          {`Tài liệu đang được xử lý${elapsedLabel}; tóm tắt sẽ sẵn sàng sau khi lập chỉ mục xong.`}
        </p>
      ) : (
        <p className="text-xs text-gray-500">
          {`Chưa có nội dung để tóm tắt${elapsedLabel}.`}
        </p>
      )}
    </section>
  );
}
