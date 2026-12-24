"""Focused Phase 1 tests for document chunking and the index worker."""

import asyncio
import json
import sys
import threading
import types
from unittest.mock import AsyncMock, Mock

import pytest
from sqlalchemy.exc import IntegrityError

from app.services import chunking, index_worker


# ---------------------------------------------------------------------------
# chunking.collect / merge_sources
# ---------------------------------------------------------------------------


def test_markdown_headings_and_content_dedupe():
    markdown = (
        "# Giới thiệu\n\n"
        "Trí tuệ nhân tạo.\n\n"
        "## Chi tiết\n\n"
        "Học sâu.\n"
    )
    content = "Trí  tuệ nhân tạo.\n\nHọc sâu.\n\nChỉ có trong nội dung."

    chunks, coverage = chunking.merge_sources(markdown, content, [], "page")

    assert chunks == [
        {
            "body": "Trí tuệ nhân tạo.",
            "source": "markdown",
            "heading": "Giới thiệu",
            "location": {"section": "Giới thiệu"},
        },
        {
            "body": "Học sâu.",
            "source": "markdown",
            "heading": "Chi tiết",
            "location": {"section": "Chi tiết"},
        },
        {
            "body": "Chỉ có trong nội dung.",
            "source": "content",
            "heading": "",
            "location": {},
        },
    ]
    assert coverage == {"state": "full", "unit": "section", "read": 2, "total": 2}


def test_multiline_markdown_and_page_lines_are_deduped_from_content():
    markdown = "# Mục\n\nDòng một.\nDòng hai.\n"
    content = "Dòng một.\nDòng hai.\nDòng ba."

    chunks, _ = chunking.merge_sources(markdown, content, [], "page")

    assert [chunk["body"] for chunk in chunks] == ["Dòng một.\nDòng hai.", "Dòng ba."]
    assert chunks[1]["source"] == "content"

    chunks, _ = chunking.merge_sources("", content, [(1, "Dòng một.\nDòng hai.")], "page")

    assert [chunk["body"] for chunk in chunks] == ["Dòng một.\nDòng hai.", "Dòng ba."]
    assert chunks[1]["source"] == "content"


def test_page_text_is_deduped_against_markdown_but_new_lines_survive():
    markdown = "# Một\n\nDòng chung.\n"
    pages = [(1, "Dòng chung.\nDòng riêng của trang.")]

    chunks, coverage = chunking.merge_sources(markdown, "", pages, "page")

    assert [chunk["body"] for chunk in chunks] == ["Dòng chung.", "Dòng riêng của trang."]
    assert chunks[0]["source"] == "markdown"
    assert chunks[1] == {
        "body": "Dòng riêng của trang.",
        "source": "page",
        "heading": "",
        "location": {"page": 1},
    }
    assert coverage == {"state": "full", "unit": "page", "read": 1, "total": 1}


def test_vietnamese_long_paragraph_splits_on_word_boundaries():
    text = ("Tiếng Việt có dấu và nhiều khoảng trắng. " * 60).strip()

    pieces = list(chunking.paragraphs(text))

    assert len(pieces) > 1
    assert all(0 < len(piece) <= 1600 for piece in pieces)
    assert " ".join(pieces).split() == text.split()


def test_pdf_units_ocr_only_blank_pages_in_first_five(monkeypatch):
    class FakePage:
        def __init__(self, text):
            self.text = text

        def extract_text(self):
            return self.text

    class FakePdf:
        pages = [
            FakePage("Trang một"),
            FakePage(""),
            FakePage("Trang ba"),
            FakePage(""),
            FakePage("Trang năm"),
            FakePage(""),
        ]

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

    ocr_calls = []

    def convert_from_path(path, first_page, last_page, dpi):
        ocr_calls.append((path, first_page, last_page, dpi))
        return [object()]

    monkeypatch.setitem(sys.modules, "pdfplumber", types.SimpleNamespace(open=lambda path: FakePdf()))
    monkeypatch.setitem(
        sys.modules,
        "pdf2image",
        types.SimpleNamespace(convert_from_path=convert_from_path),
    )
    monkeypatch.setitem(
        sys.modules,
        "pytesseract",
        types.SimpleNamespace(image_to_string=lambda image, lang: f"OCR {lang}"),
    )

    pages = list(chunking.units("fake.pdf", "pdf"))

    assert pages == [
        (1, "Trang một"),
        (2, "OCR vie+eng"),
        (3, "Trang ba"),
        (4, "OCR vie+eng"),
        (5, "Trang năm"),
        (6, ""),
    ]
    assert ocr_calls == [("fake.pdf", 2, 2, 200), ("fake.pdf", 4, 4, 200)]


