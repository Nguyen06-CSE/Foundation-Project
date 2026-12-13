"""Extractive answers and summaries. Every returned sentence comes from its cited chunk."""
import re
from collections import Counter

from app.services.search_service import remove_accents


def normalized(text):
    return " ".join(re.findall(r"\w+", remove_accents(text.casefold())))


_STOP = set("là gì có của các một trong thì cho được những với người và sẽ nào hãy cho biết thế như bao nhiêu tại sao vì làm theo đến bằng về này đó hay đang".split())


def terms(text):
    # Remove Vietnamese stop words before accent folding: “lá” is a concept,
    # while “là” is a grammar word. Folding first turns both into “la”.
    raw = re.findall(r"\w+", (text or "").casefold())
    return {remove_accents(token) for token in raw if token not in _STOP}


def sentences(body):
    result = []
    for line in (body or "").splitlines():
        line = line.strip()
        if not line:
            continue
        # Keep numbered Markdown list items intact so a procedure can be cited
        # as one contiguous answer instead of fragments such as “1.” and text.
        if re.match(r"^\d+[.)]\s+", line):
            result.append(line)
            continue
        result.extend(s.strip() for s in re.split(r"(?<=[.!?])\s+", line) if s.strip())
    return result


_FRONTMATTER = re.compile(r"\A---[ \t]*\n.*?\n---[ \t]*(?:\n|\Z)", re.S)
_TABLE_RULE = re.compile(r"^\|?[\s:|-]+\|[\s:|-]*$")
_TABLE_ROW = re.compile(r"^\|.*\|$")
_HEADING = re.compile(r"^#{1,6}\s")


def _is_table_line(line: str) -> bool:
    """True for GFM table rows, including rows without the outer pipes."""
    if _TABLE_RULE.match(line) or _TABLE_ROW.match(line):
        return True
    return "|" in line and (
        line.startswith("|") or line.endswith("|") or bool(re.search(r"\s\|\s", line))
    )


def prose_sentences(body):
    """Sentences that can stand alone as a summary bullet.

    Drops YAML frontmatter, fenced code, heading lines and table rows so a
    summary never turns a table into loose pipe lines. The chunk itself stays
    cited, so the reader can still open the original table or code.
    """
    text = _FRONTMATTER.sub("", body or "", count=1)
    lines = []
    fenced = False
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("```"):
            fenced = not fenced
            continue
        if fenced or not stripped or _HEADING.match(stripped):
            continue
        if _is_table_line(stripped):
            continue
        lines.append(stripped)
    return sentences("\n".join(lines))


def _fits_question(question, sentence):
    q, s = normalized(question), normalized(sentence)
    if "nam nao" in q:
        return bool(re.search(r"\b(?:1[5-9]|20)\d{2}\b", s))
    if "bao nhieu" in q:
        target = re.search(r"bao nhieu ([a-z0-9]+)", q)
        return bool(re.search(r"\b(\d+|mot|hai|ba|bon|nam|sau|bay|tam|chin|muoi)\b", s)) and (
            not target or target[1] in s.split()
        )
    if any(word in q for word in ("phia nao", "ben nao", "huong nao")):
        if not re.search(r"\b(trai|phai|tren|duoi|bac|nam|dong|tay)\b", s):
            return False
        # A passage naming both branches or denying the claim is only related evidence.
        if "khong" in s.split() or ("trai" in s.split() and "phai" in s.split()):
            return False
        if "lon nhat" in q and "lon nhat" not in s:
            return False
    return True


def _complete_span(lines, index):
    """Keep a definition/list introduction with its immediately following claim."""
    sentence = lines[index]
    if index + 1 >= len(lines) or not sentence.endswith((":", ";")):
        return sentence
    parts = [sentence]
    for following in lines[index + 1:]:
        parts.append(following)
        if not re.match(r"^(?:[-*•]|\d+[.)])\s*", following):
            break
    return " ".join(parts)


def answer(question, citations):
    query = terms(question)
    if not query:
        return {"status": "insufficient", "answer": None, "citations": []}
    candidates = []
    for rank, citation in enumerate(citations):
        lines = sentences(citation["text"])
        for i, sentence in enumerate(lines):
            if sentence.endswith("?"):
                continue
            quote = _complete_span(lines, i)
            if i and lines[i - 1].endswith((":", ";")):
                quote = f"{lines[i - 1]} {quote}"
            # A pronoun or transition may depend on the immediately preceding condition.
            if i and re.match(r"(khi đó|do đó|vì vậy|trường hợp này|nó\b|then\b)", sentence, re.I):
                start = citation["text"].find(lines[i-1])
                end = citation["text"].find(sentence, start + len(lines[i-1])) + len(sentence)
                quote = citation["text"][start:end]
            if not _fits_question(question, quote):
                continue
            words = terms(quote)
            overlap = len(query & words)
            score = overlap / max(1, len(query))
            if re.search(r"\b(?:la|là)\s+", sentence, re.I) and re.search(r"\bla\s+gi\b", normalized(question)):
                score += 0.2
            if any(marker in normalized(question) for marker in ("buoc", "cach", "quy trinh")) and re.search(r"\b\d+[.)]", quote):
                score += 0.2
            if score < 0.55 or overlap < min(2, len(query)) or not words - query:
                continue
            candidates.append((score, -rank, -i, quote, citation))
    if candidates:
        _, _, _, quote, source = max(candidates, key=lambda row: row[:3])
        return {"status": "answered", "answer": quote, "citations": [source]}
    return {"status": "insufficient", "answer": None, "citations": []}


