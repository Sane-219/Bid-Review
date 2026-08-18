"""ProcessingTask 实体（data-model.md，状态机与断点续跑）。"""
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.models.project import new_id

TASK_TYPES = {"ingest", "ocr", "extract", "embed", "match", "export"}


class ProcessingTask(Base):
    __tablename__ = "processing_tasks"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    project_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("review_projects.id"), nullable=False, index=True
    )
    document_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    type: Mapped[str] = mapped_column(String(20), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="queued")
    progress: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    checkpoint: Mapped[str | None] = mapped_column(Text, nullable=True)  # JSON
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )

    def mark_running(self) -> None:
        self.status = "running"

    def mark_succeeded(self) -> None:
        self.status = "succeeded"
        self.progress = 100

    def mark_failed(self, error: str) -> None:
        self.status = "failed"
        self.last_error = error

    def retry(self, max_attempts: int) -> None:
        if self.attempts + 1 > max_attempts:
            raise ValueError("retry limit exceeded")
        self.attempts += 1
        self.status = "queued"
        self.last_error = None
