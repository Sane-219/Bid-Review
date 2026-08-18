"""文档 API：上传 / 按页浏览 / 失败重试（contracts: documents，FR-002~FR-005）。"""
from fastapi import APIRouter, Depends, UploadFile
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_session
from app.core.errors import BusinessRuleError, NotFoundError
from app.core.queue import add_job
from app.models.document import Document, DocumentPage
from app.models.task import ProcessingTask
from app.schemas.document import DocumentOut, PageOut, UploadResponse
from app.services.ingest import save_upload

router = APIRouter(tags=["documents"])


@router.post(
    "/projects/{project_id}/documents", status_code=201, response_model=UploadResponse
)
async def upload_document(
    project_id: str,
    kind: str,
    file: UploadFile,
    session: AsyncSession = Depends(get_session),
) -> UploadResponse:
    doc = await save_upload(session, project_id, kind, file)
    task = ProcessingTask(project_id=project_id, document_id=doc.id, type="ocr")
    session.add(task)
    doc.status = "queued"
    await session.commit()
    await session.refresh(task)
    await add_job("ocr", task.id, {"task_id": task.id, "document_id": doc.id})
    return UploadResponse(document_id=doc.id, task_id=task.id)


@router.get("/documents/{document_id}", response_model=DocumentOut)
async def get_document(
    document_id: str, session: AsyncSession = Depends(get_session)
) -> Document:
    doc = await session.get(Document, document_id)
    if doc is None:
        raise NotFoundError(f"document {document_id} not found")
    return doc


@router.get("/documents/{document_id}/pages", response_model=list[PageOut])
async def list_pages(
    document_id: str, session: AsyncSession = Depends(get_session)
) -> list[PageOut]:
    doc = await session.get(Document, document_id)
    if doc is None:
        raise NotFoundError(f"document {document_id} not found")
    result = await session.execute(
        select(DocumentPage)
        .where(DocumentPage.document_id == document_id)
        .order_by(DocumentPage.page_no)
    )
    return [
        PageOut(
            id=p.id,
            page_no=p.page_no,
            text=p.text,
            confidence=p.confidence,
            needs_review=p.needs_review,
        )
        for p in result.scalars().all()
    ]


@router.post("/documents/{document_id}/retry", response_model=UploadResponse)
async def retry_document(
    document_id: str, session: AsyncSession = Depends(get_session)
) -> UploadResponse:
    doc = await session.get(Document, document_id)
    if doc is None:
        raise NotFoundError(f"document {document_id} not found")
    if doc.status not in {"failed", "parsed"}:
        raise BusinessRuleError(
            f"状态 {doc.status} 不允许重试", hint="仅 failed/parsed 文档可重试"
        )
    result = await session.execute(
        select(ProcessingTask)
        .where(
            ProcessingTask.document_id == document_id,
            ProcessingTask.type == "ocr",
        )
        .order_by(ProcessingTask.created_at.desc())
    )
    task = result.scalars().first()
    if task is None:
        task = ProcessingTask(project_id=doc.project_id, document_id=doc.id, type="ocr")
        session.add(task)
    else:
        task.status = "queued"
        task.last_error = None
        task.attempts += 1
    doc.status = "queued"
    doc.error_message = None
    await session.commit()
    await session.refresh(task)
    await add_job("ocr", task.id, {"task_id": task.id, "document_id": doc.id})
    return UploadResponse(document_id=doc.id, task_id=task.id)


@router.get("/projects/{project_id}/tasks", response_model=list[dict])
async def list_project_tasks(
    project_id: str, session: AsyncSession = Depends(get_session)
) -> list[dict]:
    result = await session.execute(
        select(ProcessingTask)
        .where(ProcessingTask.project_id == project_id)
        .order_by(ProcessingTask.created_at)
    )
    return [
        {
            "id": t.id,
            "type": t.type,
            "document_id": t.document_id,
            "status": t.status,
            "progress": t.progress,
            "last_error": t.last_error,
        }
        for t in result.scalars().all()
    ]
