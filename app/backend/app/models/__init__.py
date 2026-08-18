"""ORM 模型注册入口：导入全部模型以便 Base.metadata 收集（create_all/Alembic）。"""
from app.models.audit import AuditLog
from app.models.clause import ExtractedClause
from app.models.document import Document, DocumentPage
from app.models.matching import MatchConclusion, QualificationItem, ReviewChecklist
from app.models.project import ReviewProject
from app.models.report import ReviewReport
from app.models.task import ProcessingTask

__all__ = [
    "AuditLog",
    "Document",
    "DocumentPage",
    "ExtractedClause",
    "MatchConclusion",
    "ProcessingTask",
    "QualificationItem",
    "ReviewChecklist",
    "ReviewProject",
    "ReviewReport",
]