def test_collect_pdf_mixed_pages_reports_partial_coverage(tmp_path, monkeypatch):
    markdown = tmp_path / "doc.md"
    markdown.write_text("# Trang\n\nAlpha\n", encoding="utf-8")
    original = tmp_path / "doc.pdf"
    original.write_bytes(b"%PDF")
    monkeypatch.setattr(
        chunking,
        "units",
        lambda path, group: iter([(1, "Alpha"), (2, ""), (3, "Gamma")]),
    )

    chunks, coverage = chunking.collect(
        {
            "markdown_path": str(markdown),
            "content": "Gamma\n\nChỉ có trong nội dung.",
            "file_path": str(original),
            "file_type": "application/pdf",
        }
    )

    assert [chunk["body"] for chunk in chunks] == ["Alpha", "Gamma", "Chỉ có trong nội dung."]
    assert chunks[0]["source"] == "markdown"
    assert chunks[0]["location"] == {"section": "Trang", "page": 1}
    assert chunks[1]["source"] == "page"
    assert chunks[1]["location"] == {"page": 3}
    assert chunks[2]["source"] == "content"
    assert coverage == {"state": "partial", "unit": "page", "read": 2, "total": 3}


def test_collect_falls_back_to_content_when_markdown_is_missing(tmp_path):
    chunks, coverage = chunking.collect(
        {
            "markdown_path": None,
            "content": "Nội dung duy nhất.",
            "file_path": str(tmp_path / "missing.txt"),
            "file_type": "text/plain",
        }
    )

    assert [chunk["body"] for chunk in chunks] == ["Nội dung duy nhất."]
    assert chunks[0]["source"] == "content"
    assert coverage == {"state": "full", "unit": "section", "read": 1, "total": 1}


def test_collect_extracts_original_text_when_no_rendition_exists(tmp_path, monkeypatch):
    original = tmp_path / "doc.txt"
    original.write_text("nguồn", encoding="utf-8")
    monkeypatch.setattr(
        chunking,
        "extract_text",
        lambda path, file_type: "Văn bản trích xuất từ tệp gốc.",
    )

    chunks, coverage = chunking.collect(
        {
            "markdown_path": None,
            "content": "",
            "file_path": str(original),
            "file_type": "text/plain",
        }
    )

    assert [chunk["body"] for chunk in chunks] == ["Văn bản trích xuất từ tệp gốc."]
    assert chunks[0]["source"] == "content"
    assert coverage == {"state": "full", "unit": "section", "read": 1, "total": 1}


def test_collect_raises_when_no_source_is_readable(tmp_path, monkeypatch):
    monkeypatch.setattr(chunking, "download_r2_to_temp_file", lambda key: None)
    with pytest.raises(OSError, match="Không đọc được tệp nguồn"):
        chunking.collect(
            {
                "markdown_path": None,
                "content": "",
                "file_path": str(tmp_path / "missing.pdf"),
                "file_type": "application/pdf",
            }
        )


def test_local_storage_path_is_independent_of_worker_cwd():
    from app.core.config import ROOT_DIR

    path = chunking.local_storage_path("storage/1085/sample.pdf")

    assert path == ROOT_DIR / "storage/1085/sample.pdf"
    assert path.is_absolute()


# ---------------------------------------------------------------------------
# index_worker.step
# ---------------------------------------------------------------------------


class FakeResult:
    def __init__(self, rows=None, rowcount=0):
        self.rows = rows or []
        self.rowcount = rowcount

    def mappings(self):
        return self

    def first(self):
        return self.rows[0] if self.rows else None

    def one(self):
        return self.rows[0]

    def scalar_one(self):
        value = self.rows[0]
        if isinstance(value, dict) and len(value) == 1:
            return next(iter(value.values()))
        return value

    def all(self):
        return self.rows


