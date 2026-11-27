import json
import hashlib
import os
from pathlib import Path
from uuid import uuid4
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, File, Header, HTTPException, Response, UploadFile, status
from fastapi.responses import FileResponse
from starlette.concurrency import run_in_threadpool

from app.api.v1.dependencies import current_user
from app.schemas.account import AuthResponse, Credentials, ProfileUpdate, TaskCreate, TaskUpdate, WebSourceCreate
from app.services import account_service
from app.core.config import settings
from app.services.web_source_service import fetch_web_source, validate_public_https_url
from rag_project.web_bundle import parse_pages, serialize_pages
from urllib.parse import urlparse

router = APIRouter()


@router.post("/auth/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def register(payload: Credentials):
    try:
        user = account_service.create_account(payload.email, payload.password)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return {"access_token": account_service.issue_session(user["id"]), "user": user}


@router.post("/auth/login", response_model=AuthResponse)
def login(payload: Credentials):
    user = account_service.verify_account(payload.email, payload.password)
    if user is None:
        raise HTTPException(status_code=401, detail="Email hoặc mật khẩu không đúng.")
    return {"access_token": account_service.issue_session(user["id"]), "user": user}


@router.post("/auth/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(authorization: str = Header(default=""), user=Depends(current_user)):
    pieces = authorization.split(maxsplit=1)
    if len(pieces) == 2:
        account_service.revoke_session(pieces[1])
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/auth/me")
def me(user=Depends(current_user)):
    return user


@router.put("/profile")
def save_profile(payload: ProfileUpdate, user=Depends(current_user)):
    return account_service.update_profile(user["id"], payload.faculty, payload.major, payload.cohort)


@router.get("/tasks")
def get_tasks(user=Depends(current_user)):
    return {"tasks": account_service.list_tasks(user["id"])}


@router.post("/tasks", status_code=status.HTTP_201_CREATED)
def create_task(payload: TaskCreate, user=Depends(current_user)):
    return account_service.add_task(user["id"], payload.title, payload.due_date)


@router.patch("/tasks/{task_id}")
def change_task(task_id: int, payload: TaskUpdate, user=Depends(current_user)):
    task = account_service.update_task(user["id"], task_id, done=payload.done, title=payload.title, due_date=payload.due_date)
    if task is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy việc cần làm.")
    return task


@router.delete("/tasks/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_task(task_id: int, user=Depends(current_user)):
    if not account_service.delete_task(user["id"], task_id):
        raise HTTPException(status_code=404, detail="Không tìm thấy việc cần làm.")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


def _document_registry_path() -> Path:
    return Path(settings.RAG_RAW_DIR).parent / "document_registry.json"


def _read_registry() -> dict:
    try:
        data = json.loads(_document_registry_path().read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def _write_registry(data: dict) -> None:
    target = _document_registry_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_suffix(".tmp")
    temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(temporary, target)


def _web_content_changes(previous: bytes | None, current: str) -> dict[str, int]:
    """Compare crawled pages by canonical source URL and extracted text."""
    if previous is None:
        return {"added": len(parse_pages(current)), "updated": 0, "removed": 0}
    old_pages = parse_pages(previous.decode("utf-8", errors="replace"))
    new_pages = parse_pages(current)
    old_by_url = {page["url"]: page["text"].strip() for page in old_pages}
    new_by_url = {page["url"]: page["text"].strip() for page in new_pages}
    old_urls, new_urls = set(old_by_url), set(new_by_url)
    return {
        "added": len(new_urls - old_urls),
        "updated": sum(old_by_url[url] != new_by_url[url] for url in old_urls & new_urls),
        "removed": len(old_urls - new_urls),
    }


@router.get("/my/documents")
def list_my_documents(user=Depends(current_user)):
    raw_dir = Path(settings.RAG_RAW_DIR)
    registry = _read_registry()
    files = []
    for name, metadata in registry.items():
        path = raw_dir / name
        if isinstance(metadata, dict) and metadata.get("user_id") == user["id"] and path.is_file():
            files.append({"file_name": name, "title": metadata.get("title") or name, "size_bytes": path.stat().st_size, "uploaded_at": metadata.get("uploaded_at")})
    return {"documents": sorted(files, key=lambda item: item["uploaded_at"] or "", reverse=True)}


@router.post("/my/documents", status_code=status.HTTP_201_CREATED)
async def upload_my_document(file: UploadFile = File(...), user=Depends(current_user)):
    ext = Path(file.filename or "").suffix.lower()
    if ext not in {".pdf", ".docx"}:
        raise HTTPException(status_code=415, detail="Chỉ nhận file PDF hoặc DOCX.")
    content = await file.read(settings.MAX_FILE_SIZE_MB * 1024 * 1024 + 1)
    if len(content) > settings.MAX_FILE_SIZE_MB * 1024 * 1024:
        raise HTTPException(status_code=413, detail=f"Dung lượng tối đa {settings.MAX_FILE_SIZE_MB} MB.")
    if (ext == ".pdf" and not content.startswith(b"%PDF-")) or (ext == ".docx" and not content.startswith(b"PK")):
        raise HTTPException(status_code=415, detail="Nội dung file không khớp với định dạng đã chọn.")
    raw_dir = Path(settings.RAG_RAW_DIR)
    raw_dir.mkdir(parents=True, exist_ok=True)
    filename = f"private-u{user['id']}-{uuid4().hex}{ext}"
    target = raw_dir / filename
    temporary = raw_dir / f".{filename}.tmp"
    temporary.write_bytes(content)
    os.replace(temporary, target)
    registry = _read_registry()
    registry[filename] = {"user_id": user["id"], "title": Path(file.filename or filename).name[:200], "uploaded_at": datetime.now(timezone.utc).isoformat(), "index_status": "pending"}
    _write_registry(registry)
    from rag_project.pipeline import main as run_pipeline
    try:
        result = await run_in_threadpool(run_pipeline)
    except Exception:
        result = 1
    if result != 0:
        target.unlink(missing_ok=True)
        registry.pop(filename, None)
        _write_registry(registry)
        raise HTTPException(status_code=422, detail="Không thể lập chỉ mục file; kho trước đó được giữ nguyên.")
    registry = _read_registry()
    registry[filename]["index_status"] = "active"
    _write_registry(registry)
    return {"file_name": filename, "size_bytes": len(content), "message": "Đã lưu và lập chỉ mục tài liệu riêng."}


@router.get("/my/documents/pdf")
def read_my_pdf(file_name: str, user=Depends(current_user)):
    if Path(file_name).name != file_name or Path(file_name).suffix.lower() != ".pdf":
        raise HTTPException(status_code=400, detail="Tên file không hợp lệ.")
    metadata = _read_registry().get(file_name, {})
    if metadata.get("user_id") != user["id"]:
        raise HTTPException(status_code=404, detail="Không tìm thấy tài liệu.")
    path = Path(settings.RAG_RAW_DIR) / file_name
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Không tìm thấy tài liệu.")
    return FileResponse(path, media_type="application/pdf", filename=file_name, content_disposition_type="inline")


@router.delete("/my/documents/{file_name}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_my_document(file_name: str, user=Depends(current_user)):
    if Path(file_name).name != file_name:
        raise HTTPException(status_code=400, detail="Tên file không hợp lệ.")
    raw_dir = Path(settings.RAG_RAW_DIR)
    source = raw_dir / file_name
    registry = _read_registry()
    metadata = registry.get(file_name)
    if not isinstance(metadata, dict) or metadata.get("user_id") != user["id"] or not source.is_file():
        raise HTTPException(status_code=404, detail="Không tìm thấy tài liệu.")
    archive = raw_dir.parent / "archive"
    archive.mkdir(parents=True, exist_ok=True)
    archived = archive / f"{uuid4().hex}-{file_name}"
    os.replace(source, archived)
    registry.pop(file_name, None)
    _write_registry(registry)
    from rag_project.pipeline import main as run_pipeline
    try:
        result = await run_in_threadpool(run_pipeline)
    except Exception:
        result = 1
    if result != 0:
        os.replace(archived, source)
        registry[file_name] = metadata
        _write_registry(registry)
        raise HTTPException(status_code=422, detail="Không cập nhật được chỉ mục; tài liệu đã được khôi phục.")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/my/web-sources")
def list_my_web_sources(user=Depends(current_user)):
    sources = []
    for name, metadata in _read_registry().items():
        if isinstance(metadata, dict) and metadata.get("source_type") == "web" and metadata.get("user_id") == user["id"]:
            sources.append({"file_name": name, "url": metadata.get("source_url", ""), "title": metadata.get("title", ""), "faculty": metadata.get("faculty", ""), "major": metadata.get("major", ""), "cohort": metadata.get("cohort", ""), "fetched_at": metadata.get("fetched_at"), "index_status": metadata.get("index_status", "pending"), "page_count": metadata.get("page_count", 1), "characters": metadata.get("characters", 0), "change_summary": metadata.get("change_summary")})
    return {"sources": sorted(sources, key=lambda item: item["fetched_at"] or "", reverse=True)}


@router.post("/my/web-sources", status_code=status.HTTP_201_CREATED)
async def add_my_web_source(payload: WebSourceCreate, user=Depends(current_user)):
    url = validate_public_https_url(payload.url)
    pages = await fetch_web_source(url)
    title = pages[0]["title"]
    characters = sum(len(page["text"]) for page in pages)
    host = (urlparse(url).hostname or "source").lower()
    safe_host = "".join(ch if ch.isalnum() or ch in ".-" else "-" for ch in host)[:80]
    digest = hashlib.sha256(url.encode("utf-8")).hexdigest()[:12]
    filename = f"private-web-u{user['id']}-{safe_host}-{digest}.txt"
    raw_dir = Path(settings.RAG_RAW_DIR)
    raw_dir.mkdir(parents=True, exist_ok=True)
    target = raw_dir / filename
    existed = target.is_file()
    previous_content = target.read_bytes() if existed else None
    registry = _read_registry()
    previous_metadata = registry.get(filename)
    temporary = raw_dir / f".{filename}.tmp"
    serialized_pages = serialize_pages(pages)
    change_summary = _web_content_changes(previous_content, serialized_pages)
    temporary.write_text(serialized_pages, encoding="utf-8")
    os.replace(temporary, target)
    registry[filename] = {"source_type": "web", "user_id": user["id"], "source_url": url, "title": title[:300], "fetched_at": datetime.now(timezone.utc).isoformat(), "index_status": "pending", "faculty": payload.faculty.strip(), "major": payload.major.strip(), "cohort": payload.cohort.strip(), "characters": characters, "page_count": len(pages), "change_summary": change_summary}
    _write_registry(registry)
    from rag_project.pipeline import main as run_pipeline
    try:
        result = await run_in_threadpool(run_pipeline)
    except Exception:
        result = 1
    if result != 0:
        if existed and previous_content is not None:
            target.write_bytes(previous_content)
        else:
            target.unlink(missing_ok=True)
        registry = _read_registry()
        if previous_metadata is None:
            registry.pop(filename, None)
        else:
            registry[filename] = previous_metadata
        _write_registry(registry)
        raise HTTPException(status_code=422, detail="Không thể lập chỉ mục website; dữ liệu trước đó được giữ nguyên.")
    registry = _read_registry()
    registry[filename]["index_status"] = "active"
    _write_registry(registry)
    changes = change_summary
    if previous_metadata is None:
        change_message = "Đây là lần lấy dữ liệu đầu tiên."
    elif not any(changes.values()):
        change_message = "Không phát hiện nội dung thay đổi."
    else:
        change_message = f"Thay đổi: +{changes['added']} trang mới, {changes['updated']} trang cập nhật, {changes['removed']} trang đã gỡ."
    return {"file_name": filename, "title": title[:300], "characters": characters, "page_count": len(pages), "change_summary": changes, "message": f"Đã lấy {len(pages)} trang và cập nhật kho riêng. {change_message}"}


@router.get("/my/web-sources/{file_name}")
def get_my_web_source_content(file_name: str, user=Depends(current_user)):
    if Path(file_name).name != file_name:
        raise HTTPException(status_code=400, detail="Tên nguồn không hợp lệ.")
    metadata = _read_registry().get(file_name)
    source_path = Path(settings.RAG_RAW_DIR) / file_name
    if not isinstance(metadata, dict) or metadata.get("user_id") != user["id"] or metadata.get("source_type") != "web" or not source_path.is_file():
        raise HTTPException(status_code=404, detail="Không tìm thấy nguồn web.")
    raw_content = source_path.read_text(encoding="utf-8")
    pages = parse_pages(raw_content)
    if not pages:
        lines = raw_content.split("\n", 3)
        content = lines[3] if len(lines) > 3 else raw_content
        pages = [{"title": metadata.get("title", ""), "url": metadata.get("source_url", ""), "text": content}]
    page_previews = [{"title": page["title"], "url": page["url"], "page_number": page.get("page_number"), "content": page["text"][:5000], "truncated": len(page["text"]) > 5000} for page in pages[:20]]
    characters = metadata.get("characters", sum(len(page["text"]) for page in pages))
    return {"title": metadata.get("title", ""), "url": metadata.get("source_url", ""), "pages": page_previews, "page_count": len(pages), "characters": characters, "truncated": len(pages) > 20 or any(page["truncated"] for page in page_previews), "index_status": metadata.get("index_status", "pending")}


@router.delete("/my/web-sources/{file_name}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_my_web_source(file_name: str, user=Depends(current_user)):
    if Path(file_name).name != file_name:
        raise HTTPException(status_code=400, detail="Tên nguồn không hợp lệ.")
    raw_dir = Path(settings.RAG_RAW_DIR)
    source = raw_dir / file_name
    registry = _read_registry()
    metadata = registry.get(file_name)
    if not isinstance(metadata, dict) or metadata.get("user_id") != user["id"] or metadata.get("source_type") != "web" or not source.is_file():
        raise HTTPException(status_code=404, detail="Không tìm thấy nguồn web.")
    archive = raw_dir.parent / "archive"
    archive.mkdir(parents=True, exist_ok=True)
    archived = archive / f"{uuid4().hex}-{file_name}"
    os.replace(source, archived)
    registry.pop(file_name, None)
    _write_registry(registry)
    from rag_project.pipeline import main as run_pipeline
    try:
        result = await run_in_threadpool(run_pipeline)
    except Exception:
        result = 1
    if result != 0:
        os.replace(archived, source)
        registry[file_name] = metadata
        _write_registry(registry)
        raise HTTPException(status_code=422, detail="Không cập nhật được kho; nguồn đã được khôi phục.")
    return Response(status_code=status.HTTP_204_NO_CONTENT)
