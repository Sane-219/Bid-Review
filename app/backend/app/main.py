"""FastAPI 应用骨架：统一错误模型、路由注册、生命周期（T012）。"""
import asyncio
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.api import (
    clauses,
    documents,
    flow,
    health,
    matching,
    projects,
    references,
    reports,
)
from app.core.config import get_settings
from app.core.errors import APIError
from app.core.logging import configure_logging, get_logger
from app.core.queue import close_queues, start_memory_workers

log = get_logger("main")


@asynccontextmanager
async def lifespan(app: FastAPI):
    configure_logging()
    settings = get_settings()
    Path(settings.storage_dir).mkdir(parents=True, exist_ok=True)
    Path(settings.lancedb_dir).mkdir(parents=True, exist_ok=True)
    mem_workers: asyncio.Task | None = None
    if settings.queue_backend == "memory":
        # 开发单进程模式：workers 随 API 进程内运行，无需 Redis/Memurai
        from app.workers.run import PROCESSORS

        mem_workers = start_memory_workers(PROCESSORS)
    log.info("app started: %s (queue=%s)", settings.app_name, settings.queue_backend)
    yield
    if mem_workers is not None:
        mem_workers.cancel()
    await close_queues()
    log.info("app stopped")


def create_app() -> FastAPI:
    app = FastAPI(title="招投标文件智能审查平台", version="0.1.0", lifespan=lifespan)

    @app.exception_handler(APIError)
    async def api_error_handler(_request: Request, exc: APIError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status,
            content={
                "error": {
                    "code": exc.code,
                    "message": exc.message,
                    **({"hint": exc.hint} if exc.hint else {}),
                }
            },
        )

    app.include_router(health.router, prefix="/api/v1")
    app.include_router(projects.router, prefix="/api/v1")
    app.include_router(documents.router, prefix="/api/v1")
    app.include_router(clauses.router, prefix="/api/v1")
    app.include_router(matching.router, prefix="/api/v1")
    app.include_router(flow.router, prefix="/api/v1")
    app.include_router(reports.router, prefix="/api/v1")
    app.include_router(references.router, prefix="/api/v1")
    return app


app = create_app()