class FakeDB:
    def __init__(self, row=None, has_chunks=True, batch=None, recover_rows=None,
                 missing=0, publish_conflict=False, publish_attempts=0):
        self.row = row
        self.has_chunks = has_chunks
        self.batch = batch or []
        self.recover_rows = recover_rows or []
        self.missing = missing
        self.publish_conflict = publish_conflict
        self.publish_attempts = publish_attempts
        self.attempts = (row or {}).get("attempts", 0)
        self.stored = set()
        self.executed = []
        self.scalar_calls = []
        self.owned = True
        self.claimed = False

    async def execute(self, statement, params=None):
        sql = " ".join(str(statement).split())
        self.executed.append((sql, params))
        if "FOR UPDATE OF r SKIP LOCKED" in sql:
            if self.claimed or not self.row:
                return FakeResult()
            self.claimed = True
            return FakeResult([self.row])
        if sql.startswith("UPDATE document_index_runs SET status='processing'"):
            return FakeResult(rowcount=1 if self.row else 0)
        if sql.startswith("SELECT id FROM document_index_runs") and "FOR UPDATE" in sql:
            return FakeResult([{"id": self.row["id"]}] if self.owned else [])
        if sql.startswith("UPDATE document_index_runs") and "recovery_count = recovery_count + 1" in sql:
            return FakeResult(self.recover_rows)
        if sql.startswith("INSERT INTO document_chunks"):
            return FakeResult()
        if sql.startswith("SELECT id,body FROM document_chunks"):
            return FakeResult(self.batch)
        if sql.startswith("UPDATE document_chunks SET embedding"):
            stored = {item["chunk_id"] for item in params or []}
            self.stored.update(stored)
            self.batch = [item for item in self.batch if item["id"] not in stored]
            # asyncpg returns -1 for executemany with more than one parameter set.
            return FakeResult(rowcount=-1 if len(params or []) > 1 else len(params or []))
        if sql.startswith("SELECT count(*) FROM document_chunks WHERE run_id"):
            ids = set(params["ids"] if params else [])
            return FakeResult([{"count": len(ids & self.stored)}])
        if "SELECT r.document_id, r.checksum, r.model" in sql:
            return FakeResult([{
                "document_id": self.row["document_id"],
                "checksum": self.row["checksum"],
                "model": self.row["model"],
            }])
        if "count(*) FILTER (WHERE embedding IS NULL)" in sql:
            return FakeResult([{"missing": self.missing, "total": 3}])
        if "SELECT publish_attempts FROM document_index_runs" in sql:
            return FakeResult([{"publish_attempts": self.publish_attempts}])
        if self.publish_conflict and "SET is_active=true" in sql:
            raise IntegrityError("UPDATE", {}, Exception("unique active-run conflict"))
        if "UPDATE document_index_runs" in sql and "lease_owner=NULL" in sql:
            return FakeResult(rowcount=1)
        return FakeResult()

    async def scalar(self, statement, params=None):
        sql = " ".join(str(statement).split())
        self.scalar_calls.append((sql, params))
        if "SELECT EXISTS" in sql:
            return self.has_chunks
        if "SELECT attempts FROM document_index_runs" in sql:
            return self.attempts
        if sql.startswith("SELECT count(*) FROM document_chunks WHERE run_id"):
            ids = set((params or {}).get("ids", []))
            return len(ids & self.stored)
        return None


class FakeNested:
    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False


class FakeBegin:
    def __init__(self, db):
        self.db = db

    async def __aenter__(self):
        return self.db

    async def __aexit__(self, *exc):
        return False


class FakeSessionFactory:
    def __init__(self, db):
        self.db = db

    def begin(self):
        return FakeBegin(self.db)


def _row(model="provider|embed-v1|2", attempts=0):
    return {
        "id": 7,
        "document_id": 1085,
        "model": model,
        "attempts": attempts,
        "checksum": "checksum-v1",
        "file_path": "/tmp/source.pdf",
        "content": "Nội dung",
        "markdown_path": None,
        "file_type": "application/pdf",
    }


