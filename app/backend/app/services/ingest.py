"""入库校验服务：格式白名单、加密/损坏检测、sha256 重复策略（FR-002）。"""
import hashlib
import zipfile
from pathlib import Path

from fastapi import UploadFile
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import BusinessRuleError, ConflictError
from app.models.document import ALLOWED_EXTENSIONS, Document
from app.models.project import ReviewProject

MIME_BY_EXT = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".tiff": "image/tiff",
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _looks_encrypted_or_corrupt(ext: str, data: bytes) -> str | None:
    if ext == ".pdf" and not data.startswith(b"%PDF"):
        return "文件头与 PDF 格式不符，可能已损坏"
    if ext == ".png" and not data.startswith(b"\x89PNG"):
        return "文件头与 PNG 格式不符，可能已损坏"
    if ext == ".docx":
        try:
            with zipfile.ZipFile(__import__("io").BytesIO(data)) as zf:
                if zf.testzip() is not None:
                    return "docx 压缩包校验失败，可能已损坏"
        except zipfile.BadZipFile:
            return "docx 无法解压，可能已加密或损坏"
    if ext == ".pdf" and b"/Encrypt" in data[:2048]:
        return "PDF 已加密，请解密后重新上传"
    return None


async def save_upload(
    session: AsyncSession, project_id: str, kind: str, file: UploadFile
) -> Document:
    if kind not in {"tender", "qualification", "historical"}:
        raise BusinessRuleError(f"unsupported document kind: {kind}")
    project = await session.get(ReviewProject, project_id)
    if project is None:
        raise BusinessRuleError(f"project {project_id} not found")

    data = await file.read()
    if not data:
        raise BusinessRuleError("上传内容为空")
    name = file.filename or "unnamed"
    ext = Path(name).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise BusinessRuleError(
            f"不支持的格式 {ext}", hint="支持 png/jpg/tiff/pdf/docx"
        )
    problem = _looks_encrypted_or_corrupt(ext, data)
    if problem:
        raise BusinessRuleError(problem, )

    digest = _sha256(data)
    dup = await session.execute(
        select(Document).where(
            Document.project_id == project_id,
            Document.kind == kind,
            Document.sha256 == digest,
        )
    )
    if dup.scalars().first() is not None:
        raise ConflictError(
            "检测到重复文档", hint="同项目同类型已存在相同文件，请选择保留策略后重试"
        )

    settings = get_settings()
    target_dir = Path(settings.storage_dir) / project_id
    target_dir.mkdir(parents=True, exist_ok=True)
    target = target_dir / f"{digest[:12]}{ext}"
    target.write_bytes(data)

    doc = Document(
        project_id=project_id,
        kind=kind,
        file_name=name,
        mime=MIME_BY_EXT.get(ext, "application/octet-stream"),
        size_bytes=len(data),
        sha256=digest,
        local_path=str(target),
    )
    session.add(doc)
    await session.commit()
    await session.refresh(doc)
    return doc
