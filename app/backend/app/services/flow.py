"""流程构建服务：timeline 条款 → nodes/edges + 截止提醒（T044，FR-015/FR-016）。"""
from dataclasses import dataclass, field
from datetime import date, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models.clause import ExtractedClause
from app.models.project import ReviewProject
from app.services.rules_engine import DATE_PATTERN


@dataclass
class FlowNode:
    id: str
    label: str
    date: str | None
    is_deadline: bool
    clause_id: str
    alert: bool = False
    alert_message: str | None = None


@dataclass
class FlowGraph:
    nodes: list[FlowNode] = field(default_factory=list)
    edges: list[dict] = field(default_factory=list)
    alert_days: int = 3


def _parse_date(text: str) -> date | None:
    for raw in DATE_PATTERN.findall(text):
        normalized = (
            raw.replace("年", "-").replace("月", "-").replace("日", "")
            .replace("/", "-").replace(".", "-").replace(" ", "")
        )
        try:
            return datetime.strptime(normalized, "%Y-%m-%d").date()
        except ValueError:
            continue
    return None


DEADLINE_HINTS = ("截止", "开标")


def build_flow(
    clauses: list[ExtractedClause],
    deadline: datetime | None,
    today: date | None = None,
) -> FlowGraph:
    """timeline 条款按日期排序生成链式图；截止节点高亮；临近节点 alert。"""
    settings = get_settings()
    graph = FlowGraph(alert_days=settings.flow_alert_days)
    today = today or date.today()
    entries: list[tuple[date | None, ExtractedClause]] = [
        (_parse_date(c.content) or _parse_date(c.excerpt), c) for c in clauses
    ]
    entries.sort(key=lambda item: (item[0] is None, item[0] or date.max))

    prev_id: str | None = None
    for idx, (node_date, clause) in enumerate(entries):
        is_deadline = any(h in clause.content for h in DEADLINE_HINTS) or (
            deadline is not None and node_date == deadline.date()
        )
        alert = False
        alert_message = None
        if node_date is not None:
            days_left = (node_date - today).days
            if 0 <= days_left <= settings.flow_alert_days:
                alert = True
                alert_message = f"距该节点仅剩 {days_left} 天"
            elif days_left < 0:
                alert = True
                alert_message = "该节点已过期"
        node = FlowNode(
            id=f"n{idx}",
            label=clause.content[:60],
            date=node_date.isoformat() if node_date else None,
            is_deadline=is_deadline,
            clause_id=clause.id,
            alert=alert,
            alert_message=alert_message,
        )
        graph.nodes.append(node)
        if prev_id is not None:
            graph.edges.append(
                {"id": f"e{prev_id}-{node.id}", "source": prev_id, "target": node.id}
            )
        prev_id = node.id
    return graph


async def get_project_flow(session: AsyncSession, project_id: str) -> FlowGraph:
    project = await session.get(ReviewProject, project_id)
    result = await session.execute(
        select(ExtractedClause).where(
            ExtractedClause.project_id == project_id,
            ExtractedClause.category == "timeline",
        )
    )
    clauses = list(result.scalars().all())
    return build_flow(clauses, project.bid_deadline if project else None)
