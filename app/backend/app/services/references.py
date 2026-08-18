"""历史引用服务：为缺失/风险结论检索历史投标书相关片段（T056，US6）。"""
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import BusinessRuleError, NotFoundError
from app.integrations.embeddings import embed_query
from app.integrations.lancedb import search_chunks, table_exists
from app.models.matching import MatchConclusion

SUGGESTION_BY_RESULT = {
    "missing": "历史投标书中存在相关表述，可作为补齐该要求的参考材料",
    "at_risk": "历史投标书中存在相关表述，请核对是否可化解该风险",
}


async def find_references(
    session: AsyncSession, conclusion_id: str, limit: int = 5
) -> dict:
    conclusion = await session.get(MatchConclusion, conclusion_id)
    if conclusion is None:
        raise NotFoundError(f"conclusion {conclusion_id} not found")
    if conclusion.result not in {"missing", "at_risk"}:
        raise BusinessRuleError(
            "仅缺失/风险结论支持历史引用", hint="satisfied 结论无需历史参考"
        )
    if not table_exists("historical_chunks"):
        # 历史向量表未创建（未入库历史投标书）：降级为空引用，避免 500
        return {
            "conclusion_id": conclusion_id,
            "suggestion": SUGGESTION_BY_RESULT[conclusion.result],
            "references": [],
        }
    vector = embed_query(conclusion.requirement_excerpt)
    hits = search_chunks(
        "historical_chunks",
        vector,
        limit=limit,
        where=f"project_id = '{conclusion.project_id}'",
    )
    return {
        "conclusion_id": conclusion_id,
        "suggestion": SUGGESTION_BY_RESULT[conclusion.result],
        "references": [
            {
                "chunk_id": h["chunk_id"],
                "document_id": h["document_id"],
                "text": h["text"],
                "score": round(h["score"], 4),
            }
            for h in sorted(hits, key=lambda x: x["score"], reverse=True)
        ],
    }
