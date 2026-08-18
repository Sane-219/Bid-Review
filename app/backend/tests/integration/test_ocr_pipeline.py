"""集成测试：OCR 分流管线（原生页/扫描页/低置信标记）（T019）。

以 monkeypatch 替换 parse_pages，验证 worker 的分流结果落库语义：
- 原生页：confidence=1.0，无需复核
- 扫描页：confidence 由 OCR 给出
- 低置信页：needs_review=True 且文档计数正确
"""
from pathlib import Path

from app.core.db import get_session_factory
from app.integrations import ocr as ocr_module
from app.integrations.ocr import PageResult
from app.models.document import Document
from app.models.project import ReviewProject
from app.models.task import ProcessingTask
from app.workers.ocr_worker import handle_job

FAKE_PAGES = [
    PageResult(page_no=1, text="第一章 招标公告。", confidence=1.0),
    PageResult(page_no=2, text="扫描件识别文本。", confidence=0.92),
    PageResult(page_no=3, text="模糊页", confidence=0.31),
]


async def _seed_document(tmp_path: Path) -> tuple[str, str]:
    async with get_session_factory()() as session:
        project = ReviewProject(name="ocr 集成")
        session.add(project)
        await session.commit()
        await session.refresh(project)
        fake_file = tmp_path / "storage" / f"{project.id}" / "t.pdf"
        fake_file.parent.mkdir(parents=True, exist_ok=True)
        fake_file.write_bytes(b"%PDF-1.4 fake")
        doc = Document(
            project_id=project.id,
            kind="tender",
            file_name="t.pdf",
            mime="application/pdf",
            size_bytes=13,
            sha256="0" * 64,
            local_path=str(fake_file),
        )
        session.add(doc)
        await session.commit()
        await session.refresh(doc)
        task = ProcessingTask(project_id=project.id, document_id=doc.id, type="ocr")
        session.add(task)
        await session.commit()
        await session.refresh(task)
        return doc.id, task.id


async def test_pipeline_marks_low_confidence(tmp_path, monkeypatch, engine, memory_queue):
    monkeypatch.setattr(ocr_module, "_parse_native", lambda path: [])
    import app.workers.ocr_worker as worker_module

    monkeypatch.setattr(worker_module, "parse_pages", lambda path: FAKE_PAGES)

    doc_id, task_id = await _seed_document(tmp_path)
    await handle_job({"data": {"task_id": task_id, "document_id": doc_id}})

    async with get_session_factory()() as session:
        doc = await session.get(Document, doc_id)
        task = await session.get(ProcessingTask, task_id)
        assert doc.status == "parsed"
        assert doc.needs_review_pages == 1
        assert task.status == "succeeded"
        assert task.progress == 100
        from sqlalchemy import select

        from app.models.document import DocumentPage

        result = await session.execute(
            select(DocumentPage)
            .where(DocumentPage.document_id == doc_id)
            .order_by(DocumentPage.page_no)
        )
        pages = list(result.scalars().all())
        assert pages[0].confidence == 1.0 and not pages[0].needs_review
        assert pages[1].confidence == 0.92 and not pages[1].needs_review
        assert pages[2].needs_review and pages[2].confidence < 0.6


async def test_pipeline_failure_marks_failed(tmp_path, monkeypatch, engine, memory_queue):
    def boom(path):
        raise RuntimeError("ocr engine broken")

    import app.workers.ocr_worker as worker_module

    monkeypatch.setattr(worker_module, "parse_pages", boom)
    doc_id, task_id = await _seed_document(tmp_path)
    await handle_job({"data": {"task_id": task_id, "document_id": doc_id}})

    async with get_session_factory()() as session:
        doc = await session.get(Document, doc_id)
        task = await session.get(ProcessingTask, task_id)
        assert doc.status == "failed"
        assert task.status == "failed"
        assert "ocr engine broken" in (task.last_error or "")
