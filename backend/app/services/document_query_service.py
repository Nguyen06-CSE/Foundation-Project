# backend/app/services/document_query_service.py

from datetime import UTC, datetime, timedelta
from typing import Optional, List, Dict, Any, Tuple
from sqlalchemy import select, func, or_, and_, text, bindparam
from sqlalchemy.orm import selectinload, defer
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.document import Document
from app.models.document_stats import DocumentStats
from app.models.document_tag import document_tags
from app.models.folder import Folder
from app.models.folder_tag import FolderTag
from app.models.tag import Tag
from app.models.download_log import DownloadLog
from app.constants.activity_actions import ActivityAction
from app.schemas.document import DocumentListOut, DocumentOut, ProcessingOut
from app.services import index_progress
from app.services.evidence_text import build_summary_text, format_preview_text

CODE_EXTENSIONS = [
    "py", "js", "ts", "jsx", "tsx", "cpp", "c", "h", "java", "cs",
    "go", "rs", "php", "rb", "swift", "kt", "scala", "r", "m",
    "sql", "json", "yaml", "yml", "toml", "xml", "csv",
    "html", "css", "scss", "sass", "less", "svelte", "vue",
    "sh", "bash", "zsh", "fish", "ps1", "bat", "cmd",
    "md", "mdx", "rst", "tex"
]


def public_index_status(status: Optional[str]) -> Optional[str]:
    """Keep the internal `processing` lease state out of list/detail APIs."""
    if status == "processing":
        return "pending"
    return status


def _resolve_within_start(within: Optional[str], now: datetime) -> Optional[datetime]:
    """Chuyển giá trị today/7 ngày/30 ngày/năm nay thành mốc thời gian có timezone."""
    if not within:
        return None

    value = within.strip().lower()
    tz = now.tzinfo
    start_of_today = datetime(now.year, now.month, now.day, tzinfo=tz)

    if value == "today":
        return start_of_today
    if value == "last_7_days":
        return start_of_today - timedelta(days=7)
    if value == "last_30_days":
        return start_of_today - timedelta(days=30)
    if value == "this_year":
        return datetime(now.year, 1, 1, tzinfo=tz)
    return None


