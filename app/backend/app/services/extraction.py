"""提取服务：网关结构化提取 + 熔断降级规则兜底 + 证据非空校验（T029，FR-006/FR-007/FR-014）。"""
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.integrations.llm_gateway import GatewayUnavailable, LLMGatewayClient
from app.models.clause import CLAUSE_CATEGORIES, ExtractedClause
from app.models.document import DocumentPage
from app.services.rules_engine import ClauseCandidate, scan_pages

log = get_logger("extraction")

MAX_EXCERPT = 500


def _validate(items: list[dict]) -> list[ClauseCandidate]:
    """证据跨度强制（FR-008）：excerpt/page_no 缺失的条目直接丢弃。"""
    valid: list[ClauseCandidate] = []
    for item in items:
        category = item.get("category")
        excerpt = str(item.get("excerpt") or "").strip()
        content = str(item.get("content") or excerpt).strip()
        page_no = item.get("page_no")
        if category not in CLAUSE_CATEGORIES or not excerpt or not page_no:
            log.warning(
                "drop clause without evidence: %s",
                {k: item.get(k) for k in ("category", "page_no")},
            )
            continue
        valid.append(
            ClauseCandidate(
                category=category,
                content=content[:2000],
                excerpt=excerpt[:MAX_EXCERPT],
                page_no=int(page_no),
                confidence=float(item.get("confidence", 0.9)),
            )
        )
    return valid


async def extract_via_gateway(
    session: AsyncSession, client: LLMGatewayClient, project_id: str, document_id: str,
    pages: list[tuple[int, str]],
) -> list[ClauseCandidate]:
    payload = {
        "instruction": "extract bid clauses",
        "categories": sorted(CLAUSE_CATEGORIES),
        "pages": [{"page_no": no, "text": text[:8000]} for no, text in pages],
    }
    body = await client.call(
        session, task="extract", payload=payload, project_id=project_id,
        data_category="clause_extraction",
    )
    return _validate(body.get("clauses", []))


async def extract_for_document(
    session: AsyncSession, project_id: str, document_id: str
) -> dict:
    """对单个招标文件执行提取：LLM 优先，网关不可用时降级规则引擎。

    返回 {"source": "llm"|"rules", "count": int, "degraded": bool}
    """
    result = await session.execute(
        select(DocumentPage)
        .where(DocumentPage.document_id == document_id)
        .order_by(DocumentPage.page_no)
    )
    pages = [(p.page_no, p.text) for p in result.scalars().all()]
    if not pages:
        return {"source": "rules", "count": 0, "degraded": False}

    degraded = False
    candidates: list[ClauseCandidate] = []
    try:
        candidates = await extract_via_gateway(
            session, LLMGatewayClient(), project_id, document_id, pages
        )
        source = "llm"
        if not candidates:  # 网关返回空视为不可信，降级规则兜底
            raise GatewayUnavailable("empty gateway result")
    except GatewayUnavailable as exc:
        log.warning("gateway unavailable (%s), fallback to rules", exc)
        candidates = scan_pages(pages)
        source = "rules"
        degraded = True

    await session.execute(
        delete(ExtractedClause).where(
            ExtractedClause.project_id == project_id,
            ExtractedClause.document_id == document_id,
        )
    )
    for c in candidates:
        session.add(
            ExtractedClause(
                project_id=project_id,
                document_id=document_id,
                category=c.category,
                content=c.content,
                excerpt=c.excerpt,
                page_no=c.page_no,
                source=source,
                confidence=c.confidence,
            )
        )
    await session.commit()
    return {"source": source, "count": len(candidates), "degraded": degraded}
