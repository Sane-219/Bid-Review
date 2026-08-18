"""历史引用 API（contracts: references，US6）。"""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_session
from app.services.references import find_references

router = APIRouter(tags=["references"])


@router.get("/conclusions/{conclusion_id}/references")
async def conclusion_references(
    conclusion_id: str,
    limit: int = Query(default=5, ge=1, le=20),
    session: AsyncSession = Depends(get_session),
) -> dict:
    return await find_references(session, conclusion_id, limit=limit)
