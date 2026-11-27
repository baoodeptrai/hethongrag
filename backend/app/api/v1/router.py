from fastapi import APIRouter
from app.api.v1.endpoints import health, chat, documents, accounts

api_router = APIRouter()

api_router.include_router(health.router, tags=["Hệ thống"])
api_router.include_router(chat.router, tags=["Hỏi đáp Trợ lý ảo AI"])
api_router.include_router(documents.router, tags=["Tài liệu đọc"])
api_router.include_router(accounts.router, tags=["Tài khoản và không gian cá nhân"])
