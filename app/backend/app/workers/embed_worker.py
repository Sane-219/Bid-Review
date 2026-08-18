"""embed worker：父子分块（1500/400 tokens）+ 嵌入入库（T055，research R-04）。"""
import json
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.db import get_session_factory
from app.core.logging import get_logger
from app.integrations.embeddings import embed_texts
from app.integrations.lancedb import add_chunks
from app.models.document import Document, DocumentPage
from app.models.task import ProcessingTask

log = get_logger("embed_worker")


def split_parent_child(texts: list[str], parent_tokens: int, child_tokens: int) -> list[dict]:
    """LangChain 递归分块：父块聚合段落，子块检索粒度，子块回溯父块。"""
    from langchain_text_splitters import RecursiveCharacterTextSplitter

    full = "\n\n".join(t for t in texts if t.strip())
    if not full.strip():
        return []
    parent_splitter = RecursiveCharacterTextSplitter(
        chunk_size=parent_tokens * 2, chunk_overlap=100
    )
    child_splitter = RecursiveCharacterTextSplitter(chunk_size=child_tokens * 2, chunk_overlap=60)
    rows: list[dict] = []
    for parent in parent_splitter.split_text(full):
        parent_id = str(uuid.uuid4())
        for child in child_splitter.split_text(parent):
            rows.append({"parent_id": parent_id, "parent_text": parent, "text": child})
    return rows


TABLE_BY_KIND = {"tender": "tender_chunks", "historical": "historical_chunks"}


async def process_embed(session: AsyncSession, task: ProcessingTask) -> None:
    task.mark_running()
    await session.commit()
    doc = await session.get(Document, task.document_id or "")
    if doc is None or doc.kind not in TABLE_BY_KIND:
        task.mark_failed("document missing or unsupported kind")
        await session.commit()
        return

    pages = await session.execute(
        select(DocumentPage)
        .where(DocumentPage.document_id == doc.id)
        .order_by(DocumentPage.page_no)
    )
    texts = [p.text for p in pages.scalars().all()]
    settings = get_settings()
    chunks = split_parent_child(texts, settings.chunk_parent_tokens, settings.chunk_child_tokens)
    if not chunks:
        task.mark_succeeded()
        await session.commit()
        return

    vectors = embed_texts([c["text"] for c in chunks])
    rows = [
        {
            "chunk_id": str(uuid.uuid4()),
            "document_id": doc.id,
            "project_id": doc.project_id,
            "kind": doc.kind,
            "parent_id": c["parent_id"],
            "text": c["text"][:2000],
            "vector": vec,
        }
        for c, vec in zip(chunks, vectors, strict=False)
    ]
    add_chunks(TABLE_BY_KIND[doc.kind], rows)
    task.mark_succeeded()
    task.checkpoint = json.dumps({"chunks": len(rows)})
    await session.commit()
    log.info("embed done doc=%s chunks=%d", doc.id, len(rows))


async def handle_job(job) -> None:
    data = job.data if hasattr(job, "data") else job["data"]
    async with get_session_factory()() as session:
        task = await session.get(ProcessingTask, data["task_id"])
        if task is None:
            return
        await process_embed(session, task)
