"""契约测试：flow 节点/边/alert 语义（T043）。"""
from datetime import date, timedelta

from app.core.db import get_session_factory
from app.models.clause import ExtractedClause
from app.models.document import Document
from app.models.project import ReviewProject


async def _seed_timeline() -> str:
    today = date.today()
    near = (today + timedelta(days=2)).strftime("%Y 年 %m 月 %d 日")
    far = (today + timedelta(days=30)).strftime("%Y 年 %m 月 %d 日")
    async with get_session_factory()() as session:
        project = ReviewProject(name="流程契约")
        session.add(project)
        await session.commit()
        await session.refresh(project)
        doc = Document(
            project_id=project.id, kind="tender", file_name="t.pdf",
            mime="application/pdf", size_bytes=1, sha256="c" * 64,
        )
        session.add(doc)
        await session.commit()
        await session.refresh(doc)
        session.add_all([
            ExtractedClause(
                project_id=project.id, document_id=doc.id, category="timeline",
                content=f"投标截止时间为 {far}", excerpt=f"投标截止时间为 {far}。",
                page_no=1, source="rules",
            ),
            ExtractedClause(
                project_id=project.id, document_id=doc.id, category="timeline",
                content=f"答疑截止时间为 {near}", excerpt=f"答疑截止时间为 {near}。",
                page_no=1, source="rules",
            ),
        ])
        await session.commit()
        return project.id


async def test_flow_nodes_edges(client, engine):
    pid = await _seed_timeline()
    resp = await client.get(f"/api/v1/projects/{pid}/flow")
    assert resp.status_code == 200
    body = resp.json()
    assert len(body["nodes"]) == 2
    assert len(body["edges"]) == 1
    assert body["edges"][0]["source"] == body["nodes"][0]["id"]
    assert body["edges"][0]["target"] == body["nodes"][1]["id"]


async def test_deadline_highlight_and_alert(client, engine):
    pid = await _seed_timeline()
    resp = await client.get(f"/api/v1/projects/{pid}/flow")
    nodes = resp.json()["nodes"]
    deadline = next(n for n in nodes if "投标截止" in n["label"])
    qa = next(n for n in nodes if "答疑" in n["label"])
    assert deadline["is_deadline"] is True
    assert deadline["date"] is not None
    assert qa["alert"] is True and "仅剩" in qa["alert_message"]
    assert deadline["alert"] is False  # 30 天外不提醒


async def test_flow_empty_project(client):
    resp = await client.post("/api/v1/projects", json={"name": "空流程"})
    pid = resp.json()["id"]
    resp = await client.get(f"/api/v1/projects/{pid}/flow")
    assert resp.status_code == 200
    assert resp.json()["nodes"] == []


async def test_flow_project_not_found(client):
    resp = await client.get("/api/v1/projects/nope/flow")
    assert resp.status_code == 404
