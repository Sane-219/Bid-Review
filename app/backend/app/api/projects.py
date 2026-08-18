"""审查项目 API（contracts: /projects，FR-001）。"""
from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_session
from app.core.errors import NotFoundError
from app.models.project import ReviewProject
from app.schemas.project import ProjectAction, ProjectCreate, ProjectOut
from app.services.projects import delete_project as delete_project_service

router = APIRouter(tags=["projects"])


@router.post("/projects", status_code=201, response_model=ProjectOut)
async def create_project(
    body: ProjectCreate, session: AsyncSession = Depends(get_session)
) -> ReviewProject:
    project = ReviewProject(name=body.name)
    session.add(project)
    await session.commit()
    await session.refresh(project)
    return project


@router.get("/projects", response_model=list[ProjectOut])
async def list_projects(session: AsyncSession = Depends(get_session)) -> list[ReviewProject]:
    result = await session.execute(select(ReviewProject).order_by(ReviewProject.created_at))
    return list(result.scalars().all())


@router.get("/projects/{project_id}", response_model=ProjectOut)
async def get_project(
    project_id: str, session: AsyncSession = Depends(get_session)
) -> ReviewProject:
    project = await session.get(ReviewProject, project_id)
    if project is None:
        raise NotFoundError(f"project {project_id} not found")
    return project


@router.patch("/projects/{project_id}", response_model=ProjectOut)
async def patch_project(
    project_id: str,
    body: ProjectAction,
    session: AsyncSession = Depends(get_session),
) -> ReviewProject:
    project = await session.get(ReviewProject, project_id)
    if project is None:
        raise NotFoundError(f"project {project_id} not found")
    target = "archived" if body.action == "archive" else "completed"
    try:
        project.transition(target)
    except ValueError as exc:
        from app.core.errors import BusinessRuleError

        raise BusinessRuleError(str(exc)) from exc
    await session.commit()
    await session.refresh(project)
    return project


@router.delete("/projects/{project_id}", status_code=204)
async def delete_project(
    project_id: str, session: AsyncSession = Depends(get_session)
) -> None:
    if not await delete_project_service(session, project_id):
        raise NotFoundError(f"project {project_id} not found")
