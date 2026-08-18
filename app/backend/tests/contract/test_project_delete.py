"""契约测试：项目删除级联清理（DELETE /projects/{id}）。"""
from pathlib import Path

from sqlalchemy import select

from app.core.db import get_session_factory
from app.integrations import lancedb
from app.models.clause import ExtractedClause
from app.models.document import Document, DocumentPage
from app.models.matching import MatchConclusion, QualificationItem, ReviewChecklist
from app.models.report import ReviewReport
from app.models.task import ProcessingTask


async def _seed_children(project_id: str, storage: Path) -> None:
    """每张子表插一行 + 磁盘文件 + 向量行，验证级联清理全覆盖。"""
    proj_dir = storage / project_id
    proj_dir.mkdir(parents=True, exist_ok=True)
    (proj_dir / "deadbeef0000.pdf").write_bytes(b"%PDF-1.4 fake")

    lancedb.set_db(None)  # 重连到本测试的临时 lancedb_dir
    lancedb.add_chunks(
        "tender_chunks",
        [
            {
                "chunk_id": "c1",
                "document_id": "d1",
                "project_id": project_id,
                "kind": "tender",
                "parent_id": "p1",
                "text": "chunk",
                "vector": [0.1, 0.2],
            }
        ],
    )

    async with get_session_factory()() as session:
        doc = Document(
            project_id=project_id,
            kind="tender",
            file_name="t.pdf",
            mime="application/pdf",
            size_bytes=13,
            sha256="1" * 64,
            local_path=str(proj_dir / "deadbeef0000.pdf"),
        )
        session.add(doc)
        await session.flush()
        session.add(DocumentPage(document_id=doc.id, page_no=1, text="页文本"))
        clause = ExtractedClause(
            project_id=project_id,
            document_id=doc.id,
            category="qualification",
            content="资质要求",
            excerpt="证据摘录",
            page_no=1,
        )
        session.add(clause)
        session.add(
            QualificationItem(
                project_id=project_id,
                document_id=doc.id,
                name="资质证书",
                evidence_excerpt="证据",
                evidence_page=1,
            )
        )
        checklist = ReviewChecklist(project_id=project_id)
        session.add(checklist)
        session.add(ProcessingTask(project_id=project_id, type="ocr"))
        session.add(ReviewReport(project_id=project_id, format="docx"))
        await session.flush()
        session.add(
            MatchConclusion(
                checklist_id=checklist.id,
                project_id=project_id,
                clause_id=clause.id,
                result="missing",
                reason="无",
                requirement_excerpt="要求",
            )
        )
        await session.commit()


async def _count(model) -> int:
    async with get_session_factory()() as session:
        return len((await session.execute(select(model.id))).scalars().all())


async def test_delete_project_cascades(client, tmp_storage):
    pid = (await client.post("/api/v1/projects", json={"name": "del-me"})).json()["id"]
    await _seed_children(pid, Path(tmp_storage) / "storage")

    r = await client.delete(f"/api/v1/projects/{pid}")
    assert r.status_code == 204

    assert (await client.get(f"/api/v1/projects/{pid}")).status_code == 404
    for model in (
        Document,
        DocumentPage,
        ExtractedClause,
        QualificationItem,
        ReviewChecklist,
        MatchConclusion,
        ProcessingTask,
        ReviewReport,
    ):
        assert await _count(model) == 0, model.__name__

    # 磁盘与向量库同步清理
    assert not ((Path(tmp_storage) / "storage" / pid).exists())
    lancedb.set_db(None)
    assert lancedb.get_db().open_table("tender_chunks").count_rows() == 0


async def test_delete_missing_project_404(client):
    r = await client.delete("/api/v1/projects/nope")
    assert r.status_code == 404
