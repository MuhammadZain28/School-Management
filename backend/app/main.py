from fastapi import APIRouter, Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sqlalchemy import text

from app.core.config import settings
from app.core.db import get_engine
from app.core.deps import get_actor, require_api_secret
from app.core.errors import register_exception_handlers
from app.core.logging import RequestIdMiddleware, configure_logging
from app.modules.academic.router import router as academic_router
from app.modules.attendance.router import router as attendance_router
from app.modules.auth.router import router as auth_router
from app.modules.books.router import router as books_router
from app.modules.fees.router import router as fees_router
from app.modules.reports.router import router as reports_router
from app.modules.settings.router import router as settings_router
from app.modules.students.router import router as students_router
from app.modules.teachers.router import router as teachers_router
from app.modules.voice.router import router as voice_router

configure_logging()


class HealthResponse(BaseModel):
    status: str
    app_version: str
    schema_revision: str | None
    deployment_mode: str


def create_app() -> FastAPI:
    application = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
    )

    application.add_middleware(RequestIdMiddleware)
    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    register_exception_handlers(application)
    application.include_router(
        auth_router,
        prefix="/api/v1",
        dependencies=[Depends(require_api_secret)],
    )

    def _health_check() -> HealthResponse:
        rev: str | None = None
        db_status = "healthy"
        try:
            with get_engine().connect() as conn:
                rev = conn.execute(text("SELECT version_num FROM alembic_version LIMIT 1")).scalar()
        except Exception:
            db_status = "degraded"
        return HealthResponse(
            status=db_status,
            app_version=settings.APP_VERSION,
            schema_revision=rev,
            deployment_mode=settings.DEPLOYMENT_MODE,
        )

    @application.get("/health", response_model=HealthResponse, tags=["system"])
    def health_root() -> HealthResponse:
        return _health_check()

    @application.get("/api/health", response_model=HealthResponse, tags=["system"])
    def health_api() -> HealthResponse:
        return _health_check()

    v1_router = APIRouter(
        prefix="/api/v1",
        dependencies=[Depends(require_api_secret), Depends(get_actor)],
    )
    v1_router.include_router(settings_router)
    v1_router.include_router(academic_router)
    v1_router.include_router(books_router)
    v1_router.include_router(teachers_router)
    v1_router.include_router(students_router)
    v1_router.include_router(fees_router)
    v1_router.include_router(attendance_router)
    v1_router.include_router(reports_router)
    v1_router.include_router(voice_router)

    application.include_router(v1_router)

    @application.get("/api/v1/health", response_model=HealthResponse, tags=["system"])
    def health_v1() -> HealthResponse:
        return _health_check()

    return application


app = create_app()
