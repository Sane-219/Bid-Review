"""OCR worker：识别管线 + 页级置信度 + checkpoint 断点续跑（T022，FR-003/FR-005）。

checkpoint 语义：ProcessingTask.checkpoint 存 JSON {"done_pages": N}，重试时跳过
已完成页（幂等：先删旧页再按 checkpoint 续写）。
"""
import json
from pathlib import Path

from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.db import get_session_factory
from app.core.logging import get_logger
from app.integrations.ocr import parse_pages
from app.models.document import Document, DocumentPage
from app.models.task import ProcessingTask

log = get_logger("ocr_worker")


def _load_checkpoint(task: ProcessingTask) -> int:
    if task.checkpoint:
        try:
            return int(json.loads(task.checkpoint).get("done_pages", 0))
        except (ValueError, TypeError):
            return 0
    return 0


async def process_ocr(session: AsyncSession, task: ProcessingTask) -> None:
    doc = await session.get(Document, task.document_id or "")
    if doc is None or not doc.local_path:
        task.mark_failed("document or local file missing")
        await session.commit()
        return

    task.mark_running()
    doc.status = "processing"
    await session.commit()

    done_pages = _load_checkpoint(task)
    if done_pages == 0:
        await session.execute(
            delete(DocumentPage).where(DocumentPage.document_id == doc.id)
        )

    try:
        pages = parse_pages(Path(doc.local_path))
    except Exception as exc:  # noqa: BLE001 - 记录失败后由重试机制接管
        doc.status = "failed"
        doc.error_message = str(exc)[:2000]
        task.mark_failed(str(exc)[:2000])
        await session.commit()
        log.warning("ocr failed doc=%s: %s", doc.id, exc)
        return

    threshold = get_settings().ocr_confidence_threshold
    total = len(pages)
    review_count = 0
    for page in pages:
        if page.page_no <= done_pages:
            continue
        needs_review = page.confidence < threshold
        review_count += 1 if needs_review else 0
        session.add(
            DocumentPage(
                document_id=doc.id,
                page_no=page.page_no,
                text=page.text,
                confidence=page.confidence,
                needs_review=needs_review,
            )
        )
        task.progress = int(page.page_no / max(total, 1) * 100)
        task.checkpoint = json.dumps({"done_pages": page.page_no})
        await session.commit()

    doc.status = "parsed"
    doc.needs_review_pages = review_count
    task.mark_succeeded()
    await session.commit()
    log.info("ocr done doc=%s pages=%d needs_review=%d", doc.id, total, review_count)

    # 招标/历史文档解析完成后自动进入嵌入管线（US6 数据流）
    if doc.kind in {"tender", "historical"}:
        from app.core.queue import add_job
        from app.models.task import ProcessingTask

        embed_task = ProcessingTask(
            project_id=doc.project_id, document_id=doc.id, type="embed"
        )
        session.add(embed_task)
        await session.commit()
        await session.refresh(embed_task)
        await add_job(
            "embed", embed_task.id, {"task_id": embed_task.id, "document_id": doc.id}
        )


async def handle_job(job) -> None:
    """BullMQ/MemoryBackend 入口。"""
    data = job.data if hasattr(job, "data") else job["data"]
    task_id = data["task_id"]
    async with get_session_factory()() as session:
        task = await session.get(ProcessingTask, task_id)
        if task is None:
            log.warning("task %s vanished, skip", task_id)
            return
        await process_ocr(session, task)