def _install(monkeypatch, db, *, embed=None, collect_fn=None):
    monkeypatch.setattr(index_worker, "AsyncSessionLocal", FakeSessionFactory(db))
    monkeypatch.setattr(index_worker.embedding_service, "model_key",
                        lambda: "provider|embed-v1|2")
    if embed is None:
        embed = AsyncMock(side_effect=lambda texts, **kwargs: [[0.1, 0.2] for _ in texts])
    monkeypatch.setattr(index_worker.embedding_gateway, "embed_for_worker", embed)
    if collect_fn is not None:
        monkeypatch.setattr(index_worker, "collect", collect_fn)
    return embed


def test_split_batches_respects_effective_tpm_capacity():
    batch = [{"body": "123456789"}, {"body": "abcdefghij"}]
    groups = index_worker._split_batches(batch, batch_size=8, max_tokens=0, bucket_capacity=4)
    assert [len(group) for group in groups] == [1, 1]


@pytest.mark.asyncio
async def test_mark_retry_caps_transient_attempts(monkeypatch):
    db = FakeDB(row=_row(attempts=4))
    _install(monkeypatch, db)
    monkeypatch.setattr(index_worker.settings, "INDEX_MAX_RETRIES", 5)

    await index_worker.mark_retry(_row(attempts=4), "owner", 1, "Transient", increment=True)

    update = next(params for sql, params in db.executed if "status=:status" in sql)
    assert update["status"] == "failed"
    assert update["max_retries"] == 5


@pytest.mark.asyncio
async def test_step_selection_guards_stale_checksum_deleted_and_skip_locked(monkeypatch):
    db = FakeDB(row=None)
    _install(monkeypatch, db)

    assert await index_worker.step() is False

    selection = next(sql for sql, _ in db.executed if "FOR UPDATE OF r SKIP LOCKED" in sql)
    assert "r.status IN ('pending','retry')" in selection
    assert "d.checksum=r.checksum" in selection
    assert "NOT d.is_deleted" in selection
    assert "ORDER BY r.next_attempt, r.id" in selection


@pytest.mark.asyncio
async def test_scoped_worker_does_not_claim_other_documents(monkeypatch):
    db = FakeDB()
    _install(monkeypatch, db)
    assert await index_worker.step(1083) is False
    sql, params = db.executed[0]
    assert "OR d.id=:document_id" in sql
    assert params == {"document_id": 1083}


@pytest.mark.asyncio
async def test_step_reuses_existing_chunks_without_recollecting(monkeypatch):
    db = FakeDB(row=_row(), has_chunks=True)
    collect_fn = Mock(side_effect=AssertionError("collect must not run"))
    _install(monkeypatch, db, collect_fn=collect_fn)

    assert await index_worker.step() is True

    collect_fn.assert_not_called()
    sqls = [sql for sql, _ in db.executed]
    assert not any(sql.startswith("INSERT INTO document_chunks") for sql in sqls)
    assert any("SET is_active=false,status='obsolete'" in sql for sql in sqls)
    assert any("SET is_active=true, attempts=0" in sql for sql in sqls)


@pytest.mark.asyncio
async def test_step_collects_and_inserts_chunks_once(monkeypatch):
    db = FakeDB(row=_row(), has_chunks=False)
    chunks = [{
        "body": "Đoạn văn.",
        "heading": "Mục",
        "source": "markdown",
        "location": {"section": "Mục"},
    }]
    coverage = {"state": "full", "unit": "section", "read": 1, "total": 1}
    collect_fn = Mock(return_value=(chunks, coverage))
    _install(monkeypatch, db, collect_fn=collect_fn)

    assert await index_worker.step() is True

    collect_fn.assert_called_once()
    insert = next(
        (params for sql, params in db.executed if sql.startswith("INSERT INTO document_chunks")),
        None,
    )
    assert insert == [{
        "body": "Đoạn văn.",
        "heading": "Mục",
        "source": "markdown",
        "location": json.dumps({"section": "Mục"}),
        "id": 7,
        "ordinal": 0,
    }]
    assert any(
        "SET coverage" in sql and params["coverage"] == json.dumps(coverage)
        for sql, params in db.executed
    )


