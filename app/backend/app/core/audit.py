"""审计日志写入（宪法原则 I / FR-017）。"""
import hashlib
import json
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.audit import AuditLog


def hash_payload(obj: Any) -> str:
    canonical = json.dumps(obj, ensure_ascii=False, sort_keys=True, default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


async def write_audit(
    session: AsyncSession,
    *,
    data_category: str,
    payload_hash: str,
    project_id: str | None = None,
    receipt: str = "",
) -> None:
    session.add(
        AuditLog(
            project_id=project_id,
            channel="llm_gateway",
            data_category=data_category,
            receipt=receipt,
            payload_hash=payload_hash,
        )
    )
    await session.commit()
