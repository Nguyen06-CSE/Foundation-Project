// src/types/ai.ts

export interface CitationLocation {
  page?: number;
  slide?: number;
  section?: string;
}

export interface Citation {
  document_id: number;
  chunk_id?: number;
  run_id?: number;
  title?: string;
  url?: string;
  text?: string;
  heading?: string;
  quote?: string;
  snippet?: string;
  source?: string;
  location?: CitationLocation;
}

export interface IndexCoverage {
  state: string;
  unit: string;
  read: number;
  total: number;
}

export type ProcessingState =
  | "queued"
  | "running"
  | "waiting"
  | "failed"
  | "ready"
  | "empty";

export type ProcessingStage = "collecting" | "embedding" | "publishing" | null;

export type ProcessingReason =
  | "local_quota"
  | "provider_quota"
  | "transient_error"
  | "missing_source"
  | "invalid_config"
  | "rejected_request"
  | "input_limit"
  | "publish_conflict"
  | "retry_exhausted"
  | "unexpected_error";

export interface ProcessingInfo {
  run_id: number;
  state: ProcessingState;
  stage: ProcessingStage;
  chunks_total: number;
  vectors_stored: number;
  batch_current: number | null;
  batches_total: number | null;
  reason_code: ProcessingReason | null;
  retry_at: string | null;
  server_time: string;
  heartbeat_at: string | null;
  heartbeat_stale: boolean;
  last_progress_at: string | null;
  can_retry: boolean;
}

export interface IndexStatus {
  status: string;
  coverage: IndexCoverage;
  processing?: ProcessingInfo | null;
}

export interface ChunkContext {
  chunk_id: number;
  document_id: number;
  run_id: number;
  text: string;
  heading: string;
  location: CitationLocation;
  source: string;
}

export interface QuestionAnswer {
  status: "answered" | "insufficient" | "not_ready";
  answer: string | null;
  citations: Citation[];
  index_status?: string;
}

export interface QuestionSuggestion {
  question: string;
  answer: string;
  citation: Citation;
}

export interface QuestionSuggestionsResponse {
  status: "ready" | "not_ready";
  items: QuestionSuggestion[];
  index_status?: string;
}

export interface SummaryItem {
  text: string;
  heading?: string | null;
  citation: Citation;
}

export interface SummaryResponse {
  text: string;
  markdown?: string;
  items: SummaryItem[];
  coverage: IndexCoverage;
}

export interface ExistingTagSuggestion {
  tag_id: number;
  name: string;
  citation: Citation;
}

export interface NewTagSuggestion {
  name: string;
  tag_id: null;
  citation: Citation;
}

export interface TagSuggestionsResponse {
  existing: ExistingTagSuggestion[];
  new: NewTagSuggestion[];
}

export interface RelatedItem {
  document_id: number;
  title: string;
  url: string;
  source: Citation;
  target: Citation;
}

export interface RelatedResponse {
  items: RelatedItem[];
}