class DocumentQueryService:
    """
    Dịch vụ truy vấn và lọc tài liệu phía máy chủ (Server-side Filtering & Pagination).
    Hỗ trợ cả kho cá nhân và nhóm làm việc, tích hợp:
    - Tìm kiếm đa trường (tên, nhãn dán, nội dung bundle con)
    - Phân trang offset ổn định kèm 'has_more' (không chạy count(*) lặp lại không cần thiết)
    - Bộ lọc thư mục theo tag
    - Bộ lọc danh mục (tab: pdf, image, document, code, other)
    - Bộ lọc thời gian tải lên và thời gian mở gần đây (từ activity log)
    """

    @classmethod
    async def query_documents(
        cls,
        db: AsyncSession,
        current_user_id: int,
        *,
        scope: str = "personal",
        workspace_id: Optional[int] = None,
        folder_id: Optional[int] = None,
        q: Optional[str] = None,
        tag_id: Optional[int] = None,
        category: Optional[str] = None,
        file_type: Optional[str] = None,
        uploaded_within: Optional[str] = None,
        accessed_within: Optional[str] = None,
        owner_id: Optional[int] = None,
        sort: str = "trending",
        page: int = 1,
        page_size: int = 20,
    ) -> Dict[str, Any]:
        offset = (page - 1) * page_size
        fetch_limit = page_size + 1

        # 1. Base Query
        query = (
            select(Document, DocumentStats)
            .outerjoin(DocumentStats, DocumentStats.document_id == Document.id)
            .options(
                defer(Document.content),
                defer(Document.search_vector),
                selectinload(Document.tags),
                selectinload(Document.owner),
            )
        )

        if scope == "personal":
            query = query.where(
                Document.owner_id == current_user_id,
                Document.workspace_id == workspace_id if workspace_id is not None else Document.workspace_id.is_(None),
                Document.is_deleted == False,
                Document.is_public == False,
                Document.bundle_parent_id.is_(None),
            )
        else:  # group
            query = query.where(
                Document.workspace_id == workspace_id,
                Document.is_deleted == False,
                Document.bundle_parent_id.is_(None),
            )

        if scope == "group" and owner_id is not None:
            query = query.where(Document.owner_id == owner_id)

        # 2. Bộ lọc Thư mục (Folder) theo cơ chế Tag
        if folder_id is not None:
            ft_res = await db.execute(
                select(FolderTag.tag_id).where(FolderTag.folder_id == folder_id)
            )
            f_tag_ids = [r[0] for r in ft_res.all()]
            if f_tag_ids:
                # Thuộc folder nếu mang bất kỳ tag nào của folder
                query = query.where(
                    Document.id.in_(
                        select(document_tags.c.document_id).where(
                            document_tags.c.tag_id.in_(f_tag_ids)
                        )
                    )
                )
            else:
                # Folder rỗng tag -> Không có tài liệu nào khớp
                return {
                    "items": [],
                    "total": 0,
                    "page": page,
                    "page_size": page_size,
                    "total_pages": 0,
                    "has_more": False,
                }

        # 3. Bộ lọc Tag (kèm Bundle rule 2.4: hiện bundle nếu con khớp)
        if tag_id is not None:
            doc_has_tag = Document.id.in_(
                select(document_tags.c.document_id).where(document_tags.c.tag_id == tag_id)
            )
            bundle_has_tag_child = Document.id.in_(
                select(Document.bundle_parent_id).where(
                    Document.bundle_parent_id.is_not(None),
                    Document.is_deleted == False,
                    Document.id.in_(
                        select(document_tags.c.document_id).where(document_tags.c.tag_id == tag_id)
                    )
                )
            )
            query = query.where(or_(doc_has_tag, bundle_has_tag_child))

        # 4. Tìm kiếm từ khóa `q` (kèm Bundle rule 2.4)
        if q:
            search_str = f"%{q.strip().lower()}%"
            # Khớp tên tài liệu hoặc tên nhãn
            doc_matches_q = or_(
                func.lower(Document.title).like(search_str),
                Document.id.in_(
                    select(document_tags.c.document_id)
                    .join(Tag, Tag.id == document_tags.c.tag_id)
                    .where(func.lower(Tag.name).like(search_str))
                )
            )
            # Khớp con của bundle
            bundle_matches_child_q = Document.id.in_(
                select(Document.bundle_parent_id).where(
                    Document.bundle_parent_id.is_not(None),
                    Document.is_deleted == False,
                    or_(
                        func.lower(Document.title).like(search_str),
                        Document.id.in_(
                            select(document_tags.c.document_id)
                            .join(Tag, Tag.id == document_tags.c.tag_id)
                            .where(func.lower(Tag.name).like(search_str))
                        )
                    )
                )
            )
            query = query.where(or_(doc_matches_q, bundle_matches_child_q))

        ft_col = func.coalesce(func.lower(Document.file_type), "")
        fp_col = func.coalesce(func.lower(Document.file_path), "")

        # 5. Bộ lọc Loại file theo Dropdown `file_type`
        if file_type:
            clean_ft = file_type.strip().lower()
            query = query.where(
                or_(
                    ft_col == clean_ft,
                    ft_col.like(f"%{clean_ft}%"),
                    fp_col.like(f"%.{clean_ft}"),
                )
            )

        # 6. Bộ lọc Category (Tab)
        if category and category != "all":
            cat = category.strip().lower()
            if cat == "pdf":
                query = query.where(
                    or_(
                        ft_col.like("%pdf%"),
                        fp_col.like("%.pdf"),
                    )
                )
            elif cat == "image":
                query = query.where(
                    or_(
                        ft_col.like("image/%"),
                        *[fp_col.like(f"%.{ext}") for ext in ["jpg", "jpeg", "png", "webp", "svg", "gif"]],
                    )
                )
            elif cat == "document":
                doc_exts = ["doc", "docx", "ppt", "pptx", "xls", "xlsx", "txt"]
                query = query.where(
                    or_(
                        ft_col.like("%word%"),
                        ft_col.like("%presentation%"),
                        ft_col.like("%spreadsheet%"),
                        *[fp_col.like(f"%.{ext}") for ext in doc_exts],
                    )
                )
            elif cat == "code":
                query = query.where(
                    or_(*[fp_col.like(f"%.{ext}") for ext in CODE_EXTENSIONS])
                )
            elif cat == "other":
                known_conditions = [
                    ft_col.like("%pdf%"),
                    fp_col.like("%.pdf"),
                    ft_col.like("image/%"),
                    *[fp_col.like(f"%.{ext}") for ext in ["jpg", "jpeg", "png", "webp", "svg", "gif"]],
                    ft_col.like("%word%"),
                    ft_col.like("%presentation%"),
                    ft_col.like("%spreadsheet%"),
                    *[fp_col.like(f"%.{ext}") for ext in ["doc", "docx", "ppt", "pptx", "xls", "xlsx", "txt"]],
                    *[fp_col.like(f"%.{ext}") for ext in CODE_EXTENSIONS],
                ]
                query = query.where(~or_(*known_conditions))

        # 7. Bộ lọc Thời gian tải lên `uploaded_within` và lần mở gần đây `accessed_within`
        now = datetime.now(UTC)

        uploaded_start = _resolve_within_start(uploaded_within, now)
        if uploaded_start is not None:
            query = query.where(Document.created_at >= uploaded_start)

        accessed_start = _resolve_within_start(accessed_within, now)
        if accessed_start is not None:
            # Chỉ giữ lại tài liệu có ít nhất 1 lần mở của chính user này trong khung thời gian.
            # Dùng chung log với phần /stats (DownloadLog), tính cả action legacy "view".
            opened_doc_ids = select(DownloadLog.document_id).where(
                DownloadLog.user_id == current_user_id,
                DownloadLog.action.in_([ActivityAction.VIEWED, "view"]),
                DownloadLog.created_at >= accessed_start,
            )
            query = query.where(Document.id.in_(opened_doc_ids))

        # 8. Tính total chỉ ở trang 1 (tránh count(*) đắt đỏ ở các trang sau)
        total = 0
        if page == 1:
            count_query = select(func.count()).select_from(query.subquery())
            total = (await db.execute(count_query)).scalar() or 0

        # 9. Sắp xếp (Sort) có khóa phụ id.desc() đảm bảo ổn định
        if sort == "newest":
            query = query.order_by(Document.created_at.desc(), Document.id.desc())
        elif sort == "views":
            query = query.order_by(
                func.coalesce(DocumentStats.view_count, 0).desc(),
                Document.created_at.desc(),
                Document.id.desc(),
            )
        elif sort == "title":
            query = query.order_by(Document.title.asc(), Document.id.desc())
        else:  # "trending"
            query = query.order_by(
                func.coalesce(DocumentStats.trending_score, 0.0).desc(),
                Document.id.desc(),
            )

        # 10. Truy vấn dữ liệu với limit = page_size + 1 để xác định has_more
        query = query.offset(offset).limit(fetch_limit)
        result = await db.execute(query)
        rows = result.all()

        has_more = len(rows) > page_size
        items_rows = rows[:page_size]
        items = [doc for doc, _ in items_rows]

        # 11. Hydrate bundle_children_count
        bundle_ids = [d.id for d in items if d.is_bundle]
        counts_map = {}
        if bundle_ids:
            counts_res = await db.execute(
                select(Document.bundle_parent_id, func.count(Document.id))
                .where(Document.bundle_parent_id.in_(bundle_ids), Document.is_deleted == False)
                .group_by(Document.bundle_parent_id)
            )
            counts_map = dict(counts_res.all())

        # 12. Hydrate personal_views_map
        doc_ids = [d.id for d in items]
        personal_views_map = {}
        if doc_ids:
            p_res = await db.execute(
                select(DownloadLog.document_id, func.count(DownloadLog.id))
                .where(
                    DownloadLog.document_id.in_(doc_ids),
                    DownloadLog.user_id == current_user_id,
                    DownloadLog.action.in_([ActivityAction.VIEWED, "view"]),
                )
                .group_by(DownloadLog.document_id)
            )
            personal_views_map = dict(p_res.all())

        # 13. Lấy preview theo batch cho các tài liệu trên trang (không query riêng từng doc, không nạp content)
        non_bundle_ids = [d.id for d in items if not d.is_bundle]
        previews: dict[int, Optional[str]] = {}
        if non_bundle_ids:
            preview_stmt = text("""
                WITH active_runs AS (
                  SELECT
                    r.id AS run_id,
                    r.document_id,
                    r.summary
                  FROM document_index_runs r
                  JOIN documents d ON d.id = r.document_id
                  WHERE r.document_id IN :doc_ids
                    AND r.is_active
                    AND r.checksum = d.checksum
                ),
                ranked_chunks AS (
                  SELECT
                    a.document_id,
                    c.body,
                    ROW_NUMBER() OVER (
                      PARTITION BY a.document_id
                      ORDER BY
                        CASE
                          WHEN lower(coalesce(c.heading, '')) ~* '(tóm tắt|tổng quan|giới thiệu|mục tiêu|tom tat|tong quan|gioi thieu|muc tieu|overview|abstract|introduction)' THEN 1
                          ELSE 2
                        END,
                        c.ordinal ASC
                    ) AS rn
                  FROM active_runs a
                  JOIN document_chunks c ON c.run_id = a.run_id
                  WHERE (a.summary IS NULL OR jsonb_typeof(a.summary) <> 'array' OR jsonb_array_length(a.summary) = 0)
                    AND length(trim(c.body)) >= 40
                    AND coalesce(c.heading, '') !~* '(mục lục|table of contents|contents)'
                    AND c.body !~* '^(#+\\s+[^\\n]+$)'
                )
                SELECT
                  a.document_id,
                  a.summary,
                  rc.body AS chunk_body
                FROM active_runs a
                LEFT JOIN ranked_chunks rc ON rc.document_id = a.document_id AND rc.rn = 1
            """).bindparams(bindparam("doc_ids", expanding=True))
            try:
                p_res = await db.execute(preview_stmt, {"doc_ids": non_bundle_ids})
                for r in p_res.mappings():
                    d_id = r["document_id"]
                    sum_val = r["summary"]
                    chunk_val = r["chunk_body"]

                    text_content = None
                    if sum_val and isinstance(sum_val, list):
                        sum_text = build_summary_text(sum_val)
                        if sum_text:
                            text_content = sum_text
                    elif sum_val and isinstance(sum_val, str):
                        text_content = sum_val

                    if not text_content and chunk_val:
                        text_content = chunk_val

                    if text_content:
                        previews[d_id] = format_preview_text(text_content, 400)
            except Exception:
                # Bỏ qua nhẹ nhàng nếu môi trường kiểm thử không có bảng index
                pass

        # 14. Map kết quả sang DocumentListOut
        processing_map = await index_progress.for_documents(
            db, [doc.id for doc, _ in items_rows], current_user_id
        )
        items_out = []
        for doc, stats in items_rows:
            doc_out = DocumentListOut.model_validate(doc)
            doc_out.preview_text = previews.get(doc.id, None)
            if doc.is_bundle:
                doc_out.bundle_children_count = counts_map.get(doc.id, 0)
            doc_out.trending_score = float(stats.trending_score) if stats else 0.0
            doc_out.view_count = int(stats.view_count) if stats else 0
            doc_out.download_count = int(stats.download_count) if stats else 0
            doc_out.share_count = int(stats.share_count) if stats else 0
            doc_out.personal_view_count = int(personal_views_map.get(doc.id, 0))
            processing = processing_map.get(doc.id)
            doc_out.processing = ProcessingOut.model_validate(processing) if processing else None
            doc_out.index_status = index_progress.legacy_status(
                processing["state"] if processing else None
            )
            items_out.append(doc_out)

        total_pages = (total + page_size - 1) // page_size if total > 0 and page_size > 0 else 1

        return {
            "items": items_out,
            "total": total,
            "page": page,
            "page_size": page_size,
            "total_pages": total_pages,
            "has_more": has_more,
        }
