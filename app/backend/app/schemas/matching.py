"""匹配相关 Pydantic 契约。"""
from datetime import date, datetime

from pydantic import BaseModel


class QualificationOut(BaseModel):
    id: str
    project_id: str
    document_id: str
    name: str
    issuer: str | None
    valid_from: date | None
    valid_until: date | None
    evidence_excerpt: str
    evidence_page: int

    model_config = {"from_attributes": True}


class ChecklistOut(BaseModel):
    id: str
    project_id: str
    version: int
    degraded: bool
    degraded_note: str | None
    generated_at: datetime

    model_config = {"from_attributes": True}


class ConclusionOut(BaseModel):
    id: str
    checklist_id: str
    project_id: str
    clause_id: str
    qualification_id: str | None
    result: str
    reason: str
    requirement_excerpt: str
    evidence_excerpt: str | None
    needs_human_review: bool
    human_override: str | None

    model_config = {"from_attributes": True}


class ChecklistBundle(BaseModel):
    checklist: ChecklistOut
    conclusions: list[ConclusionOut]


class OverrideBody(BaseModel):
    result: str  # satisfied / missing / at_risk
