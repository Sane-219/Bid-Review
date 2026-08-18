"""测试基座：sqlite+aiosqlite 覆盖引擎、内存队列后端、ASGI 客户端。"""
import os

os.environ.setdefault("BID_DATABASE_URL", "sqlite+aiosqlite:///:memory:")
os.environ.setdefault("BID_STORAGE_DIR", ".test_storage")
os.environ.setdefault("BID_LANCEDB_DIR", ".test_lancedb")

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import StaticPool

from app.core import db as db_module
from app.core import queue as queue_module
from app.core.config import get_settings
from app.core.queue import MemoryBackend


@pytest_asyncio.fixture
async def engine():
    # 内存 SQLite 需 StaticPool 共享单一连接，保证跨会话可见性
    eng = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    db_module.set_engine(eng)
    async with eng.begin() as conn:
        import app.models  # noqa: F401 - 确保全部模型注册

        await conn.run_sync(db_module.Base.metadata.create_all)
    yield eng
    await eng.dispose()


@pytest_asyncio.fixture
async def memory_queue():
    backend = MemoryBackend()
    queue_module.set_backend(backend)
    yield backend
    queue_module.set_backend(MemoryBackend())


@pytest_asyncio.fixture
async def client(engine, memory_queue):
    from app.core.db import get_session as real_get_session
    from app.core.db import get_session_factory
    from app.main import app

    async def override_session():
        async with get_session_factory()() as session:
            yield session

    app.dependency_overrides[real_get_session] = override_session
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()


@pytest.fixture(autouse=True)
def tmp_storage(tmp_path, monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "storage_dir", str(tmp_path / "storage"))
    monkeypatch.setattr(settings, "lancedb_dir", str(tmp_path / "lancedb"))
    return tmp_path
