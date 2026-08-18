"""报告 API：创建 / 状态 / 下载（contracts: reports，US5）。"""
import json
from pathlib import Path

from fastapi import APIRouter, Depends
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_session
from app.core.errors import BusinessRuleError, NotFoundError
from app.core.queue import add_job
from app.models.report import REPORT_FORMATS, ReviewReport
from app.models.task import ProcessingTask

router = APIRouter(tags=["reports"])


class ReportCreate(BaseModel):
    format: str


class ReportOut(BaseModel):
    id: str
    project_id: str
    format: str
    status: str
    content_hash: str | None
    error_message: str | None

    model_config = {"from_attributes": True}


@router.post("/projects/{project_id}/reports", status_code=202, response_model=ReportOut)
async def create_report(
    project_id: str,
    body: ReportCreate,
    session: AsyncSession = Depends(get_session),
) -> ReviewReport:
    if body.format not in REPORT_FORMATS:
        raise BusinessRuleError(f"不支持的格式: {body.format}", hint="可选 docx/pdf/xlsx")
    report = ReviewReport(project_id=project_id, format=body.format)
    session.add(report)
    await session.flush()  # 先落库拿到 report.id，避免 checkpoint 写入 null
    task = ProcessingTask(project_id=project_id, type="export")
    task.checkpoint = json.dumps({"report_id": report.id})
    session.add(task)
    await session.commit()
    await session.refresh(report)
    await session.refresh(task)
    await add_job(
        "export", task.id, {"task_id": task.id, "report_id": report.id}
    )
    return report


@router.get("/reports/{report_id}", response_model=ReportOut)
async def get_report(
    report_id: str, session: AsyncSession = Depends(get_session)
) -> ReviewReport:
    report = await session.get(ReviewReport, report_id)
    if report is None:
        raise NotFoundError(f"report {report_id} not found")
    return report


@router.get("/projects/{project_id}/reports", response_model=list[ReportOut])
async def list_reports(
    project_id: str, session: AsyncSession = Depends(get_session)
) -> list[ReviewReport]:
    result = await session.execute(
        select(ReviewReport)
        .where(ReviewReport.project_id == project_id)
        .order_by(ReviewReport.created_at)
    )
    return list(result.scalars().all())


@router.get("/reports/{report_id}/download")
async def download_report(
    report_id: str, session: AsyncSession = Depends(get_session)
) -> FileResponse:
    report = await session.get(ReviewReport, report_id)
    if report is None:
        raise NotFoundError(f"report {report_id} not found")
    if report.status != "ready" or not report.file_path:
        raise BusinessRuleError(
            f"报告状态 {report.status} 不可下载", hint="等待导出任务完成后再试"
        )
    path = Path(report.file_path)
    if not path.exists():
        raise NotFoundError("报告文件不存在，请重新导出")
    return FileResponse(
        path,
        filename=path.name,
        headers={"X-Content-Hash": report.content_hash or ""},
    )
