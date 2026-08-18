"""集成测试：双格式归一化全文一致性（T047，VS-5）。

同一 ReportIR 渲染 docx 与 pdf，抽取全文归一化后逐行比对：
内容必须同源（标题/章节/表格行一致）。
"""
import re
from pathlib import Path

from app.core.db import get_session_factory
from app.models.clause import ExtractedClause
from app.models.document import Document
from app.models.matching import MatchConclusion, ReviewChecklist
from app.models.project import ReviewProject
from app.services.report.ir import build_ir
from app.services.report.renderers import extract_pdf_text, render_report


def _normalize(text: str) -> list[str]:
    lines = []
    for line in text.splitlines():
        cleaned = re.sub(r"\s+", "", line.strip())
        if cleaned:
            lines.append(cleaned)
    return lines


def _read_docx_text(path: Path) -> str:
    from docx import Document as DocxDocument

    doc = DocxDocument(str(path))
    parts = [p.text for p in doc.paragraphs]
    for table in doc.tables:
        for row in table.rows:
            parts.extend(cell.text for cell in row.cells)
    return "\n".join(parts)


async def _seed_project() -> str:
    async with get_session_factory()() as session:
        project = ReviewProject(name="一致性项目")
        session.add(project)
        await session.commit()
        await session.refresh(project)
        doc = Document(
            project_id=project.id, kind="tender", file_name="t.pdf",
            mime="application/pdf", size_bytes=1, sha256="d" * 64,
        )
        session.add(doc)
        await session.commit()
        await session.refresh(doc)
        clause = ExtractedClause(
            project_id=project.id, document_id=doc.id, category="qualification",
            content="须具备一级资质", excerpt="须具备一级资质。", page_no=1, source="rules",
        )
        session.add(clause)
        await session.commit()
        await session.refresh(clause)
        checklist = ReviewChecklist(project_id=project.id, version=1)
        session.add(checklist)
        await session.flush()
        session.add(
            MatchConclusion(
                checklist_id=checklist.id, project_id=project.id, clause_id=clause.id,
                result="missing", reason="未找到资质", requirement_excerpt="须具备一级资质。",
            )
        )
        await session.commit()
        return project.id


async def test_docx_pdf_content_consistency(tmp_path, engine):
    pid = await _seed_project()
    async with get_session_factory()() as session:
        ir = await build_ir(session, pid)

    docx_path = tmp_path / "r.docx"
    pdf_path = tmp_path / "r.pdf"
    render_report(ir, "docx", docx_path)
    render_report(ir, "pdf", pdf_path)

    docx_lines = _normalize(_read_docx_text(docx_path))
    pdf_lines = _normalize(extract_pdf_text(pdf_path))

    # 归一化全文一致：多重集合比对（PDF 表格行抽取顺序不保证，内容必须同源）
    assert sorted(docx_lines) == sorted(pdf_lines)
    # 关键内容在两种格式中均完整出现（标题/章节/条款摘录）
    for key_line in ("招投标文件智能审查报告", "二、逐项审查清单", "[P1]须具备一级资质。"):
        assert key_line in docx_lines
        assert key_line in pdf_lines
    # 表格行以 " | " 连接渲染，结论行须包含要求证据
    docx_text = "".join(docx_lines)
    assert "须具备一级资质。|缺失|" in docx_text
    assert ir.summary_counts["missing"] == 1