@pytest.mark.asyncio
async def test_step_embeds_missing_chunks_in_configured_batches(monkeypatch):
    db = FakeDB(
        row=_row(),
        batch=[{"id": 21, "body": "Đoạn một"}, {"id": 22, "body": "Đoạn hai"}],
    )
    embed = _install(monkeypatch, db)
    embed.side_effect = [[[0.1, 0.2]], [[0.3, 0.4]]]
    monkeypatch.setattr(index_worker.settings, "EMBEDDING_BATCH_SIZE", 1)
    demo_messages = []
    monkeypatch.setattr(index_worker, "demo_info", demo_messages.append)

    assert await index_worker.step() is True

    assert [call.args[0] for call in embed.await_args_list] == [["Đoạn một"], ["Đoạn hai"]]
    updates = [params for sql, params in db.executed if sql.startswith("UPDATE document_chunks SET embedding")]
    assert updates == [
        [{"id": 7, "chunk_id": 21, "embedding": json.dumps([0.1, 0.2])}],
        [{"id": 7, "chunk_id": 22, "embedding": json.dumps([0.3, 0.4])}],
    ]
    assert any("Đang tạo embedding batch 1" in message for message in demo_messages)
    assert any("Đã lưu 1 vector từ batch 2" in message for message in demo_messages)
    assert any("Embedding hoàn tất" in message for message in demo_messages)


@pytest.mark.asyncio
async def test_step_rate_limited_does_not_increment_attempts(monkeypatch):
    from app.services.embedding_errors import EmbeddingRateLimited

    db = FakeDB(row=_row(), batch=[{"id": 21, "body": "Đoạn"}])
    embed = _install(monkeypatch, db)
    embed.side_effect = EmbeddingRateLimited(seconds=60, scope="minute")
    monkeypatch.setattr(index_worker.settings, "EMBEDDING_BATCH_SIZE", 1)
    demo_warnings = []
    monkeypatch.setattr(index_worker, "demo_warning", demo_warnings.append)

    assert await index_worker.step() is True

    retry = next(
        (params for sql, params in db.executed if "rate_limit_count=rate_limit_count" in sql),
        None,
    )
    assert retry is not None
    assert retry["increment"] == 0
    assert retry["rate_increment"] == 1
    assert "RateLimited: scope=minute" in retry["error"]
    assert not any("SET is_active=true" in sql for sql, _ in db.executed)
    assert any("giới hạn quota" in message for message in demo_warnings)


@pytest.mark.asyncio
async def test_step_rate_limited_day_waits_until_midnight(monkeypatch):
    from app.services.embedding_errors import EmbeddingRateLimited
    from app.services.embedding_rate_limit import seconds_until_pacific_midnight

    # embed() already resolves a day-scoped 429 to Pacific midnight.
    wait = seconds_until_pacific_midnight()
    db = FakeDB(row=_row(), batch=[{"id": 21, "body": "Đoạn"}])
    embed = _install(monkeypatch, db)
    embed.side_effect = EmbeddingRateLimited(seconds=wait, scope="day")
    monkeypatch.setattr(index_worker.settings, "EMBEDDING_BATCH_SIZE", 1)

    await index_worker.step()

    retry = next(
        (params for sql, params in db.executed if "rate_limit_count=rate_limit_count" in sql),
        None,
    )
    assert retry["wait"] >= wait - 1


@pytest.mark.asyncio
async def test_step_client_error_marks_failed_immediately(monkeypatch):
    from app.services.embedding_errors import EmbeddingClientError

    db = FakeDB(row=_row(), batch=[{"id": 21, "body": "Đoạn"}])
    embed = _install(monkeypatch, db)
    embed.side_effect = EmbeddingClientError(400, "bad input")

    await index_worker.step()

    failed = next((params for sql, params in db.executed if "status=:status" in sql), None)
    assert failed["status"] == "failed"
    assert failed["increment"] == 1
    assert "ClientError" in failed["error"]


