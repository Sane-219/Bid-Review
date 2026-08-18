"""SQLAlchemy 2.0 async 引擎与会话管理（宪法: SQLAlchemy 2.0 async）。"""
from collections.abc import AsyncIterator

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase

from app.core.config import get_settings


class Base(DeclarativeBase):
    pass


_engine: AsyncEngine | None = None
_factory: async_sessionmaker[AsyncSession] | None = None


def set_engine(engine: AsyncEngine) -> None:
    """注入引擎（生产初始化 / 测试覆盖）。"""
    global _engine, _factory
    _engine = engine
    _factory = async_sessionmaker(engine, expire_on_commit=False)


def get_engine() -> AsyncEngine:
    if _engine is None:
        set_engine(create_async_engine(get_settings().database_url, pool_pre_ping=True))
    assert _engine is not None
    return _engine


def get_session_factory() -> async_sessionmaker[AsyncSession]:
    if _factory is None:
        get_engine()
    assert _factory is not None
    return _factory


async def get_session() -> AsyncIterator[AsyncSession]:
    """FastAPI 依赖：产出请求级会话。"""
    async with get_session_factory()() as session:
        yield session
