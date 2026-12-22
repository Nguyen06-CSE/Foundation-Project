# backend/app/schemas/document.py

from datetime import datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator
from app.schemas.tag import TagOut
from pydantic import field_serializer




class DocumentBase(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    description: Optional[str] = None
    category_id: Optional[int] = None
    workspace_id: Optional[int] = None


class DocumentCreate(DocumentBase):
    file_path: Optional[str] = None


class DocumentUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=1, max_length=255)
    description: Optional[str] = None
    category_id: Optional[int] = None
    workspace_id: Optional[int] = None
    is_important: Optional[bool] = None
    thumbnail_path: Optional[str] = None

class DocumentTagsUpdate(BaseModel):
    tag_ids: list[int] = Field(default_factory=list)

class DocumentOwnerOut(BaseModel):
    id: int
    username: str
    full_name: Optional[str] = None
    avatar: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)

class ProcessingOut(BaseModel):
    run_id: int
    state: str
    stage: Optional[str] = None
    chunks_total: int = 0
    vectors_stored: int = 0
    batch_current: Optional[int] = None
    batches_total: Optional[int] = None
    reason_code: Optional[str] = None
    retry_at: Optional[datetime] = None
    server_time: datetime
    heartbeat_at: Optional[datetime] = None
    heartbeat_stale: bool = False
    last_progress_at: Optional[datetime] = None
    can_retry: bool = False


class DocumentListOut(DocumentBase):
    id: int
    owner_id: int
    owner: Optional[DocumentOwnerOut] = None
    source_document_id: Optional[int] = None
    file_path: str
    file_type: Optional[str] = None
    file_size: Optional[int] = None
    thumbnail_path: Optional[str] = None
    markdown_path: Optional[str] = None
    checksum: str
    preview_text: Optional[str] = None
    # Đổi alias thành serialization_alias để Pydantic đọc doc.metadata_ từ ORM
    metadata_: Optional[dict] = Field(default=None, serialization_alias="metadata")
    is_important: bool = False
    is_deleted: bool = False
    deleted_at: Optional[datetime] = None
    purge_at: Optional[datetime] = None
    is_orphaned: bool = False
    orphaned_at: Optional[datetime] = None
    trash_source: Optional[str] = None
    trash_group_name: Optional[str] = None
    trash_batch_id: Optional[int] = None
    is_bundle: bool = False
    bundle_parent_id: Optional[int] = None
    bundle_children_count: Optional[int] = None
    trending_score: float = 0.0
    view_count: int = 0
    download_count: int = 0
    share_count: int = 0
    personal_view_count: int = 0
    index_status: Optional[str] = None
    processing: Optional[ProcessingOut] = None
    created_at: datetime
    updated_at: Optional[datetime] = None
    tags: list[TagOut] = Field(default_factory=list)

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    @field_validator("metadata_", mode="before")
    @classmethod
    def normalize_metadata(cls, v):
        if v is None or isinstance(v, dict):
            return v
        if isinstance(v, list):
            merged: dict = {}
            for item in v:
                if isinstance(item, dict):
                    merged.update(item)
            return merged or None
        return None

    @field_serializer("file_path", "thumbnail_path", "markdown_path")
    def protected_url(self, value, info):
        if not value or value == "__bundle__":
            return value
        scope = self.workspace_id if self.workspace_id is not None else "personal"
        asset = {"file_path": "file", "thumbnail_path": "thumbnail", "markdown_path": "markdown"}
        return f"documents/{self.id}/content/{scope}/{asset[info.field_name]}"


class DocumentOut(DocumentListOut):
    content: Optional[str] = None
    search_vector: Optional[str] = None


# Aliases tương thích
DocumentResponse = DocumentOut
DocumentDetailResponse = DocumentOut


class PaginatedDocuments(BaseModel):
    items: list[DocumentListOut]
    total: int
    page: int
    page_size: int
    total_pages: int
    has_more: bool = False


class SkippedFileOut(BaseModel):
    filename: Optional[str] = None
    reason: str
    existing_id: int


class BatchUploadOut(BaseModel):
    bundle: DocumentOut
    skipped: list[SkippedFileOut] = []


