import json
from pathlib import Path

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import FileResponse

from app.core.config import settings

router = APIRouter(prefix="/documents")


def _private_document_names() -> set[str]:
    registry_path = Path(settings.RAG_RAW_DIR).parent / "document_registry.json"
    try:
        registry = json.loads(registry_path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return set()
    return {name for name, item in registry.items() if name.startswith("private-u") or (isinstance(item, dict) and item.get("user_id") is not None)}


@router.get("", summary="Danh sách PDF hiện hành")
async def list_public_documents():
    raw_dir = Path(settings.RAG_RAW_DIR)
    if not raw_dir.exists():
        return {"documents": []}
    private_names = _private_document_names()
    docs = [
        {"file_name": path.name, "size_bytes": path.stat().st_size}
        for path in sorted(raw_dir.iterdir(), key=lambda item: item.name.casefold())
        if path.is_file() and path.suffix.lower() == ".pdf" and path.name not in private_names
    ]
    return {"documents": docs}


@router.get("/pdf", summary="Đọc PDF hiện hành")
async def read_public_pdf(file_name: str = Query(...)):
    if Path(file_name).name != file_name or Path(file_name).suffix.lower() != ".pdf":
        raise HTTPException(status_code=400, detail="Tên file PDF không hợp lệ.")
    path = Path(settings.RAG_RAW_DIR) / file_name
    if file_name in _private_document_names():
        raise HTTPException(status_code=404, detail="Không tìm thấy file PDF đang dùng.")
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Không tìm thấy file PDF đang dùng.")
    return FileResponse(path, media_type="application/pdf", filename=file_name, content_disposition_type="inline")
