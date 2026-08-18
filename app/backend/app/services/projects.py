"""项目删除服务：级联清理 DB / 磁盘 / 向量库（audit_logs 为 append-only 保留）。"""
import shutil
from pathlib import Path

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.logging import get_logger
from app.integrations import lancedb
from app.models.clause import ExtractedClause
from app.models.document import Document, DocumentPage
from app.models.matching import MatchConclusion, QualificationItem, ReviewChecklist
from app.models.project import ReviewProject
from app.models.report import ReviewReport
from app.models.task import ProcessingTask

log = get_logger("projects")


async def delete_project(session: AsyncSession, project_id: str) -> bool:
    """删除项目及其全部产物；不存在返回 False。"""
    if await session.get(ReviewProject, project_id) is None:
        return False

    doc_ids = (
        select(Document.id).where(Document.project_id == project_id).scalar_subquery()
    )
    # 子表 → 父表顺序删除，避免 FK 约束违反
    await session.execute(
        delete(MatchConclusion).where(MatchConclusion.project_id == project_id)
    )
    await session.execute(
        delete(ReviewChecklist).where(ReviewChecklist.project_id == project_id)
    )
    await session.execute(
        delete(QualificationItem).where(QualificationItem.project_id == project_id)
    )
    await session.execute(
        delete(ExtractedClause).where(ExtractedClause.project_id == project_id)
    )
    await session.execute(
        delete(DocumentPage).where(DocumentPage.document_id.in_(doc_ids))
    )
    await session.execute(delete(Document).where(Document.project_id == project_id))
    await session.execute(
        delete(ProcessingTask).where(ProcessingTask.project_id == project_id)
    )
    await session.execute(delete(ReviewReport).where(ReviewReport.project_id == project_id))
    await session.execute(delete(ReviewProject).where(ReviewProject.id == project_id))
    await session.commit()

    # 磁盘产物（上传原件/页图/报告）统一位于 storage/{project_id}
    shutil.rmtree(Path(get_settings().storage_dir) / project_id, ignore_errors=True)
    lancedb.delete_by_project(project_id)
    log.info("project deleted: %s", project_id)
    return True
