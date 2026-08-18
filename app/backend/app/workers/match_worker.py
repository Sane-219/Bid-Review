"""match worker：资质库构建 + 匹配 + 清单 version 递增 + 降级通知（T038）。"""
import json

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_session_factory
from app.core.logging import get_logger
from app.models.matching import QualificationItem, ReviewChecklist
from app.models.project import ReviewProject
from app.models.task import ProcessingTask
from app.services.matching import build_conclusion, run_matching
from app.services.qualifications import build_qualifications

log = get_logger("match_worker")


async def process_match(session: AsyncSession, task: ProcessingTask) -> None:
    task.mark_running()
    await session.commit()

    project = await session.get(ReviewProject, task.project_id)
    deadline = project.bid_deadline.date() if project and project.bid_deadline else None

    # 1) 重建资质库（幂等）
    await session.execute(
        delete(QualificationItem).where(QualificationItem.project_id == task.project_id)
    )
    await build_qualifications(session, task.project_id)
    task.progress = 30
    task.checkpoint = json.dumps({"stage": "qualifications"})
    await session.commit()

    # 2) 匹配并生成新版本清单
    result = await run_matching(session, task.project_id, deadline)
    max_version = (
        await session.execute(
            select(func.max(ReviewChecklist.version)).where(
                ReviewChecklist.project_id == task.project_id
            )
        )
    ).scalar() or 0
    checklist = ReviewChecklist(
        project_id=task.project_id,
        version=max_version + 1,
        degraded=result["degraded"],
        degraded_note="语义复核降级：部分结论为规则引擎结果，请人工确认"
        if result["degraded"]
        else None,
    )
    session.add(checklist)
    await session.flush()
    for clause, decision in result["decisions"]:
        session.add(build_conclusion(checklist.id, clause, decision))
    task.progress = 100
    task.mark_succeeded()
    task.checkpoint = json.dumps({"stage": "done", "checklist_version": checklist.version})
    await session.commit()
    log.info(
        "match done project=%s version=%d conclusions=%d",
        task.project_id, checklist.version, result["count"],
    )


async def handle_job(job) -> None:
    data = job.data if hasattr(job, "data") else job["data"]
    async with get_session_factory()() as session:
        task = await session.get(ProcessingTask, data["task_id"])
        if task is None:
            return
        await process_match(session, task)
