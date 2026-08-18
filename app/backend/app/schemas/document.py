"""文档相关 Pydantic 契约。"""
from datetime import datetime

from pydantic import BaseModel


class DocumentOut(BaseModel):
    id: str
    project_id: str
    kind: str
    file_name: str
    mime: str
    size_bytes: int
    sha256: str
    status: str
    needs_review_pages: int
    error_message: str | None
    created_at: datetime

    model_config = {"from_attributes": True}


class PageOut(BaseModel):
    id: str
    page_no: int
    text: str
    confidence: float
    needs_review: bool


class UploadResponse(BaseModel):
    document_id: str
    task_id: str
