"""
File: run.py
Mô tả: File khởi động nhanh server FastAPI cho môi trường phát triển cục bộ.
Cách chạy:
    python run.py
"""

import os
import sys

# The Windows console may default to cp1252, which cannot print the startup
# banner (or Vietnamese log messages). Configure UTF-8 before starting Uvicorn
# so the API does not exit before it binds its port.
os.environ["PYTHONIOENCODING"] = "utf-8"
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

import uvicorn
from app.core.config import settings

if __name__ == "__main__":
    print(f"🚀 Đang khởi động {settings.PROJECT_NAME} tại http://localhost:{settings.PORT}")
    print(f"📄 Xem tài liệu Swagger UI tại: http://localhost:{settings.PORT}/docs")
    uvicorn.run(
        "app.main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=settings.DEBUG
    )
