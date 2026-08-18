"""ReportIR：报告中间表示，Word/PDF/XLSX 同源渲染的唯一内容源（T048，research R-07）。"""
from dataclasses import dataclass, field
from datetime import date

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.clause import ExtractedClause
from app.models.matching import MatchConclusion, ReviewChecklist
from app.models.project import ReviewProject

RESULT_LABEL = {"satisfied": "满足", "missing": "缺失", "at_risk": "存在风险"}
CATEGORY_LABEL = {
    "qualification": "资格条件",
    "scoring": "评分标准",
    "disqualification": "废标条款",
    "timeline": "时间节点",
}


@dataclass
class IRSection:
    title: str
    paragraphs: list[str] = field(default_factory=list)
    table: list[list[str]] | None = None  # 首行为表头


@dataclass
class ReportIR:
    title: str
    project_name: str
    generated_date: str
    checklist_version: int
    degraded: bool
    summary_counts: dict[str, int]
    sections: list[IRSection] = field(default_factory=list)

    def flat_text(self) -> str:
        """归一化全文（用于双格式一致性校验，T047/VS-5）。"""
        lines = [self.title, self.project_name, self.generated_date]
        for section in self.sections:
            lines.append(section.title)
            lines.extend(section.paragraphs)
            for row in section.table or []:
                lines.append("|".join(row))
        return "\n".join(lines)


async def build_ir(session: AsyncSession, project_id: str) -> ReportIR:
    project = await session.get(ReviewProject, project_id)
    checklist_result = await session.execute(
        select(ReviewChecklist)
        .where(ReviewChecklist.project_id == project_id)
        .order_by(ReviewChecklist.version.desc())
    )
    checklist = checklist_result.scalars().first()

    ir = ReportIR(
        title="招投标文件智能审查报告",
        project_name=project.name if project else project_id,
        generated_date=date.today().isoformat(),
        checklist_version=checklist.version if checklist else 0,
        degraded=bool(checklist.degraded) if checklist else False,
        summary_counts={"satisfied": 0, "missing": 0, "at_risk": 0},
    )
    if checklist is None:
        ir.sections.append(IRSection("审查清单", ["尚未生成审查清单，请先执行匹配。"]))
        return ir

    conclusions = list(
        (
            await session.execute(
                select(MatchConclusion).where(MatchConclusion.checklist_id == checklist.id)
            )
        ).scalars().all()
    )
    for c in conclusions:
        ir.summary_counts[c.result] = ir.summary_counts.get(c.result, 0) + 1

    ir.sections.append(
        IRSection(
            "一、审查概要",
            [
                f"清单版本：{checklist.version}；"
                f"满足 {ir.summary_counts['satisfied']} 项，"
                f"缺失 {ir.summary_counts['missing']} 项，"
                f"存在风险 {ir.summary_counts['at_risk']} 项。"
            ]
            + ([f"降级说明：{checklist.degraded_note}"] if checklist.degraded_note else []),
        )
    )

    table = [["要求", "结论", "理由", "要求证据", "资质证据"]]
    for c in conclusions:
        effective = c.human_override or c.result
        table.append(
            [
                c.requirement_excerpt[:100],
                RESULT_LABEL.get(effective, effective),
                c.reason[:200],
                c.requirement_excerpt[:100],
                (c.evidence_excerpt or "—")[:100],
            ]
        )
    ir.sections.append(IRSection("二、逐项审查清单", [], table=table))

    for category, label in CATEGORY_LABEL.items():
        clauses = list(
            (
                await session.execute(
                    select(ExtractedClause).where(
                        ExtractedClause.project_id == project_id,
                        ExtractedClause.category == category,
                    )
                )
            ).scalars().all()
        )
        ir.sections.append(
            IRSection(
                f"三、关键条款摘录 - {label}",
                [f"[P{c.page_no}] {c.excerpt}" for c in clauses] or ["（未提取到该类条款）"],
            )
        )
    return ir
