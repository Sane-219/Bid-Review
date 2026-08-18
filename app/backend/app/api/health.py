"""健康与降级状态端点（contracts: /health, /health/degradation）。"""
from pathlib import Path

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.db import get_session
from app.integrations.llm_gateway import get_breaker

router = APIRouter(tags=["health"])


@router.get("/health")
async def health(session: AsyncSession = Depends(get_session)) -> dict:
    checks: dict[str, str] = {}
    try:
        await session.execute(text("SELECT 1"))
        checks["db"] = "ok"
    except Exception:  # noqa: BLE001 - 健康检查需捕获所有异常
        checks["db"] = "error"
    settings = get_settings()
    try:
        Path(settings.lancedb_dir).mkdir(parents=True, exist_ok=True)
        checks["lancedb"] = "ok"
    except OSError:
        checks["lancedb"] = "error"
    try:
        Path(settings.storage_dir).mkdir(parents=True, exist_ok=True)
        checks["storage"] = "ok"
    except OSError:
        checks["storage"] = "error"
    checks["gateway"] = "degraded" if get_breaker().open else "ok"
    return {"status": "ok", "components": checks}


@router.get("/health/degradation")
async def degradation() -> dict:
    breaker = get_breaker()
    if breaker.open:
        return {
            "gateway_available": False,
            "notice": "智能分析服务不可用，系统已降级为规则匹配模式。",
        }
    return {"gateway_available": True, "notice": None}
