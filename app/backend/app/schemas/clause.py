"""条款相关 Pydantic 契约。"""
from datetime import datetime

from pydantic import BaseModel


class ClauseOut(BaseModel):
    id: str
    project_id: str
    document_id: str
    category: str
    content: str
    excerpt: str
    page_no: int
    source: str
    confidence: float
    created_at: datetime

    model_config = {"from_attributes": True}


class ExtractTriggerOut(BaseModel):
    task_id: str
    status: str
