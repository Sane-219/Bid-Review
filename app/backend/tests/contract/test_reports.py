"""报告导出契约测试：checkpoint report_id 回归 + 渲染 + 下载（US5）。"""
import json

from sqlalchemy import select

from app.core.db import get_session_factory
from app.models.task import ProcessingTask
from app.workers.export_worker import handle_job


async def test_export_pipeline_renders_and_downloads(client):
    pid = (await client.post("/api/v1/projects", json={"name": "report-reg"})).json()["id"]

    r = await client.post(f"/api/v1/projects/{pid}/reports", json={"format": "docx"})
    assert r.status_code == 202
    report_id = r.json()["id"]

    async with get_session_factory()() as session:
        task = (
            (
                await session.execute(
                    select(ProcessingTask).where(ProcessingTask.project_id == pid)
                )
            )
            .scalars()
            .one()
        )
        # 回归断言：checkpoint 的 report_id 不得为 null（SQLAlchemy default 在 flush 后才赋值）
        assert json.loads(task.checkpoint or "{}").get("report_id") == report_id
        task_id = task.id

    await handle_job({"data": {"task_id": task_id, "report_id": report_id}})

    g = (await client.get(f"/api/v1/reports/{report_id}")).json()
    assert g["status"] == "ready", g

    d = await client.get(f"/api/v1/reports/{report_id}/download")
    assert d.status_code == 200
    assert len(d.content) > 0
