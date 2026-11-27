from __future__ import annotations

import ipaddress
import asyncio
import re
import socket
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urljoin, urlparse, urlunparse
from urllib.robotparser import RobotFileParser

import httpx
from fastapi import HTTPException


class _VisibleText(HTMLParser):
    HIDDEN = {"script", "style", "noscript", "svg", "nav", "header", "footer", "aside"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.hidden = 0
        self.parts: list[str] = []
        self.title = ""
        self.in_title = False
        self.links: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag == "a" and not self.hidden:
            href = dict(attrs).get("href")
            if href:
                self.links.append(href)
        if tag in self.HIDDEN:
            self.hidden += 1
        if tag == "title":
            self.in_title = True
        if tag in {"p", "br", "li", "h1", "h2", "h3", "tr"}:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in self.HIDDEN and self.hidden:
            self.hidden -= 1
        if tag == "title":
            self.in_title = False
        if tag in {"p", "li", "h1", "h2", "h3", "tr"}:
            self.parts.append("\n")

    def handle_data(self, data):
        if self.in_title:
            self.title += data
        if not self.hidden:
            self.parts.append(data)


def validate_public_https_url(url: str) -> str:
    parsed = urlparse(url.strip())
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password or parsed.port not in (None, 443):
        raise HTTPException(status_code=422, detail="Chỉ chấp nhận URL HTTPS công khai trên cổng 443.")
    host = parsed.hostname.rstrip(".").lower()
    if host in {"localhost", "localhost.localdomain"}:
        raise HTTPException(status_code=422, detail="Không thể lấy dữ liệu từ máy cục bộ.")
    try:
        addresses = {item[4][0] for item in socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)}
    except OSError as exc:
        raise HTTPException(status_code=422, detail="Không phân giải được tên miền nguồn.") from exc
    if not addresses or any(not ipaddress.ip_address(address).is_global for address in addresses):
        raise HTTPException(status_code=422, detail="Nguồn phải phân giải tới địa chỉ IP công khai.")
    return url.strip()


async def fetch_web_source(url: str, max_pages: int = 20, max_depth: int = 2) -> list[dict[str, object]]:
    """Fetch bounded same-host HTML pages and linked PDFs, preserving citation URLs."""
    seed = urlparse(url)
    origin = f"{seed.scheme}://{seed.netloc}"
    robots_url = f"{origin}/robots.txt"
    ignored_suffixes = {".docx", ".zip", ".jpg", ".jpeg", ".png", ".gif", ".svg", ".css", ".js", ".mp4", ".mp3"}
    ignored_path_parts = {"/login", "/signin", "/logout", "/wp-admin", "/admin"}

    async with httpx.AsyncClient(timeout=10, follow_redirects=False, headers={"User-Agent": "UniAssistAcademicBot/1.0"}) as client:
        try:
            robots_response = await client.get(robots_url)
        except httpx.HTTPError as exc:
            raise HTTPException(status_code=502, detail="Không truy cập được robots.txt của website.") from exc
        robots = None
        if robots_response.status_code == 200:
            robots = RobotFileParser(robots_url)
            robots.parse(robots_response.text.splitlines())
        elif robots_response.is_redirect or robots_response.status_code in {401, 403}:
            raise HTTPException(status_code=403, detail="Không thể xác nhận robots.txt cho website này.")
        elif robots_response.status_code not in {404, 410}:
            raise HTTPException(status_code=502, detail="Không xác định được quyền lấy trang từ robots.txt.")

        queue: list[tuple[str, int]] = [(url, 0)]
        visited: set[str] = set()
        pages: list[dict[str, object]] = []
        total_characters = 0
        html_visited = 0
        pdf_attachments = 0
        pdf_pages = 0

        while queue and html_visited < max_pages and len(visited) < 60 and total_characters < 200_000 and pdf_pages < 30:
            current, depth = queue.pop(0)
            current = current.split("#", 1)[0]
            if current in visited:
                continue
            visited.add(current)
            if robots is not None and not robots.can_fetch("UniAssistAcademicBot", current):
                if current == url:
                    raise HTTPException(status_code=403, detail="robots.txt không cho phép lấy trang này.")
                continue
            await asyncio.sleep(0.08)
            try:
                response = await client.get(current)
            except httpx.HTTPError as exc:
                if current == url:
                    raise HTTPException(status_code=502, detail="Không lấy được trang web. Hãy kiểm tra URL hoặc thử lại sau.") from exc
                continue
            if response.is_redirect:
                if current == url:
                    raise HTTPException(status_code=422, detail="Nguồn chuyển hướng. Hãy nhập URL đích trực tiếp.")
                continue
            if response.status_code != 200:
                if current == url:
                    raise HTTPException(status_code=422, detail=f"Website trả về HTTP {response.status_code}.")
                continue
            content_type = response.headers.get("content-type", "").lower()
            path = urlparse(current).path.lower()
            is_pdf = "application/pdf" in content_type or path.endswith(".pdf")
            if is_pdf:
                if pdf_attachments >= 5 or len(response.content) > 20_000_000:
                    continue
                pdf_attachments += 1
                try:
                    import pymupdf
                    with pymupdf.open(stream=response.content, filetype="pdf") as pdf:
                        pdf_title = unquote(Path(urlparse(current).path).name) or "Tài liệu PDF"
                        for page_index, pdf_page in enumerate(pdf):
                            if pdf_pages >= 30 or total_characters >= 200_000:
                                break
                            text = re.sub(r"\s+", " ", pdf_page.get_text("text")).strip()
                            if len(text) < 20:
                                pdf_pages += 1
                                continue
                            page_number = page_index + 1
                            pages.append({"url": f"{current}#page={page_number}", "title": pdf_title, "text": text[: min(30_000, 200_000 - total_characters)], "page_number": page_number})
                            total_characters += len(text)
                            pdf_pages += 1
                except Exception:
                    if current == url:
                        raise HTTPException(status_code=422, detail="Không đọc được PDF ở URL này.")
                continue
            if "html" not in content_type:
                if current == url:
                    raise HTTPException(status_code=415, detail="URL cần trỏ tới trang HTML hoặc PDF công khai.")
                continue
            html_visited += 1
            if len(response.content) > 2_000_000:
                continue
            parser = _VisibleText()
            parser.feed(response.text)
            text = "\n".join(line.strip() for line in " ".join(parser.parts).splitlines() if line.strip())
            if len(text) >= 40:
                title = parser.title.strip() or current
                text = text[: min(30_000, 200_000 - total_characters)]
                pages.append({"url": current, "title": title[:300], "text": text, "page_number": None})
                total_characters += len(text)

            if depth >= max_depth:
                continue
            for href in parser.links:
                absolute = urljoin(current, href).split("#", 1)[0]
                parsed = urlparse(absolute)
                if parsed.scheme == "http" and parsed.hostname == seed.hostname:
                    parsed = parsed._replace(scheme="https")
                    absolute = urlunparse(parsed)
                if parsed.scheme != "https" or parsed.hostname != seed.hostname or parsed.port not in (None, 443):
                    continue
                path_lower = parsed.path.lower()
                if Path(path_lower).suffix in ignored_suffixes or any(part in path_lower for part in ignored_path_parts):
                    continue
                if absolute not in visited and all(item[0] != absolute for item in queue):
                    queue.append((absolute, depth + 1))

    if not pages or total_characters < 100:
        raise HTTPException(status_code=422, detail="Không trích xuất được đủ nội dung văn bản từ trang, PDF và các liên kết cùng website.")
    return pages