def question_suggestions(citations, limit=5):
    """Build grounded question-answer pairs from complete definition claims."""
    suggestions, seen = [], set()
    for citation in citations:
        lines = sentences(citation["text"])
        for index, line in enumerate(lines):
            match = re.match(r"^(.{2,80}?)\s+(?:là|la)\s+(.+)$", line, re.I)
            if not match or line.endswith((":", ";")):
                continue
            subject = match.group(1).strip(" -*#")
            key = normalized(subject)
            answer_text = _complete_span(lines, index)
            if not terms(subject) or len(subject.split()) > 10 or key in seen:
                continue
            if len(terms(answer_text) - terms(subject)) < 2:
                continue
            seen.add(key)
            suggestions.append({"question": f"{subject} là gì?", "answer": answer_text, "citation": citation})
            if len(suggestions) >= limit:
                return suggestions
    return suggestions


def summarize(citations):
    sections = []
    for chunk in citations:
        label = chunk["heading"] or str(chunk["location"].get("page") or chunk["location"].get("slide") or chunk["chunk_id"])
        if not sections or sections[-1][0] != label:
            sections.append((label, []))
        sections[-1][1].extend((s, chunk) for s in prose_sentences(chunk["text"]))
    seen = []
    items = []
    for _, section in sections:
        frequency = Counter(word for line, _ in section for word in terms(line))
        candidates = [(line, chunk) for line, chunk in section if terms(line)
                      and all(len(terms(line) & prior) / len(terms(line) | prior) < 0.8 for prior in seen)]
        if not candidates:
            continue
        def relevance(item):
            line, chunk = item
            words = terms(line)
            return (sum(frequency[w] for w in words) / len(words) ** 0.5
                    + len(words & terms(chunk["heading"])))
        line, chunk = max(candidates, key=relevance)
        seen.append(terms(line))
        items.append({"text": line, "heading": chunk["heading"] or None, "citation": chunk})
    if items:
        return items
    # A document with no prose still gets a safe fallback. Never copy raw
    # frontmatter, table pipes or code fences into the summary: point the
    # reader at the cited source instead.
    fallback, seen_lines = [], set()
    for chunk in citations:
        for line in prose_sentences(chunk["text"]):
            key = normalized(line)
            if not terms(line) or key in seen_lines:
                continue
            seen_lines.add(key)
            fallback.append({"text": line, "heading": chunk["heading"] or None, "citation": chunk})
            if len(fallback) == 8:
                return fallback
    if fallback:
        return fallback
    for chunk in citations:
        body = chunk["text"] or ""
        if "```" in body:
            pointer = "Tài liệu chứa mã nguồn; mở nguồn để xem nội dung."
        elif any(_is_table_line(line.strip()) for line in body.splitlines()):
            pointer = "Tài liệu chứa bảng dữ liệu; mở nguồn để xem bảng đầy đủ."
        else:
            continue
        return [{"text": pointer, "heading": chunk["heading"] or None, "citation": chunk}]
    return []


def build_summary_markdown(items) -> str:
    """Group cited sentences under their heading as a Markdown list."""
    blocks, current, buffer = [], object(), []
    for item in items or []:
        heading = (item.get("heading") or "").strip() if isinstance(item, dict) else ""
        text = item.get("text", "").strip() if isinstance(item, dict) else str(item).strip()
        if not text:
            continue
        if heading != current:
            if buffer:
                blocks.append("\n".join(buffer))
            buffer = [f"### {heading}"] if heading else []
            current = heading
        buffer.append(f"- {text}")
    if buffer:
        blocks.append("\n".join(buffer))
    return "\n\n".join(blocks)


def build_summary_text(items) -> str:
    """Nối các câu đại diện thành một đoạn văn duy nhất, loại câu trùng, chuẩn hóa khoảng trắng."""
    if not items:
        return ""
    seen = set()
    result = []
    for it in items:
        sentence = it.get("text", "").strip() if isinstance(it, dict) else str(it).strip()
        if not sentence:
            continue
        cleaned = " ".join(sentence.split())
        key = cleaned.lower()
        if key in seen:
            continue
        seen.add(key)
        result.append(cleaned)
    return " ".join(result)


def format_preview_text(text: str | None, max_chars: int = 400) -> str | None:
    """Chuẩn hóa khoảng trắng và cắt ngắn preview tối đa 400 ký tự (ưu tiên cuối câu hoặc ranh giới từ)."""
    if not text:
        return None
    cleaned = " ".join(text.split())
    if not cleaned:
        return None
    if len(cleaned) <= max_chars:
        return cleaned

    sub = cleaned[:max_chars]
    sentence_matches = [m.end() for m in re.finditer(r"[.!?](?:\s|$)", sub)]
    if sentence_matches and sentence_matches[-1] >= 60:
        return sub[:sentence_matches[-1]].rstrip()

    last_space = sub.rfind(" ")
    if last_space > 0:
        return sub[:last_space].rstrip() + "…"
    return sub + "…"
