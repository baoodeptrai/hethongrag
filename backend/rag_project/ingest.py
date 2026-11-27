from __future__ import annotations
import re, json, hashlib
from pathlib import Path
from typing import Any
from .web_bundle import parse_pages

TOKEN_RE = re.compile(r"\w+|[^\w\s]", re.UNICODE)
HEADER_RE = re.compile(r"^(Chương\s+[IVXLCDM0-9]+\b.*|Điều\s+\d+\b.*|Khoản\s+\d+\b.*)$", re.I)
ARTICLE_RE = re.compile(r"^Điều\s+\d+\b.*", re.I)
CHAPTER_RE = re.compile(r"^Chương\s+[IVXLCDM0-9]+\b.*", re.I)
CLAUSE_RE = re.compile(r"^Khoản\s+\d+\b.*", re.I)


def clean(text: str) -> str:
    text = text.replace("\u00ad", "")
    text = re.sub(r"(?<=\w)-\s*\n\s*(?=\w)", "", text)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def read_document(path: Path) -> list[dict[str, Any]]:
    suffix = path.suffix.lower()
    pages = []
    if suffix == ".pdf":
        import pymupdf
        with pymupdf.open(path) as pdf:
            for i, page in enumerate(pdf):
                pages.append({"page_number": i + 1, "text": clean(page.get_text("text"))})
    elif suffix == ".docx":
        from docx import Document
        doc = Document(path)
        # Preserve paragraph order; page numbers are unavailable from python-docx.
        text = "\n".join(p.text for p in doc.paragraphs if p.text.strip())
        for table in doc.tables:
            text += "\n" + "\n".join(" | ".join(c.text.strip() for c in row.cells) for row in table.rows)
        pages.append({"page_number": None, "text": clean(text)})
    elif suffix == ".txt":
        raw_text = path.read_text(encoding="utf-8")
        bundled_pages = parse_pages(raw_text)
        if bundled_pages:
            pages.extend({"page_number": page.get("page_number"), "text": clean(page["text"]), "source_url": page["url"], "title": page["title"]} for page in bundled_pages)
        else:
            lines = raw_text.split("\n", 3)
            if len(lines) > 3 and lines[1].startswith("https://"):
                pages.append({"page_number": None, "text": clean(lines[3]), "source_url": lines[1].strip(), "title": lines[0].strip()})
            else:
                pages.append({"page_number": None, "text": clean(raw_text)})
    else:
        raise ValueError(f"Unsupported file type: {suffix}")
    return pages


def split_sections(text: str) -> list[dict[str, Any]]:
    sections, current = [], {"chapter": None, "article": None, "clause": None, "lines": []}
    def flush():
        content = "\n".join(current["lines"]).strip()
        if content:
            sections.append({k: current[k] for k in ("chapter", "article", "clause")} | {"text": content})
        current["lines"] = []
    for line in text.splitlines():
        line = line.strip()
        if not line: continue
        if CHAPTER_RE.match(line): flush(); current.update(chapter=line, article=None, clause=None)
        elif ARTICLE_RE.match(line): flush(); current.update(article=line, clause=None)
        elif CLAUSE_RE.match(line): flush(); current.update(clause=line)
        current["lines"].append(line)
    flush()
    return sections


def chunk_section(section: dict[str, Any], doc_name: str, page_number: int | None,
                  max_tokens: int = 600, overlap: int = 80,
                  source_url: str | None = None) -> list[dict[str, Any]]:
    words = TOKEN_RE.findall(section["text"])
    if not words: return []
    stride = max(1, max_tokens - overlap)
    out = []
    for start in range(0, len(words), stride):
        part = words[start:start + max_tokens]
        if not part: break
        text = " ".join(part)
        seed = f"{doc_name}|{page_number}|{source_url or ''}|{section.get('chapter')}|{section.get('article')}|{section.get('clause')}|{start}|{text}"
        out.append({"chunk_id": hashlib.sha1(seed.encode("utf-8")).hexdigest()[:16],
                    "doc_name": doc_name, "page_number": page_number,
                    "chapter": section.get("chapter"), "article": section.get("article"),
                    "clause": section.get("clause"), "text": text})
        if start + max_tokens >= len(words): break
    return out


