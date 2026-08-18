"""匹配 API：资质库 / 触发匹配 / 清单增量 / 人工判定（contracts: matching，FR-010~FR-012）。"""
from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_session
from app.core.errors import BusinessRuleError, NotFoundError
from app.core.queue import add_job
from app.models.matching import RESULTS, MatchConclusion, QualificationItem, ReviewChecklist
from app.models.project import ReviewProject
from app.models.task import ProcessingTask
from app.schemas.clause import ExtractTriggerOut
from app.schemas.matching import (
    ChecklistBundle,
    ChecklistOut,
    ConclusionOut,
    OverrideBody,
    QualificationOut,
)

router = APIRouter(tags=["matching"])


@router.get("/projects/{project_id}/qualifications", response_model=list[QualificationOut])
async def list_qualifications(
    project_id: str, session: AsyncSession = Depends(get_session)
) -> list[QualificationItem]:
    result = await session.execute(
        select(QualificationItem)
        .where(QualificationItem.project_id == project_id)
        .order_by(QualificationItem.created_at)
    )
    return list(result.scalars().all())


@router.post("/projects/{project_id}/match", status_code=202, response_model=ExtractTriggerOut)
async def trigger_match(
    project_id: str, session: AsyncSession = Depends(get_session)
) -> ExtractTriggerOut:
    project = await session.get(ReviewProject, project_id)
    if project is None:
        raise NotFoundError(f"project {project_id} not found")
    task = ProcessingTask(project_id=project_id, type="match")
    session.add(task)
    await session.commit()
    await session.refresh(task)
    await add_job("match", task.id, {"task_id": task.id})
    return ExtractTriggerOut(task_id=task.id, status=task.status)


@router.get("/projects/{project_id}/checklist", response_model=ChecklistBundle | None)
async def get_checklist(
    project_id: str,
    since_version: int = Query(default=0),
    session: AsyncSession = Depends(get_session),
) -> ChecklistBundle | None:
    """返回最新版本清单；since_version 命中最新版时返回 304 语义的空体（离线增量同步）。"""
    result = await session.execute(
        select(ReviewChecklist)
        .where(ReviewChecklist.project_id == project_id)
        .order_by(ReviewChecklist.version.desc())
    )
    checklist = result.scalars().first()
    if checklist is None:
        return None
    if checklist.version <= since_version:
        return None
    conclusions = await session.execute(
        select(MatchConclusion)
        .where(MatchConclusion.checklist_id == checklist.id)
        .order_by(MatchConclusion.created_at)
    )
    return ChecklistBundle(
        checklist=ChecklistOut.model_validate(checklist),
        conclusions=[ConclusionOut.model_validate(c) for c in conclusions.scalars().all()],
    )


@router.patch("/conclusions/{conclusion_id}", response_model=ConclusionOut)
async def override_conclusion(
    conclusion_id: str,
    body: OverrideBody,
    session: AsyncSession = Depends(get_session),
) -> MatchConclusion:
    if body.result not in RESULTS:
        raise BusinessRuleError(
            f"非法判定结果: {body.result}", hint="可选 satisfied/missing/at_risk"
        )
    conclusion = await session.get(MatchConclusion, conclusion_id)
    if conclusion is None:
        raise NotFoundError(f"conclusion {conclusion_id} not found")
    conclusion.human_override = body.result
    conclusion.needs_human_review = False
    await session.commit()
    await session.refresh(conclusion)
    return conclusion
