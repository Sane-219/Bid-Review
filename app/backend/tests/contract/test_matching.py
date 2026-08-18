"""契约测试：qualifications / match / checklist / conclusions PATCH（T034）。"""
from app.core.db import get_session_factory
from app.models.clause import ExtractedClause
from app.models.document import Document
from app.models.matching import MatchConclusion, QualificationItem, ReviewChecklist
from app.models.project import ReviewProject


async def _seed_matching() -> tuple[str, str, str]:
    """返回 (project_id, checklist_id, conclusion_id)。"""
    async with get_session_factory()() as session:
        project = ReviewProject(name="匹配契约")
        session.add(project)
        await session.commit()
        await session.refresh(project)
        doc = Document(
            project_id=project.id, kind="tender", file_name="t.pdf",
            mime="application/pdf", size_bytes=1, sha256="b" * 64,
        )
        session.add(doc)
        await session.commit()
        await session.refresh(doc)
        clause = ExtractedClause(
            project_id=project.id, document_id=doc.id, category="qualification",
            content="须具备一级资质", excerpt="须具备一级资质。", page_no=1, source="rules",
        )
        qual = QualificationItem(
            project_id=project.id, document_id=doc.id, name="一级资质证书",
            evidence_excerpt="我公司持有一级资质证书。", evidence_page=1,
        )
        session.add_all([clause, qual])
        await session.commit()
        await session.refresh(clause)
        await session.refresh(qual)
        checklist = ReviewChecklist(project_id=project.id, version=1)
        session.add(checklist)
        await session.flush()
        conclusion = MatchConclusion(
            checklist_id=checklist.id, project_id=project.id, clause_id=clause.id,
            qualification_id=qual.id, result="satisfied", reason="覆盖",
            requirement_excerpt="须具备一级资质。",
            evidence_excerpt="我公司持有一级资质证书。",
        )
        session.add(conclusion)
        await session.commit()
        await session.refresh(checklist)
        await session.refresh(conclusion)
        return project.id, checklist.id, conclusion.id


async def test_list_qualifications(client, engine):
    pid, _, _ = await _seed_matching()
    resp = await client.get(f"/api/v1/projects/{pid}/qualifications")
    assert resp.status_code == 200
    assert len(resp.json()) == 1


async def test_match_trigger_enqueues(client, memory_queue):
    pid, _, _ = await _seed_matching()
    resp = await client.post(f"/api/v1/projects/{pid}/match")
    assert resp.status_code == 202
    assert memory_queue.jobs.get("match")


async def test_checklist_bundle_and_since_version(client, engine):
    pid, _, _ = await _seed_matching()
    resp = await client.get(f"/api/v1/projects/{pid}/checklist")
    assert resp.status_code == 200
    bundle = resp.json()
    assert bundle["checklist"]["version"] == 1
    assert bundle["conclusions"][0]["result"] == "satisfied"

    resp = await client.get(
        f"/api/v1/projects/{pid}/checklist", params={"since_version": 1}
    )
    assert resp.json() is None  # 无新版本 → 空体（离线增量同步语义）


async def test_override_conclusion(client, engine):
    pid, _, cid = await _seed_matching()
    resp = await client.patch(f"/api/v1/conclusions/{cid}", json={"result": "at_risk"})
    assert resp.status_code == 200
    assert resp.json()["human_override"] == "at_risk"
    assert resp.json()["needs_human_review"] is False

    resp = await client.patch(f"/api/v1/conclusions/{cid}", json={"result": "bogus"})
    assert resp.status_code == 422