def build_chunks(raw_dir: Path, output: Path, max_tokens=600, overlap=80) -> dict[str, Any]:
    files = sorted(p for p in raw_dir.rglob("*") if p.is_file() and p.suffix.lower() in {".pdf", ".docx", ".txt"})
    registry_path = raw_dir.parent / "document_registry.json"
    try:
        registry = json.loads(registry_path.read_text(encoding="utf-8")) if registry_path.exists() else {}
    except (json.JSONDecodeError, OSError) as exc:
        raise ValueError(f"Không thể đọc metadata tài liệu {registry_path}: {exc}") from exc
    if not isinstance(registry, dict):
        raise ValueError(f"Metadata tài liệu phải là JSON object: {registry_path}")
    chunks, page_count, errors, duplicates = [], 0, [], []
    seen_content: dict[str, str] = {}
    for path in files:
        try:
            pages = read_document(path); page_count += len(pages)
            document_metadata = registry.get(path.name, {})
            if not isinstance(document_metadata, dict):
                document_metadata = {}
            if path.name.startswith("private-u") and document_metadata.get("user_id") is None:
                raise ValueError("Thiếu chủ sở hữu của tài liệu riêng; không đưa file vào index.")
            normalized_text = re.sub(r"\s+", " ", " ".join(p["text"] for p in pages)).strip().casefold()
            content_hash = hashlib.sha256(normalized_text.encode("utf-8")).hexdigest()
            scope = json.dumps({key: document_metadata.get(key) for key in ("user_id", "faculty", "major", "cohort")}, sort_keys=True)
            dedupe_key = hashlib.sha256(f"{content_hash}|{scope}".encode("utf-8")).hexdigest()
            if dedupe_key in seen_content:
                duplicates.append({"file": path.name, "duplicate_of": seen_content[dedupe_key], "content_sha256": content_hash})
                continue
            seen_content[dedupe_key] = path.name
            context = {"chapter": None, "article": None, "clause": None}
            for page in pages:
                sections = split_sections(page["text"])
                if sections:
                    if sections[0].get("chapter") is None: sections[0]["chapter"] = context["chapter"]
                    if sections[0].get("article") is None: sections[0]["article"] = context["article"]
                    if sections[0].get("clause") is None: sections[0]["clause"] = context["clause"]
                    for section in sections:
                        for key in context:
                            if section.get(key) is not None: context[key] = section[key]
                if not sections and page["text"]:
                    sections = [{"chapter": None, "article": None, "clause": None, "text": page["text"]}]
                for section in sections:
                    rows = chunk_section(section, path.name, page["page_number"], max_tokens, overlap, page.get("source_url"))
                    for row in rows:
                        row.update({
                            key: document_metadata.get(key)
                            for key in ("category", "document_number", "published_at", "effective_from", "effective_until", "faculty", "major", "cohort", "user_id")
                        })
                        row["source_url"] = page.get("source_url") or document_metadata.get("source_url")
                        row["title"] = page.get("title") or document_metadata.get("title")
                    chunks.extend(rows)
        except Exception as exc:
            errors.append({"file": path.name, "error": str(exc)})
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8") as f:
        for row in chunks: f.write(json.dumps(row, ensure_ascii=False) + "\n")
    missing = sum(any(row.get(k) is None for k in ("doc_name", "page_number", "chapter", "article", "clause")) for row in chunks)
    report = {"files_found": len(files), "files_read": len(files)-len(errors), "pages_or_documents": page_count,
              "chunks": len(chunks), "empty_chunks": sum(not x["text"].strip() for x in chunks),
              "chunks_with_optional_metadata_missing": missing, "duplicates_skipped": duplicates,
              "errors": errors, "output": str(output)}
    return report
