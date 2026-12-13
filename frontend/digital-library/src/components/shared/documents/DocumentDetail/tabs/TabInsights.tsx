// src/components/shared/documents/DocumentDetail/tabs/TabInsights.tsx

import { Link } from "react-router-dom";
import { ArrowUpRight, CircleAlert, Link2 } from "lucide-react";
import { CitationMeta } from "@/components/shared/ai/CitationMeta";
import { QuestionAnswerPanel } from "@/components/shared/ai/QuestionAnswerPanel";
import { IndexProgressPanel } from "../components/IndexProgressPanel";
import type { IndexStatus, RelatedItem } from "@/types/ai";

interface TabInsightsProps {
  documentId: number;
  indexStatus?: IndexStatus | null;
  indexError?: string | null;
  isIndexLoading: boolean;
  related?: RelatedItem[] | null;
  isRelatedLoading: boolean;
  relatedError?: string | null;
}

export function TabInsights({
  documentId,
  indexStatus,
  indexError = null,
  isIndexLoading,
  related = [],
  isRelatedLoading,
  relatedError = null,
}: TabInsightsProps) {
  const relatedItems = related ?? [];
  const state = indexStatus?.processing?.state ?? indexStatus?.status;
  const isPending = ["queued", "running", "waiting", "pending", "retry"].includes(state ?? "");

  return (
    <div className="space-y-6">
      <IndexProgressPanel
        documentId={documentId}
        indexStatus={indexStatus}
        isLoading={isIndexLoading}
        isError={Boolean(indexError)}
        errorMessage={indexError}
      />

      <QuestionAnswerPanel key={documentId} documentId={documentId} />

      <section>
        <div className="mb-3 flex items-center gap-2">
          <Link2 className="h-4 w-4 text-primary-600" />
          <h3 className="text-sm font-semibold text-gray-900">
            Tài liệu liên quan
          </h3>
        </div>

        {relatedError ? (
          <div className="rounded-lg border border-red-200 bg-red-50 p-3 text-xs text-red-700">
            Không thể tải tài liệu liên quan: {relatedError}. Vui lòng thử lại.
          </div>
        ) : isRelatedLoading ? (
          <div className="space-y-2">
            <div className="h-12 animate-pulse rounded-lg bg-gray-100" />
            <div className="h-12 animate-pulse rounded-lg bg-gray-100" />
          </div>
        ) : relatedItems.length > 0 ? (
          <div className="space-y-2">
            {relatedItems.map((item) => (
              <Link
                key={`${item.document_id}-${item.target.chunk_id ?? "doc"}`}
                to={item.url}
                className="block rounded-lg border border-gray-200 bg-white p-3 transition-colors hover:border-primary-300 hover:bg-primary-50/30"
              >
                <div className="flex items-start justify-between gap-2">
                  <p className="text-sm font-medium text-gray-900">
                    {item.title}
                  </p>
                  <ArrowUpRight className="h-4 w-4 shrink-0 text-gray-400" />
                </div>
                <CitationMeta citation={item.target} className="mt-1.5" />
                {item.source.title && (
                  <p className="mt-1 flex items-center gap-1 text-[11px] text-gray-400">
                    <CircleAlert className="h-3 w-3" />
                    Từ: {item.source.title}
                  </p>
                )}
              </Link>
            ))}
          </div>
        ) : isPending ? (
          <p className="text-xs text-gray-500">
            Tài liệu chưa lập chỉ mục xong; chưa thể xác định tài liệu liên quan.
          </p>
        ) : (
          <p className="text-xs text-gray-500">
            Chưa có tài liệu có chung nội dung đã được lập chỉ mục.
          </p>
        )}
      </section>
    </div>
  );
}

export default TabInsights;
