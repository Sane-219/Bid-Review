"""任务队列基础设施（宪法: BullMQ + Memurai）。

生产后端为 BullMQ（Redis 协议，Memurai 兼容）；测试可注入 MemoryBackend。
"""
import asyncio
from collections.abc import Awaitable, Callable
from typing import Any, Protocol
from urllib.parse import urlparse

from app.core.config import get_settings
from app.core.logging import get_logger

log = get_logger("queue")

Processor = Callable[[Any], Awaitable[None]]


class QueueBackend(Protocol):
    async def add(self, queue: str, job_id: str, data: dict, opts: dict | None = None) -> None: ...
    async def close(self) -> None: ...


class BullBackend:
    """BullMQ Python 客户端（research R-01）。"""

    def __init__(self) -> None:
        from bullmq import Queue

        parsed = urlparse(get_settings().redis_url)
        self._conn = {"host": parsed.hostname or "127.0.0.1", "port": parsed.port or 6379}
        self._Queue = Queue
        self._queues: dict[str, Any] = {}

    def _queue(self, name: str) -> Any:
        if name not in self._queues:
            self._queues[name] = self._Queue(name, {"connection": self._conn})
        return self._queues[name]

    async def add(self, queue: str, job_id: str, data: dict, opts: dict | None = None) -> None:
        merged = {"jobId": job_id, "attempts": get_settings().max_task_attempts, **(opts or {})}
        await self._queue(queue).add(queue, data, merged)

    async def close(self) -> None:
        for q in self._queues.values():
            await q.close()
        self._queues.clear()


class MemoryBackend:
    """测试用内存后端：记录任务并可手动 drain 执行。"""

    def __init__(self) -> None:
        self.jobs: dict[str, list[dict]] = {}
        self.processors: dict[str, Processor] = {}

    async def add(self, queue: str, job_id: str, data: dict, opts: dict | None = None) -> None:
        self.jobs.setdefault(queue, []).append({"id": job_id, "data": data})

    async def drain(self, queue: str) -> None:
        proc = self.processors.get(queue)
        for job in self.jobs.pop(queue, []):
            if proc is None:
                continue
            try:
                await proc(job)
            except Exception as exc:  # noqa: BLE001 - 作业失败隔离，避免拖垮轮询循环
                log.exception("memory job failed queue=%s job=%s: %s", queue, job.get("id"), exc)
                await self._mark_failed(job, exc)

    @staticmethod
    async def _mark_failed(job: dict, exc: Exception) -> None:
        task_id = (job.get("data") or {}).get("task_id")
        if not task_id:
            return
        from app.core.db import get_session_factory
        from app.models.task import ProcessingTask

        async with get_session_factory()() as session:
            task = await session.get(ProcessingTask, task_id)
            if task is not None and task.status == "running":
                task.mark_failed(str(exc)[:2000])
                await session.commit()

    async def close(self) -> None:
        self.jobs.clear()


_backend: QueueBackend | None = None


def set_backend(backend: QueueBackend) -> None:
    global _backend
    _backend = backend


def get_backend() -> QueueBackend:
    global _backend
    if _backend is None:
        _backend = (
            MemoryBackend() if get_settings().queue_backend == "memory" else BullBackend()
        )
    return _backend


async def add_job(queue: str, job_id: str, data: dict, opts: dict | None = None) -> None:
    log.info("enqueue %s job=%s", queue, job_id)
    await get_backend().add(queue, job_id, data, opts)


async def close_queues() -> None:
    if _backend is not None:
        await _backend.close()


def start_workers(processors: dict[str, Processor]) -> list[Any]:
    """以独立进程语义启动 BullMQ workers（workers/run.py 调用）。"""
    from bullmq import Worker

    parsed = urlparse(get_settings().redis_url)
    conn = {"host": parsed.hostname or "127.0.0.1", "port": parsed.port or 6379}
    workers = [
        Worker(name, proc, {"connection": conn, "concurrency": 1})
        for name, proc in processors.items()
    ]
    log.info("started %d workers: %s", len(workers), sorted(processors))
    return workers


async def _memory_worker_loop(backend: MemoryBackend, interval: float = 0.5) -> None:
    """开发模式：进程内轮询 drain 内存队列，替代独立 worker 进程。"""
    while True:
        for name in list(backend.processors):
            await backend.drain(name)
        await asyncio.sleep(interval)


def start_memory_workers(processors: dict[str, Processor]) -> asyncio.Task[None]:
    """memory 队列模式：在 API 进程内启动 workers（无需 Redis/Memurai）。"""
    backend = get_backend()
    if not isinstance(backend, MemoryBackend):
        raise RuntimeError("start_memory_workers 仅用于 BID_QUEUE_BACKEND=memory")
    backend.processors.update(processors)
    log.info("memory queue mode: %d workers in-process: %s", len(processors), sorted(processors))
    return asyncio.create_task(_memory_worker_loop(backend))
