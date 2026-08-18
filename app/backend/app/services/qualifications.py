"""资质库构建服务：从资质文档页抽取资质要素 + 有效期解析 + 证据落库（T036，FR-010）。"""
import re
from datetime import date

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.models.document import Document, DocumentPage
from app.models.matching import QualificationItem

log = get_logger("qualifications")

NAME_PATTERN = re.compile(
    r"(?:营业执照|资质证书|资格证书|安全生产许可证|认证证书|信用等级证书|"
    r"[\u4e00-\u9fa5]{2,20}(?:资质|证书|许可证|认证))"
)
UNTIL_PATTERN = re.compile(
    r"(?:有效期至|有效日期|截止日期|到期日)[:：\s]*"
    r"(\d{4})\s*[年\-/.]\s*(\d{1,2})\s*[月\-/.]\s*(\d{1,2})"
)
LONG_TERM_PATTERN = re.compile(r"长期(?:有效)?")


def parse_qualification_page(page_no: int, text: str) -> list[dict]:
    """规则抽取：名称 + 有效期 + 证据句（证据强制）。"""
    items: list[dict] = []
    sentences = [s.strip() for s in re.split(r"(?<=[。；;\n])", text) if s.strip()]
    for idx, sentence in enumerate(sentences):
        name_match = NAME_PATTERN.search(sentence)
        if not name_match:
            continue
        context = " ".join(sentences[max(0, idx - 1) : idx + 2])
        valid_until: date | None = None
        until_match = UNTIL_PATTERN.search(context)
        if until_match:
            y, m, d = (int(g) for g in until_match.groups())
            try:
                valid_until = date(y, m, d)
            except ValueError:
                valid_until = None
        elif LONG_TERM_PATTERN.search(context):
            valid_until = None  # 长期有效
        items.append(
            {
                "name": name_match.group(0),
                "valid_until": valid_until,
                "evidence_excerpt": sentence[:500],
                "evidence_page": page_no,
            }
        )
    return items


async def build_qualifications(session: AsyncSession, project_id: str) -> int:
    """解析项目内全部 qualification 文档，重建资质库；返回要素数。"""
    docs = await session.execute(
        select(Document).where(
            Document.project_id == project_id, Document.kind == "qualification"
        )
    )
    count = 0
    for doc in docs.scalars().all():
        pages = await session.execute(
            select(DocumentPage)
            .where(DocumentPage.document_id == doc.id)
            .order_by(DocumentPage.page_no)
        )
        for page in pages.scalars().all():
            for item in parse_qualification_page(page.page_no, page.text):
                session.add(
                    QualificationItem(
                        project_id=project_id,
                        document_id=doc.id,
                        name=item["name"],
                        valid_until=item["valid_until"],
                        evidence_excerpt=item["evidence_excerpt"],
                        evidence_page=item["evidence_page"],
                    )
                )
                count += 1
    await session.commit()
    log.info("qualifications built project=%s items=%d", project_id, count)
    return count