@pytest.mark.asyncio
async def test_step_source_missing_marks_failed(monkeypatch):
    db = FakeDB(row=_row(), has_chunks=False)
    _install(monkeypatch, db, collect_fn=Mock(side_effect=FileNotFoundError("/tmp/missing")))

    await index_worker.step()

    failed = next((params for sql, params in db.executed if "status=:status" in sql), None)
    assert failed["status"] == "failed"
    assert "SourceMissing" in failed["error"]


@pytest.mark.asyncio
async def test_step_oserror_marks_retry(monkeypatch):
    db = FakeDB(row=_row(), has_chunks=False)
    _install(monkeypatch, db, collect_fn=Mock(side_effect=OSError("disk busy")))

    await index_worker.step()

    retry = next((params for sql, params in db.executed if "status=:status" in sql), None)
    assert retry["status"] == "retry"
    assert retry["increment"] == 1
    assert "OSError" in retry["error"]


@pytest.mark.asyncio
async def test_step_lease_lost_stops_writes(monkeypatch):
    db = FakeDB(row=_row(), batch=[{"id": 21, "body": "Đoạn"}])
    _install(monkeypatch, db)
    monkeypatch.setattr(index_worker, "_lock_owned", AsyncMock(side_effect=index_worker.LeaseLost()))

    assert await index_worker.step() is True

    assert not any(sql.startswith("UPDATE document_chunks SET embedding") for sql, _ in db.executed)
    assert not any("SET is_active=true" in sql for sql, _ in db.executed)


@pytest.mark.asyncio
async def test_recover_stale_leases_uses_retry_and_increments_recovery(monkeypatch):
    db = FakeDB(recover_rows=[{"id": 7, "document_id": 1085}])
    monkeypatch.setattr(index_worker, "AsyncSessionLocal", FakeSessionFactory(db))

    assert await index_worker.recover_stale_leases() == 1

    sql, params = next(
        (item for item in db.executed if "recovery_count = recovery_count + 1" in item[0]),
        (None, None),
    )
    assert "attempts" not in sql
    assert "lease_owner = NULL" in sql
    assert params["max_recoveries"] == index_worker.settings.INDEX_MAX_RECOVERIES


@pytest.mark.asyncio
async def test_failed_run_is_not_claimed(monkeypatch):
    db = FakeDB(row=None)
    _install(monkeypatch, db)

    assert await index_worker.step() is False
    selection = next(sql for sql, _ in db.executed if "FOR UPDATE OF r SKIP LOCKED" in sql)
    assert "status IN ('pending','retry')" in selection
    assert "'processing'" not in selection


@pytest.mark.asyncio
async def test_two_workers_only_one_claims_the_run(monkeypatch):
    db = FakeDB(row=_row(), has_chunks=False)
    started = threading.Event()
    release = threading.Event()
    calls = []

    def blocking_collect(row):
        calls.append(row["id"])
        started.set()
        release.wait(timeout=5)
        return [], {"state": "unknown", "unit": "page", "read": 0, "total": 0}

    _install(monkeypatch, db, collect_fn=blocking_collect)

    first = asyncio.create_task(index_worker.step())
    await asyncio.to_thread(started.wait, 5)

    second = asyncio.create_task(index_worker.step())
    assert await second is False

    release.set()
    assert await first is True
    assert calls == [7]


@pytest.mark.asyncio
async def test_step_commits_each_batch_before_publish_failure(monkeypatch):
    """Batch vectors stay committed when publish hits the unique-active conflict."""
    db = FakeDB(
        row=_row(),
        batch=[{"id": 21, "body": "Đoạn một"}, {"id": 22, "body": "Đoạn hai"}],
        publish_conflict=True,
        publish_attempts=2,
    )
    embed = _install(monkeypatch, db)
    embed.side_effect = [[[0.1, 0.2]], [[0.3, 0.4]]]
    monkeypatch.setattr(index_worker.settings, "EMBEDDING_BATCH_SIZE", 1)

    assert await index_worker.step() is True

    # Both batches were committed before the failing publish.
    assert [call.args[0] for call in embed.await_args_list] == [["Đoạn một"], ["Đoạn hai"]]
    stored = [
        params for sql, params in db.executed
        if sql.startswith("UPDATE document_chunks SET embedding")
    ]
    assert len(stored) == 2
    assert db.batch == []

    # Publish conflict is recorded without re-embedding.
    conflict = next(
        (params for sql, params in db.executed if "publish_attempts=:attempts" in sql),
        None,
    )
    assert conflict is not None
    assert conflict["attempts"] == 3
    assert conflict["status"] == "retry"
    assert "PublishConflict" in conflict["error"]
    # The activation was attempted but rejected by the unique-active index.
    assert any("SET is_active=true" in sql for sql, _ in db.executed)


