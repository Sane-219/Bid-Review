"""匹配引擎：确定性规则层 + LLM 语义层（可降级）→ 三态结论（T037，FR-011/FR-012）。

判定优先级（确定性硬规则优先）：
1. 有效期硬规则：资质 valid_until < 投标截止 → missing；
   valid_until 距截止 < expiry_days(30) → at_risk（临期）。
2. 关键词覆盖：要求关键词被资质名称/证据覆盖 → satisfied。
3. 无覆盖 → missing。语义层仅用于消歧：当规则层不确定（覆盖度低但非零）时
   经网关复核；网关不可用 → 保持规则结果并标记 needs_human_review。
"""
import re
from dataclasses import dataclass
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.logging import get_logger
from app.integrations.llm_gateway import GatewayUnavailable, LLMGatewayClient
from app.models.clause import ExtractedClause
from app.models.matching import MatchConclusion, QualificationItem

log = get_logger("matching")

STOPWORDS = {
    "的", "了", "和", "与", "或", "及", "等", "须", "应", "需", "具备", "要求", "具有",
    "投标", "有效", "提供", "提交",
}
TOKEN_PATTERN = re.compile(r"[\u4e00-\u9fa5]{2,}|[A-Za-z0-9]{2,}")


@dataclass
class MatchDecision:
    result: str  # satisfied / missing / at_risk
    reason: str
    qualification: QualificationItem | None
    needs_human_review: bool = False


def extract_keywords(text: str) -> set[str]:
    """关键词抽取：英文/数字原样（小写），中文连续段做双字切分（bigram），过滤停用词。"""
    tokens: set[str] = set()
    for raw in TOKEN_PATTERN.findall(text):
        if re.fullmatch(r"[A-Za-z0-9]+", raw):
            tokens.add(raw.lower())
            continue
        for i in range(len(raw) - 1):
            gram = raw[i : i + 2]
            if gram not in STOPWORDS:
                tokens.add(gram)
    return tokens


def validity_check(item: QualificationItem, deadline: date, expiry_days: int) -> str | None:
    """有效期硬规则：返回 'expired' / 'expiring' / None（有效）。"""
    if item.valid_until is None:
        return None
    if item.valid_until < deadline:
        return "expired"
    if item.valid_until - deadline < timedelta(days=expiry_days):
        return "expiring"
    return None


def rule_match(
    clause: ExtractedClause, quals: list[QualificationItem], deadline: date | None, expiry_days: int
) -> MatchDecision:
    req_tokens = extract_keywords(clause.content)
    best: QualificationItem | None = None
    best_overlap = 0
    for item in quals:
        qual_text = f"{item.name} {item.evidence_excerpt}"
        overlap = len(req_tokens & extract_keywords(qual_text))
        if overlap > best_overlap:
            best, best_overlap = item, overlap
    if best is None or best_overlap == 0:
        return MatchDecision("missing", "未在资质库中找到覆盖该要求的资质要素", None)

    if deadline is not None:
        state = validity_check(best, deadline, expiry_days)
        if state == "expired":
            return MatchDecision(
                "missing",
                f"匹配资质「{best.name}」有效期 {best.valid_until} 早于投标截止，不满足要求",
                best,
            )
        if state == "expiring":
            return MatchDecision(
                "at_risk",
                f"匹配资质「{best.name}」将于 {best.valid_until} 到期，"
                f"距投标截止不足 {expiry_days} 天，存在临期风险",
                best,
            )

    coverage = best_overlap / max(len(req_tokens), 1)
    if coverage >= 0.3:
        return MatchDecision(
            "satisfied", f"资质「{best.name}」覆盖要求关键要素（覆盖度 {coverage:.0%}）", best
        )
    return MatchDecision(
        "at_risk",
        f"资质「{best.name}」与要求部分相关（覆盖度 {coverage:.0%}），建议人工复核",
        best,
        needs_human_review=True,
    )


async def semantic_review(
    session: AsyncSession,
    project_id: str,
    decision: MatchDecision,
    clause: ExtractedClause,
) -> MatchDecision:
    """语义层：仅对规则层不确定的结论经网关复核；不可用时保持并标记人工复核。"""
    if not decision.needs_human_review or decision.qualification is None:
        return decision
    try:
        body = await LLMGatewayClient().call(
            session,
            task="match_review",
            payload={
                "requirement": clause.content,
                "qualification": decision.qualification.name,
                "evidence": decision.qualification.evidence_excerpt,
            },
            project_id=project_id,
            data_category="match_review",
        )
        verdict = body.get("verdict")
        if verdict in {"satisfied", "missing", "at_risk"}:
            decision.result = verdict
            decision.reason = f"语义复核：{body.get('reason', decision.reason)}"
            decision.needs_human_review = verdict == "at_risk"
    except GatewayUnavailable as exc:
        log.warning("semantic review degraded: %s", exc)
        decision.reason += "（语义复核不可用，已降级为规则结果，请人工确认）"
    return decision


async def run_matching(session: AsyncSession, project_id: str, deadline: date | None) -> dict:
    """对项目全部 qualification 类条款生成结论；返回 {"degraded": bool, "count": int}。"""
    settings = get_settings()
    quals = list(
        (
            await session.execute(
                select(QualificationItem).where(QualificationItem.project_id == project_id)
            )
        ).scalars().all()
    )
    clauses = list(
        (
            await session.execute(
                select(ExtractedClause).where(
                    ExtractedClause.project_id == project_id,
                    ExtractedClause.category == "qualification",
                )
            )
        ).scalars().all()
    )
    degraded = False
    decisions: list[tuple[ExtractedClause, MatchDecision]] = []
    for clause in clauses:
        decision = rule_match(clause, quals, deadline, settings.qualification_expiry_days)
        decision = await semantic_review(session, project_id, decision, clause)
        degraded = degraded or decision.needs_human_review and "降级" in decision.reason
        decisions.append((clause, decision))
    return {"degraded": degraded, "decisions": decisions, "count": len(decisions)}


def build_conclusion(
    checklist_id: str, clause: ExtractedClause, decision: MatchDecision
) -> MatchConclusion:
    return MatchConclusion(
        checklist_id=checklist_id,
        project_id=clause.project_id,
        clause_id=clause.id,
        qualification_id=decision.qualification.id if decision.qualification else None,
        result=decision.result,
        reason=decision.reason,
        requirement_excerpt=clause.excerpt,
        evidence_excerpt=(
            decision.qualification.evidence_excerpt if decision.qualification else None
        ),
        needs_human_review=decision.needs_human_review,
    )
