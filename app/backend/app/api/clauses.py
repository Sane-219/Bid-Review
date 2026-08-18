"""条款 API：列表/详情/触发提取（contracts: clauses，FR-006~FR-009）。"""
from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_session
from app.core.errors import NotFoundError
from app.core.queue import add_job
from app.models.clause import CLAUSE_CATEGORIES, ExtractedClause
from app.models.project import ReviewProject
from app.models.task import ProcessingTask
from app.schemas.clause import ClauseOut, ExtractTriggerOut

router = APIRouter(tags=["clauses"])


@router.get("/projects/{project_id}/clauses", response_model=list[ClauseOut])
async def list_clauses(
    project_id: str,
    category: str | None = Query(default=None),
    session: AsyncSession = Depends(get_session),
) -> list[ExtractedClause]:
    stmt = select(ExtractedClause).where(ExtractedClause.project_id == project_id)
    if category:
        if category not in CLAUSE_CATEGORIES:
            raise NotFoundError(f"unknown clause category: {category}")
        stmt = stmt.where(ExtractedClause.category == category)
    result = await session.execute(stmt.order_by(ExtractedClause.page_no))
    return list(result.scalars().all())


@router.get("/clauses/{clause_id}", response_model=ClauseOut)
async def get_clause(
    clause_id: str, session: AsyncSession = Depends(get_session)
) -> ExtractedClause:
    clause = await session.get(ExtractedClause, clause_id)
    if clause is None:
        raise NotFoundError(f"clause {clause_id} not found")
    return clause


@router.post(
    "/projects/{project_id}/extract", status_code=202, response_model=ExtractTriggerOut
)
async def trigger_extract(
    project_id: str, session: AsyncSession = Depends(get_session)
) -> ExtractTriggerOut:
    project = await session.get(ReviewProject, project_id)
    if project is None:
        raise NotFoundError(f"project {project_id} not found")
    task = ProcessingTask(project_id=project_id, type="extract")
    session.add(task)
    if project.status == "draft":
        project.transition("reviewing")
    await session.commit()
    await session.refresh(task)
    await add_job("extract", task.id, {"task_id": task.id})
    return ExtractTriggerOut(task_id=task.id, status=task.status)
