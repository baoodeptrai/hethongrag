"""Small text bundle format that keeps each crawled page's citation URL."""
from __future__ import annotations

import json
from typing import Any

MARKER = "===UNIASSIST_WEB_PAGE==="


def serialize_pages(pages: list[dict[str, Any]]) -> str:
    blocks = []
    for page in pages:
        metadata = json.dumps({"url": page["url"], "title": page["title"], "page_number": page.get("page_number")}, ensure_ascii=False)
        blocks.append(f"{MARKER}\n{metadata}\n{page['text'].strip()}")
    return "\n\n".join(blocks) + "\n"


def parse_pages(bundle: str) -> list[dict[str, str]]:
    pages: list[dict[str, str]] = []
    for block in bundle.split(MARKER):
        block = block.strip()
        if not block:
            continue
        metadata_line, separator, text = block.partition("\n")
        if not separator:
            continue
        try:
            metadata = json.loads(metadata_line)
        except json.JSONDecodeError:
            continue
        if isinstance(metadata, dict) and isinstance(metadata.get("url"), str):
            page = {"url": metadata["url"], "title": str(metadata.get("title") or metadata["url"]), "text": text.strip()}
            if isinstance(metadata.get("page_number"), int):
                page["page_number"] = metadata["page_number"]
            pages.append(page)
    return pages
