"""ReviewProject 实体（data-model.md）。"""
import uuid
from datetime import datetime

from sqlalchemy import DateTime, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


def new_id() -> str:
    return str(uuid.uuid4())


class ReviewProject(Base):
    __tablename__ = "review_projects"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    bid_deadline: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="draft")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )

    VALID_TRANSITIONS = {
        "draft": {"reviewing", "archived"},
        "reviewing": {"completed", "archived"},
        "completed": {"archived"},
        "archived": set(),
    }

    def transition(self, target: str) -> None:
        if target not in self.VALID_TRANSITIONS.get(self.status, set()):
            raise ValueError(f"illegal project transition {self.status} -> {target}")
        self.status = target
