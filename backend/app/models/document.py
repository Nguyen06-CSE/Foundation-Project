# app/models/document.py
from typing import TYPE_CHECKING, List, Optional, ClassVar
from datetime import datetime
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy import String, Integer, ForeignKey, Text, Boolean, DateTime, BigInteger, Index, text
from sqlalchemy.dialects.postgresql import JSONB, TSVECTOR
from .base import Base, TimestampMixin

if TYPE_CHECKING:
    from .user import User
    from .workspace import Workspace
    from .category import Category
    from .tag import Tag
    from .document_version import DocumentVersion
    from .note import Note
    from .subject import Subject
    from .document_rating import DocumentRating
    from .download_log import DownloadLog
    from .document_stats import DocumentStats

class Document(Base, TimestampMixin):
    __tablename__ = "documents"
    __table_args__ = (
        Index("ix_documents_checksum", "checksum"),
        Index("ix_documents_search_vector", "search_vector", postgresql_using="gin"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    owner_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False)
    workspace_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("workspaces.id"))
    category_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("categories.id"))
    source_document_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("documents.id", ondelete="SET NULL"))
    subject_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("subjects.id"), nullable=True)
    is_public: Mapped[bool] = mapped_column(Boolean, default=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text)
    file_path: Mapped[str] = mapped_column(String(1024), nullable=False)
    thumbnail_path: Mapped[Optional[str]] = mapped_column(Text)
    markdown_path: Mapped[Optional[str]] = mapped_column(String(1024))
    file_type: Mapped[Optional[str]] = mapped_column(String(255))
    file_size: Mapped[Optional[int]] = mapped_column(BigInteger)
    checksum: Mapped[str] = mapped_column(String(255), nullable=False)
    content: Mapped[Optional[str]] = mapped_column(Text)
    metadata_: Mapped[Optional[dict]] = mapped_column("metadata", JSONB, nullable=True) 
    search_vector = mapped_column(TSVECTOR)
    is_important: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"), nullable=False)
    is_deleted: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"), nullable=False)
    deleted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    is_orphaned: Mapped[bool] = mapped_column(Boolean, default=False)
    orphaned_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    trash_source: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    trash_group_name: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    trash_batch_id: ClassVar[Optional[int]] = None  # Dropped from DB (Phase 4 a2b3c4d5e6f7); kept for API compatibility
    is_bundle: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False
    )
    bundle_parent_id: Mapped[Optional[int]] = mapped_column(
        Integer,
        ForeignKey("documents.id", ondelete="CASCADE"),
        nullable=True,
        index=True
    )

    # Relationships
    owner: Mapped["User"] = relationship("User", back_populates="documents", lazy="selectin")
    workspace: Mapped[Optional["Workspace"]] = relationship("Workspace", back_populates="documents")
    category: Mapped[Optional["Category"]] = relationship("Category", back_populates="documents")
    subject: Mapped[Optional["Subject"]] = relationship("Subject", back_populates="documents", lazy="selectin")

    # 1. source_document & derived_documents
    source_document: Mapped[Optional["Document"]] = relationship(
        "Document",
        foreign_keys="[Document.source_document_id]",
        primaryjoin="Document.source_document_id == Document.id",
        remote_side="Document.id",
        back_populates="derived_documents",
    )
    derived_documents: Mapped[List["Document"]] = relationship(
        "Document",
        foreign_keys="[Document.source_document_id]",
        primaryjoin="Document.source_document_id == Document.id",
        back_populates="source_document",
    )

    # 2. bundle_parent & bundle_children
    bundle_parent: Mapped[Optional["Document"]] = relationship(
        "Document",
        foreign_keys="[Document.bundle_parent_id]",
        primaryjoin="Document.bundle_parent_id == Document.id",
        remote_side="Document.id",
        back_populates="bundle_children",
    )
    bundle_children: Mapped[List["Document"]] = relationship(
        "Document",
        foreign_keys="[Document.bundle_parent_id]",
        primaryjoin="Document.bundle_parent_id == Document.id",
        back_populates="bundle_parent",
        cascade="all, delete-orphan",
        lazy="select",
    )

    tags: Mapped[List["Tag"]] = relationship("Tag", secondary="document_tags", back_populates="documents", lazy="selectin")
    versions: Mapped[List["DocumentVersion"]] = relationship("DocumentVersion", back_populates="document")
    notes: Mapped[List["Note"]] = relationship("Note", back_populates="document")
    trash_batch: ClassVar[Optional[object]] = None  # Dropped from DB (Phase 4 a2b3c4d5e6f7); kept for model compatibility
    ratings: Mapped[List["DocumentRating"]] = relationship("DocumentRating", back_populates="document", cascade="all, delete-orphan", lazy="selectin")
    activity_logs: Mapped[List["DownloadLog"]] = relationship(
        "DownloadLog", back_populates="document",
        passive_deletes="all", lazy="select"
    )
    stats: Mapped[Optional["DocumentStats"]] = relationship(
        "DocumentStats",
        back_populates="document",
        uselist=False,
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    def __init__(self, **kwargs):
        if kwargs.get("stats") is None:
            from .document_stats import DocumentStats

            kwargs["stats"] = DocumentStats(
                view_count=0,
                download_count=0,
                save_count=0,
                share_count=0,
                unique_viewers=0,
                trending_score=0.0,
            )
        super().__init__(**kwargs)