@pytest.mark.asyncio
async def test_step_publish_attempts_cap_marks_failed(monkeypatch):
    db = FakeDB(
        row=_row(),
        batch=[{"id": 21, "body": "Đoạn"}],
        publish_conflict=True,
        publish_attempts=index_worker.settings.INDEX_MAX_PUBLISH_RETRIES - 1,
    )
    embed = _install(monkeypatch, db)
    embed.side_effect = [[[0.1, 0.2]]]

    await index_worker.step()

    conflict = next(
        (params for sql, params in db.executed if "publish_attempts=:attempts" in sql),
        None,
    )
    assert conflict["status"] == "failed"
    assert embed.await_count == 1


@pytest.mark.asyncio
async def test_publish_does_not_set_ready_with_null_embedding(monkeypatch):
    db = FakeDB(row=_row(), batch=[{"id": 21, "body": "Đoạn"}], missing=1)
    _install(monkeypatch, db)

    await index_worker.step()

    incomplete = next(
        (sql for sql, _ in db.executed if "CoverageIncomplete" in sql),
        None,
    )
    assert incomplete is not None
    assert "status='retry'" in incomplete
    assert not any("SET is_active=true" in sql for sql, _ in db.executed)


@pytest.mark.asyncio
async def test_mark_retry_requires_live_lease(monkeypatch):
    db = FakeDB(row=_row())
    db.owned = False
    _install(monkeypatch, db)

    with pytest.raises(index_worker.LeaseLost):
        await index_worker.mark_retry(_row(), "owner", 5, "boom")

    assert not any("status=:status" in sql for sql, _ in db.executed)


@pytest.mark.asyncio
async def test_heartbeat_failure_cancels_main_work(monkeypatch):
    started = asyncio.Event()

    async def failing_heartbeat(run_id, owner):
        started.set()
        raise index_worker.LeaseLost()

    async def slow_work(row, owner):
        started.set()
        await asyncio.sleep(60)

    monkeypatch.setattr(index_worker, "heartbeat", failing_heartbeat)
    monkeypatch.setattr(index_worker, "run_owned_work", slow_work)

    with pytest.raises(index_worker.LeaseLost):
        await index_worker.supervised_work(_row(), "owner")

    assert started.is_set()


@pytest.mark.asyncio
async def test_claim_owner_is_created_before_atomic_claim(monkeypatch):
    seen = []

    async def fake_claim(document_id, owner):
        seen.append(owner)
        return None

    monkeypatch.setattr(index_worker, "claim_run", fake_claim)

    assert await index_worker.step() is False
    assert len(seen) == 1
    assert len(seen[0]) == 36  # uuid4 string


@pytest.mark.asyncio
async def test_step_commits_multi_chunk_batch_with_rowcount_minus_one(monkeypatch):
    """asyncpg reports -1 for executemany; vectors must still be committed."""
    db = FakeDB(
        row=_row(),
        batch=[{"id": 21, "body": "Đoạn một"}, {"id": 22, "body": "Đoạn hai"}],
    )
    embed = _install(monkeypatch, db)
    embed.side_effect = [[[0.1, 0.2], [0.3, 0.4]]]
    monkeypatch.setattr(index_worker.settings, "EMBEDDING_BATCH_SIZE", 2)

    assert await index_worker.step() is True

    assert embed.await_count == 1
    assert db.batch == []
    assert db.stored == {21, 22}
    assert any("SET is_active=true" in sql for sql, _ in db.executed)
    assert not any("lease_lost" in str(params) for _, params in db.executed)
