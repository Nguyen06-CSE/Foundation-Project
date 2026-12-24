// frontend/digital-library/src/types/document.ts

import type { ProcessingInfo } from "@/types/ai";

export interface Tag {
  id: number;
  name: string;
  color?: string;
}

export interface DocumentOwner {
  id: number;
  username: string;
  full_name?: string | null;
  avatar?: string | null;
  avatar_url?: string | null;
}

export interface Folder {
  id: number;
  owner_id?: number;
  workspace_id?: number | null;
  name: string;
  color?: string;
  tag_count: number;
  document_count: number;
  tags: Tag[];
  created_at: string;
}

export interface DocumentListItemResponse {
  id: number;
  owner_id?: number;
  workspace_id?: number | null;
  source_document_id?: number | null;
  title: string;
  file_path?: string;
  file_type: string;
  file_size: number; // bytes
  created_at: string;
  updated_at: string;
  is_important: boolean;
  category_id?: number;
  description?: string;
  thumbnail_path?: string | null;
  markdown_path?: string | null;
  preview_text?: string | null;
  tags?: Tag[];
  is_deleted?: boolean;
  purge_at?: string | null;
  deleted_at?: string | null;
  is_orphaned?: boolean;
  orphaned_at?: string | null;
  trash_source?: "personal" | "group_orphaned" | string | null;
  trash_group_name?: string | null;
  owner?: DocumentOwner | null;
  is_bundle?: boolean;
  bundle_parent_id?: number | null;
  bundle_children_count?: number | null;
  trending_score?: number;
  view_count?: number;
  download_count?: number;
  share_count?: number;
  personal_view_count?: number;
  index_status?: string | null;
  processing?: ProcessingInfo | null;
  metadata?: Record<string, any> | null;
}

export interface Document extends DocumentListItemResponse {
  content?: string | null;
}

export interface PaginatedDocuments {
  items: DocumentListItemResponse[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
  has_more?: boolean;
}

export interface DocumentQueryParams {
  folder_id?: number;
  q?: string;
  tag_id?: number;
  category?: string;
  file_type?: string;
  uploaded_within?: string;
  owner_id?: number;
  accessed_within?: string;
  sort?: string;
  page?: number;
  page_size?: number;
}
