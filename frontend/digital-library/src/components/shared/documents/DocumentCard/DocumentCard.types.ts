import type { FileTypeMap } from "@/components/shared/documents/FileIcon";
import type { DocumentAction, DocumentMenuItem } from "@/components/shared/documents/DocumentContextMenu";
import type { ProcessingInfo } from "@/types/ai";

export interface DocumentTag {
  id: number;
  name: string;
}

export interface DocumentItem {
  id: string;
  name: string;
  type: FileTypeMap | string;
  updatedAt: string;
  size: string;
  extension?: string;
  thumbnail_path?: string | null;
  markdown_path?: string | null;
  markdownPath?: string | null;
  preview_text?: string | null;
  tags?: DocumentTag[];
  is_bundle?: boolean;
  bundle_parent_id?: number | null;
  bundle_children_count?: number | null;
  view_count?: number;
  personal_view_count?: number;
  trending_score?: number;
  index_status?: string | null;
  processing?: ProcessingInfo | null;
  processing_status?: string | null;
}

export interface DocumentCardProps {
  document: DocumentItem;
  onAction: (action: DocumentAction | string, documentId: string) => void;
  basePath?: string;
  allowedActions?: DocumentAction[];
  extraItems?: DocumentMenuItem[];
  isSelected?: boolean;
  onToggleSelect?: (id: string) => void;
}
