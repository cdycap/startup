import os

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes_agents import router as agents_router
from app.api.routes_chat import router as chat_router
from app.api.routes_health import router as health_router
from app.api.routes_logs import router as logs_router
from app.api.routes_playbooks import router as playbooks_router
from app.api.routes_projects import router as projects_router
from app.api.routes_reports import router as reports_router
from app.core.config import settings
from app.core.runtime_logs import install_global_logging_handler, push_system_log
from app.schemas.orchestration import LLM_UNAVAILABLE_USER_MESSAGE
from app.services.llm_client import LLMClientError, LLMUnavailableError


install_global_logging_handler()
push_system_log(
    source="app",
    message=f"{settings.app_name} 부팅",
    level="info",
    category="system",
    payload={"app_env": settings.app_env, "llm_provider": settings.llm_provider},
)


def _resolve_cors_origins() -> list[str]:
    """FRONTEND_URLS(콤마 구분) 우선, 없으면 FRONTEND_URL 단일값 사용."""
    raw_urls = os.getenv("FRONTEND_URLS", "")
    origins = [origin.strip() for origin in raw_urls.split(",") if origin.strip()]
    if settings.frontend_url and settings.frontend_url not in origins:
        origins.append(settings.frontend_url)
    if not origins:
        origins = ["http://localhost:3000"]
    return origins


def create_app() -> FastAPI:
    app = FastAPI(title=settings.app_name)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=_resolve_cors_origins(),
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Phase 6 LLM 필수 정책 (2026-05-09): 라우트가 LLMClientError를 캐치하지
    # 않고 위로 던진 경우(이중 안전망) FastAPI 글로벌 핸들러가 정중하게
    # 안내한다. 오케스트레이션 엔진은 LLMClientError를 자체 캐치해
    # status="llm_unavailable" 응답으로 변환하므로 본 핸들러는 그 외 경로
    # (직접 LLM 호출 라우트 등)를 위한 안전망이다.
    @app.exception_handler(LLMClientError)
    async def _handle_llm_client_error(
        request: Request, exc: LLMClientError
    ) -> JSONResponse:
        is_unavailable = isinstance(exc, LLMUnavailableError)
        push_system_log(
            source="app",
            message=(
                "LLM 영구 장애로 503 응답"
                if is_unavailable
                else f"LLM 호출 실패로 503 응답: {exc}"
            ),
            level="error",
            category="system",
            payload={
                "path": str(request.url.path),
                "error_class": exc.__class__.__name__,
                "is_unavailable": is_unavailable,
            },
        )
        return JSONResponse(
            status_code=503,
            content={
                "status": "llm_unavailable",
                "message": LLM_UNAVAILABLE_USER_MESSAGE,
                "detail": (
                    f"[LLM Client] {exc.__class__.__name__}: {exc}"
                ),
            },
            headers={"Retry-After": "5"},
        )

    app.include_router(health_router, prefix="/api")
    app.include_router(projects_router, prefix="/api")
    app.include_router(chat_router, prefix="/api")
    app.include_router(agents_router, prefix="/api")
    app.include_router(playbooks_router, prefix="/api")
    app.include_router(reports_router, prefix="/api")
    app.include_router(logs_router, prefix="/api")
    return app


app = create_app()
