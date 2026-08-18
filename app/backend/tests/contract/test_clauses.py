"""契约测试：clauses 列表/详情/降级标识（T025）。"""
from app.core.db import get_session_factory
from app.models.clause import ExtractedClause
from app.models.document import Document
from app.models.project import ReviewProject


async def _seed_clause(source: str = "rules") -> tuple[str, str]:
    async with get_session_factory()() as session:
        project = ReviewProject(name="条款契约")
        session.add(project)
        await session.commit()
        await session.refresh(project)
        doc = Document(
            project_id=project.id, kind="tender", file_name="t.pdf",
            mime="application/pdf", size_bytes=1, sha256="a" * 64,
        )
        session.add(doc)
        await session.commit()
        await session.refresh(doc)
        clause = ExtractedClause(
            project_id=project.id, document_id=doc.id, category="qualification",
            content="投标人须具备市政公用工程施工总承包一级资质",
            excerpt="投标人须具备市政公用工程施工总承包一级资质。",
            page_no=3, source=source, confidence=0.8,
        )
        session.add(clause)
        await session.commit()
        await session.refresh(clause)
        return project.id, clause.id


async def test_list_clauses(client, engine):
    pid, cid = await _seed_clause()
    resp = await client.get(f"/api/v1/projects/{pid}/clauses")
    assert resp.status_code == 200
    items = resp.json()
    assert len(items) == 1
    assert items[0]["id"] == cid
    assert items[0]["excerpt"]
    assert items[0]["page_no"] == 3


async def test_filter_by_category(client, engine):
    pid, _ = await _seed_clause()
    resp = await client.get(f"/api/v1/projects/{pid}/clauses", params={"category": "scoring"})
    assert resp.status_code == 200 and resp.json() == []
    resp = await client.get(f"/api/v1/projects/{pid}/clauses", params={"category": "bogus"})
    assert resp.status_code == 404


async def test_clause_detail_source_flag(client, engine):
    pid, cid = await _seed_clause(source="rules")
    resp = await client.get(f"/api/v1/clauses/{cid}")
    assert resp.status_code == 200
    body = resp.json()
    assert body["source"] == "rules"  # 降级标识：rules 表示规则兜底产出


async def test_extract_trigger_enqueues(client, memory_queue):
    resp = await client.post("/api/v1/projects", json={"name": "提取触发"})
    pid = resp.json()["id"]
    resp = await client.post(f"/api/v1/projects/{pid}/extract")
    assert resp.status_code == 202
    assert resp.json()["status"] == "queued"
    assert memory_queue.jobs.get("extract")
