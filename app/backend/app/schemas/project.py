"""审查项目 Pydantic 契约（contracts/rest-api.md）。"""
from datetime import datetime

from pydantic import BaseModel, Field


class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)


class ProjectAction(BaseModel):
    action: str = Field(pattern="^(archive|complete)$")


class ProjectOut(BaseModel):
    id: str
    name: str
    bid_deadline: datetime | None
    status: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
