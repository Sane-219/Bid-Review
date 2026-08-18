"""BullMQ worker 运行器：独立进程启动全部队列消费者（T010，research R-01）。

用法: python -m app.workers.run
"""
import asyncio

from app.core.config import get_settings
from app.core.logging import configure_logging, get_logger
from app.core.queue import start_workers
from app.workers.embed_worker import handle_job as embed_job
from app.workers.export_worker import handle_job as export_job
from app.workers.extract_worker import handle_job as extract_job
from app.workers.match_worker import handle_job as match_job
from app.workers.ocr_worker import handle_job as ocr_job

log = get_logger("workers.run")

PROCESSORS = {
    "ocr": ocr_job,
    "extract": extract_job,
    "match": match_job,
    "embed": embed_job,
    "export": export_job,
}


async def main() -> None:
    configure_logging()
    if get_settings().queue_backend == "memory":
        log.info("memory 队列模式：workers 已随 API 进程内运行，无需单独启动本进程")
        return
    workers = start_workers(PROCESSORS)
    log.info("workers running: %s (Ctrl+C to stop)", sorted(PROCESSORS))
    try:
        await asyncio.gather(*(w.when_ready() for w in workers))
    except (KeyboardInterrupt, asyncio.CancelledError):
        log.info("workers stopping")
    finally:
        for w in workers:
            await w.close()


if __name__ == "__main__":
    asyncio.run(main())
