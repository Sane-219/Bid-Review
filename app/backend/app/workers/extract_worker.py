"""extract worker：条款提取任务（进度上报 + checkpoint，T030）。"""
import json

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_session_factory
from app.core.logging import get_logger
from app.models.document import Document
from app.models.task import ProcessingTask
from app.services.extraction import extract_for_document

log = get_logger("extract_worker")


async def process_extract(session: AsyncSession, task: ProcessingTask) -> None:
    task.mark_running()
    await session.commit()
    result = await session.execute(
        select(Document).where(
            Document.project_id == task.project_id, Document.kind == "tender"
        )
    )
    tenders = list(result.scalars().all())
    done = set(json.loads(task.checkpoint).get("done_docs", [])) if task.checkpoint else set()
    total = max(len(tenders), 1)
    summary = {"degraded": False}
    for idx, doc in enumerate(tenders, start=1):
        if doc.id in done:
            continue
        try:
            r = await extract_for_document(session, task.project_id, doc.id)
            summary["degraded"] = summary["degraded"] or r["degraded"]
        except Exception as exc:  # noqa: BLE001
            task.mark_failed(str(exc)[:2000])
            await session.commit()
            raise
        done.add(doc.id)
        task.progress = int(idx / total * 100)
        task.checkpoint = json.dumps({"done_docs": sorted(done)})
        await session.commit()
    task.mark_succeeded()
    task.checkpoint = json.dumps({"done_docs": sorted(done), **summary})
    await session.commit()
    log.info("extract done project=%s docs=%d", task.project_id, len(tenders))


async def handle_job(job) -> None:
    data = job.data if hasattr(job, "data") else job["data"]
    async with get_session_factory()() as session:
        task = await session.get(ProcessingTask, data["task_id"])
        if task is None:
            return
        await process_extract(session, task)
