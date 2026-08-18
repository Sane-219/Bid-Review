"""export worker：ReportIR 渲染 + checkpoint + content_hash（T050，FR-018~FR-020）。"""
import hashlib
import json
from pathlib import Path

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.db import get_session_factory
from app.core.logging import get_logger
from app.models.report import ReviewReport
from app.models.task import ProcessingTask
from app.services.report.ir import build_ir
from app.services.report.renderers import render_report

log = get_logger("export_worker")


async def process_export(session: AsyncSession, task: ProcessingTask) -> None:
    task.mark_running()
    await session.commit()

    checkpoint = json.loads(task.checkpoint or "{}")
    report_id = checkpoint.get("report_id")
    report = await session.get(ReviewReport, report_id or "")
    if report is None:
        # report_id 由 job data 注入 checkpoint；缺失时失败退出由重试接管
        task.mark_failed("report id missing in checkpoint")
        await session.commit()
        return

    if checkpoint.get("stage") == "rendered":
        report.status = "ready"
        task.mark_succeeded()
        await session.commit()
        return

    try:
        ir = await build_ir(session, task.project_id)
        task.progress = 40
        task.checkpoint = json.dumps({**checkpoint, "stage": "ir_built", "report_id": report.id})
        await session.commit()

        out_dir = Path(get_settings().storage_dir) / task.project_id / "reports"
        out_dir.mkdir(parents=True, exist_ok=True)
        target = out_dir / f"report_v{ir.checklist_version}_{report.id[:8]}.{report.format}"
        content = render_report(ir, report.format, target)

        report.file_path = str(target)
        report.content_hash = hashlib.sha256(content).hexdigest()
        report.status = "ready"
        task.progress = 100
        task.mark_succeeded()
        task.checkpoint = json.dumps({**checkpoint, "stage": "rendered", "report_id": report.id})
        await session.commit()
        log.info("report rendered %s -> %s", report.id, target)
    except Exception as exc:  # noqa: BLE001
        report.status = "failed"
        report.error_message = str(exc)[:2000]
        task.mark_failed(str(exc)[:2000])
        await session.commit()
        raise


async def handle_job(job) -> None:
    data = job.data if hasattr(job, "data") else job["data"]
    async with get_session_factory()() as session:
        task = await session.get(ProcessingTask, data["task_id"])
        if task is None:
            return
        if task.checkpoint is None and data.get("report_id"):
            task.checkpoint = json.dumps({"report_id": data["report_id"]})
            await session.commit()
        await process_export(session, task)
