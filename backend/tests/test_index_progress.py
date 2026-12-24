"""Contract for the public processing object and the Markdown summary."""

from app.services import index_progress
from app.services.evidence_text import build_summary_markdown, prose_sentences, summarize


def run(**overrides):
    base = dict(
        run_id=7,
        status="processing",
        last_error=None,
        next_attempt=None,
        heartbeat_at=None,
        progress_at=None,
        can_write=False,
        heartbeat_stale=False,
        server_time="2026-12-03T10:00:00+00:00",
    )
    base.update(overrides)
    return base


def chunk(body, heading="Mục", chunk_id=1, page=None):
    return {
        "chunk_id": chunk_id,
        "document_id": 1,
        "run_id": 2,
        "text": body,
        "heading": heading,
        "source": "markdown",
        "location": {"page": page} if page else {},
        "url": "/personal/documents/1?tab=content",
    }


# ---------------------------------------------------------------------------
# reason_code / state / stage
# ---------------------------------------------------------------------------


def test_reason_code_maps_only_the_worker_prefix():
    assert index_progress.reason_code("QuotaWait: wait=58.0s") == "local_quota"
    assert index_progress.reason_code("RateLimited: scope=rpm wait=58.0s") == "provider_quota"
    assert index_progress.reason_code("SourceMissing: no such file") == "missing_source"
    assert index_progress.reason_code("ConfigError: thiếu key") == "invalid_config"
    assert index_progress.reason_code("ConfigRequired: input_limit=tokens=9000") == "input_limit"
    assert index_progress.reason_code("ClientError: 400") == "rejected_request"
    assert index_progress.reason_code("PublishConflict: attempts=3") == "publish_conflict"
    assert index_progress.reason_code("LeaseRecoveryExceeded") == "retry_exhausted"
    assert index_progress.reason_code("CoverageIncomplete") == "transient_error"
    assert index_progress.reason_code("OSError: disk") == "transient_error"
    assert index_progress.reason_code("RuntimeError: bí mật") == "unexpected_error"
    assert index_progress.reason_code(None) is None


def test_state_and_stage_follow_durable_columns():
    assert index_progress.public_state("processing") == "running"
    assert index_progress.public_state("retry") == "waiting"
    assert index_progress.public_state("obsolete") is None
    assert index_progress.public_stage("pending", 0, 0) is None
    assert index_progress.public_stage("processing", 0, 0) == "collecting"
    assert index_progress.public_stage("processing", 4, 2) == "embedding"
    assert index_progress.public_stage("processing", 4, 4) == "publishing"
    assert index_progress.public_stage("ready", 4, 4) is None


def test_legacy_status_keeps_old_clients_working():
    assert index_progress.legacy_status("running") == "pending"
    assert index_progress.legacy_status("queued") == "pending"
    assert index_progress.legacy_status("waiting") == "retry"
    assert index_progress.legacy_status("ready") == "ready"
    assert index_progress.legacy_status(None) is None


def test_describe_reports_real_vector_ratio_only():
    info = index_progress.describe(run(), 4, 2)
    assert info["state"] == "running"
    assert info["stage"] == "embedding"
    assert (info["chunks_total"], info["vectors_stored"]) == (4, 2)
    # Batch count is not knowable before the run ends.
    assert info["batch_current"] is None and info["batches_total"] is None
    assert info["can_retry"] is False


def test_describe_waits_with_reason_and_server_retry_time():
    info = index_progress.describe(
        run(status="retry", last_error="RateLimited: token=abc", next_attempt="2026-12-03T10:01:00+00:00"),
        4,
        2,
    )
    assert info["state"] == "waiting"
    assert info["reason_code"] == "provider_quota"
    assert info["retry_at"] == "2026-12-03T10:01:00+00:00"
    assert "abc" not in str(info)


def test_describe_allows_retry_only_when_failed_and_writable():
    failed = run(status="failed", last_error="ClientError: 400")
    assert index_progress.describe(failed, 4, 1)["can_retry"] is False
    assert index_progress.describe(run(status="failed", can_write=True), 4, 1)["can_retry"] is True
    assert index_progress.describe(run(status="ready", can_write=True), 4, 4)["can_retry"] is False


def test_describe_returns_none_for_unusable_status():
    assert index_progress.describe(run(status="obsolete")) is None


# ---------------------------------------------------------------------------
# Summary: frontmatter, tables, code, headings, citations
# ---------------------------------------------------------------------------


def test_prose_sentences_drop_frontmatter_table_rules_and_code():
    body = (
        "---\ntitle: Giáo trình\ntags: [csdl]\n---\n"
        "## Khóa chính\n"
        "Khóa chính xác định duy nhất mỗi hàng.\n"
        "| Cột | Ý nghĩa |\n| --- | --- |\n| id | khóa |\n"
        "```python\nprint('x')\n```\n"
        "Không được xóa khóa chính khi còn tham chiếu."
    )
    lines = prose_sentences(body)
    assert lines == [
        "Khóa chính xác định duy nhất mỗi hàng.",
        "Không được xóa khóa chính khi còn tham chiếu.",
    ]


def test_prose_sentences_drop_table_rows_without_outer_pipes():
    body = (
        "Mã sinh viên | Khóa chính xác định duy nhất mỗi hàng trong bảng dữ liệu\n"
        "--- | ---\n"
        "id | Giá trị khóa tự tăng dùng để liên kết các bảng khác\n"
        "Khóa chính định danh duy nhất mỗi hàng."
    )
    assert prose_sentences(body) == ["Khóa chính định danh duy nhất mỗi hàng."]


def test_summary_keeps_heading_order_and_negation():
    items = summarize([
        chunk("Mô hình OSI gồm bảy lớp, không phải năm lớp.", "Mô hình OSI", 1),
        chunk("Tầng vật lý truyền bit trên đường truyền.", "Tầng vật lý", 2),
    ])
    assert [item["heading"] for item in items] == ["Mô hình OSI", "Tầng vật lý"]
    assert "không phải năm lớp" in items[0]["text"]
    assert items[0]["citation"]["chunk_id"] == 1


def test_summary_points_to_the_source_for_table_only_documents():
    items = summarize([chunk("| Cột | Ý nghĩa |\n| --- | --- |\n| id | khóa |", "Bảng", 3)])
    assert items
    assert items[0]["text"] == "Tài liệu chứa bảng dữ liệu; mở nguồn để xem bảng đầy đủ."
    assert "|" not in items[0]["text"]
    assert all(item["citation"]["chunk_id"] == 3 for item in items)


def test_summary_never_leaks_code_or_frontmatter():
    code = summarize([chunk("```python\nprint('hello world')\nx = 1\n```", "Code", 4)])
    assert code and "```" not in code[0]["text"]
    assert "print" not in code[0]["text"]

    frontmatter = summarize([chunk("---\ntitle: Giáo trình\ntags: [csdl]\n---", "Meta", 5)])
    assert frontmatter == []


def test_markdown_groups_by_heading_and_supports_old_cache():
    items = [
        {"text": "Một.", "heading": "A", "citation": chunk("x", "A")},
        {"text": "Hai.", "heading": "A", "citation": chunk("y", "A")},
        {"text": "Ba.", "heading": None, "citation": chunk("z")},
    ]
    markdown = build_summary_markdown(items)
    assert markdown == "### A\n- Một.\n- Hai.\n\n- Ba."
    # Cached summaries written before headings existed still render.
    assert build_summary_markdown([{"text": "Cũ.", "citation": chunk("w")}]) == "- Cũ."
    assert build_summary_markdown([]) == ""
