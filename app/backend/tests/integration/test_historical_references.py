"""集成测试：历史检索与引用排序（T053，VS-6）。

以伪嵌入模型 + 伪 LanceDB 验证：
- missing 结论可检索到历史片段并按 score 降序返回
- satisfied 结论拒绝引用（422）
"""

from app.core.db import get_session_factory
from app.integrations import embeddings as emb_module
from app.integrations import lancedb as lance_module
from app.models.clause import ExtractedClause
from app.models.document import Document
from app.models.matching import MatchConclusion, ReviewChecklist
from app.models.project import ReviewProject


class FakeModel:
    def encode(self, texts, normalize_embeddings=True):
        return [[0.1] * 8 for _ in texts]


class FakeTable:
    def __init__(self, rows):
        self.rows = rows

    def search(self, vector):
        return self

    def limit(self, n):
        self.n = n
        return self

    def where(self, cond):
        return self

    def to_list(self):
        return sorted(self.rows, key=lambda r: r["_distance"])[: getattr(self, "n", 5)]


class FakeDB:
    def __init__(self):
        self.tables = {
            "historical_chunks": FakeTable(
                [
                    {"chunk_id": "c1", "document_id": "d1", "parent_id": "p1",
                     "text": "历史标书：具备一级资质业绩证明。", "_distance": 0.2},
                    {"chunk_id": "c2", "document_id": "d1", "parent_id": "p2",
                     "text": "历史标书：项目经理资格证书。", "_distance": 0.5},
                ]
            )
        }

    def table_names(self):
        return list(self.tables)

    def open_table(self, name):
        return self.tables[name]


async def _seed_conclusion(result: str) -> str:
    async with get_session_factory()() as session:
        project = ReviewProject(name="引用测试")
        session.add(project)
        await session.commit()
        await session.refresh(project)
        doc = Document(
            project_id=project.id, kind="historical", file_name="h.pdf",
            mime="application/pdf", size_bytes=1, sha256="e" * 64,
        )
        session.add(doc)
        await session.commit()
        await session.refresh(doc)
        clause = ExtractedClause(
            project_id=project.id, document_id=doc.id, category="qualification",
            content="须具备一级资质", excerpt="须具备一级资质。", page_no=1, source="rules",
        )
        session.add(clause)
        await session.commit()
        await session.refresh(clause)
        checklist = ReviewChecklist(project_id=project.id, version=1)
        session.add(checklist)
        await session.flush()
        conclusion = MatchConclusion(
            checklist_id=checklist.id, project_id=project.id, clause_id=clause.id,
            result=result, reason="测试", requirement_excerpt="须具备一级资质。",
        )
        session.add(conclusion)
        await session.commit()
        await session.refresh(conclusion)
        return conclusion.id


async def test_missing_conclusion_gets_sorted_references(
    client, engine, monkeypatch
):
    emb_module.set_model(FakeModel())
    lance_module.set_db(FakeDB())
    try:
        cid = await _seed_conclusion("missing")
        resp = await client.get(f"/api/v1/conclusions/{cid}/references")
        assert resp.status_code == 200
        body = resp.json()
        assert body["suggestion"]
        refs = body["references"]
        assert len(refs) == 2
        assert refs[0]["chunk_id"] == "c1"
        assert refs[0]["score"] >= refs[1]["score"]
    finally:
        emb_module.set_model(None)
        lance_module.set_db(None)


async def test_satisfied_conclusion_rejected(client, engine):
    cid = await _seed_conclusion("satisfied")
    resp = await client.get(f"/api/v1/conclusions/{cid}/references")
    assert resp.status_code == 422


async def test_missing_table_degrades_to_empty(client, engine):
    """历史向量表未创建（未入库历史标书）时返回空引用而非 500。"""

    class EmptyDB:
        def table_names(self):
            return []

        def open_table(self, name):
            raise ValueError(f"Table {name} was not found")

    emb_module.set_model(FakeModel())
    lance_module.set_db(EmptyDB())
    try:
        cid = await _seed_conclusion("missing")
        resp = await client.get(f"/api/v1/conclusions/{cid}/references")
        assert resp.status_code == 200
        body = resp.json()
        assert body["references"] == []
        assert body["suggestion"]
    finally:
        emb_module.set_model(None)
        lance_module.set_db(None)
