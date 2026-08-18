"""流程 API（contracts: flow，US4）。"""
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_session
from app.core.errors import NotFoundError
from app.models.project import ReviewProject
from app.services.flow import get_project_flow

router = APIRouter(tags=["flow"])


@router.get("/projects/{project_id}/flow")
async def project_flow(project_id: str, session: AsyncSession = Depends(get_session)) -> dict:
    project = await session.get(ReviewProject, project_id)
    if project is None:
        raise NotFoundError(f"project {project_id} not found")
    graph = await get_project_flow(session, project_id)
    return {
        "nodes": [
            {
                "id": n.id,
                "label": n.label,
                "date": n.date,
                "is_deadline": n.is_deadline,
                "clause_id": n.clause_id,
                "alert": n.alert,
                "alert_message": n.alert_message,
            }
            for n in graph.nodes
        ],
        "edges": graph.edges,
        "alert_days": graph.alert_days,
    }
