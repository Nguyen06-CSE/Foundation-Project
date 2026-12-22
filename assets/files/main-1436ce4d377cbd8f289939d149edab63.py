# backend/app/main.py

import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import DBAPIError

from app.routers import workspace_tags
from app.routers.academic import router as academic_router
from app.routers.auth import router as auth_router
from app.routers.categories import router as categories_router
from app.routers.document_versions import router as document_versions_router
from app.routers.documents import router as documents_router
from app.routers.download_logs import router as download_logs_router
from app.routers.favorites import router as favorites_router
from app.routers.folders import router as folders_router
from app.routers.groups import router as groups_router
from app.jobs.scheduler import register_jobs, scheduler
from app.routers.notes import router as notes_router
from app.routers.notifications import router as notifications_router
from app.routers.search import router as search_router
from app.routers.tags import router as tags_router
from app.routers.trash import router as trash_router
from app.routers.users import router as users_router
from app.routers.workspaces import router as workspaces_router
from app.routers.library import router as library_router
from app.routers.stats import router as stats_router
from app.routers.dashboard import router as dashboard_router
from app.routers.todos import router as todos_router
from app.routers.shares import router as shares_router
from app.routers.document_insights import router as document_insights_router
from app.core.config import ROOT_DIR

app = FastAPI(
    title="Thư Viện Số - Quản Lí Tài Liệu",
    description="Hệ thống quản tài liệu số của thư viện",
    version="0.1.0",
)

# Nội dung tài liệu chỉ được phục vụ sau khi kiểm tra quyền theo ID.
STORAGE_DIR = ROOT_DIR / "storage"
os.makedirs(STORAGE_DIR / "thumbnails", exist_ok=True)
os.makedirs(STORAGE_DIR / "personal", exist_ok=True)
os.makedirs(STORAGE_DIR / "groups", exist_ok=True)
os.makedirs(STORAGE_DIR / "orphaned", exist_ok=True)
os.makedirs(STORAGE_DIR / "community", exist_ok=True)
os.makedirs(STORAGE_DIR / "markdowns", exist_ok=True)


@app.exception_handler(DBAPIError)
async def handle_data_rule(request, error):
    errors = {
        "P4003": (403, "Bạn không có quyền thực hiện thao tác này"),
        "P4004": (404, "Không tìm thấy nhóm hoặc tài liệu"),
        "P4024": (409, "Trạng thái hoặc thời hạn giải tán không cho phép thao tác này"),
        "P4090": (409, "Gói đã duyệt thiếu tệp công khai. Cần kiểm tra trước khi xóa nguồn."),
        "P4030": (409, "Tài liệu đã hết hạn khôi phục hoặc thiếu ngày xóa"),
    }
    code = getattr(error.orig, "sqlstate", None)
    if code not in errors:
        raise error
    status, detail = errors[code]
    return JSONResponse(status_code=status, content={"detail": detail})


app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://localhost:5174",
        "http://localhost:3000",
        "http://127.0.0.1:5173",
        "http://127.0.0.1:5174",
        "https://macbook-pro-2.taile4a1e8.ts.net",
        "https://foundation-project-murex.vercel.app",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Đăng ký tất cả các router
app.include_router(auth_router)
app.include_router(users_router)
app.include_router(categories_router)
app.include_router(tags_router)
app.include_router(documents_router)
app.include_router(document_insights_router)
app.include_router(document_versions_router)
app.include_router(notes_router)
app.include_router(favorites_router)
app.include_router(download_logs_router)
app.include_router(search_router)
app.include_router(workspaces_router)
app.include_router(trash_router)
app.include_router(academic_router)
app.include_router(notifications_router)
app.include_router(folders_router)
app.include_router(groups_router)
app.include_router(workspace_tags.router)
app.include_router(library_router)
app.include_router(stats_router)
app.include_router(dashboard_router)
app.include_router(todos_router)
app.include_router(shares_router)


@app.on_event("startup")
async def startup():
    # All schema changes run through Alembic before workers start.
    if not scheduler.running:
        register_jobs()
        scheduler.start()


@app.on_event("shutdown")
async def shutdown():
    if scheduler.running:
        scheduler.shutdown()


@app.get("/health")
def health_check():
    return {"status": "ok"}
