"""docx/pdf/xlsx 三渲染器：同一 ReportIR，保证双格式内容同源（T049）。

PDF 中文支持：优先注册系统字体（Windows 宋体），缺失时回退 ReportLab 内置字体。
"""
from pathlib import Path

from app.services.report.ir import ReportIR


def _register_cjk_font() -> str:
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.cidfonts import UnicodeCIDFont

    candidates = [
        ("SimSun", r"C:\Windows\Fonts\simsun.ttc"),
        ("Microsoft YaHei", r"C:\Windows\Fonts\msyh.ttc"),
    ]
    for name, path in candidates:
        if Path(path).exists():
            try:
                from reportlab.pdfbase.ttfonts import TTFont

                pdfmetrics.registerFont(TTFont(name, path))
                return name
            except Exception:  # noqa: BLE001
                continue
    pdfmetrics.registerFont(UnicodeCIDFont("STSong-Light"))
    return "STSong-Light"


def render_docx(ir: ReportIR, target: Path) -> None:
    from docx import Document

    doc = Document()
    doc.add_heading(ir.title, level=0)
    doc.add_paragraph(f"项目：{ir.project_name}")
    doc.add_paragraph(f"生成日期：{ir.generated_date}（清单版本 v{ir.checklist_version}）")
    for section in ir.sections:
        doc.add_heading(section.title, level=1)
        for paragraph in section.paragraphs:
            doc.add_paragraph(paragraph)
        for row in section.table or []:
            doc.add_paragraph(" | ".join(row))
    doc.save(str(target))


def render_pdf(ir: ReportIR, target: Path) -> None:
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

    font = _register_cjk_font()
    styles = getSampleStyleSheet()
    body = ParagraphStyle("body", parent=styles["Normal"], fontName=font, fontSize=10)
    heading = ParagraphStyle("heading", parent=styles["Heading1"], fontName=font)

    doc = SimpleDocTemplate(str(target), pagesize=A4)
    story = [
        Paragraph(ir.title, heading),
        Paragraph(f"项目：{ir.project_name}", body),
        Paragraph(f"生成日期：{ir.generated_date}（清单版本 v{ir.checklist_version}）", body),
        Spacer(1, 8),
    ]
    for section in ir.sections:
        story.append(Paragraph(section.title, heading))
        story.extend(Paragraph(p, body) for p in section.paragraphs)
        for row in section.table or []:
            story.append(Paragraph(" | ".join(row), body))
        story.append(Spacer(1, 8))
    doc.build(story)


def render_xlsx(ir: ReportIR, target: Path) -> None:
    from openpyxl import Workbook

    wb = Workbook()
    ws = wb.active
    ws.title = "审查报告"
    ws.append([ir.title])
    ws.append([f"项目：{ir.project_name}"])
    ws.append([f"生成日期：{ir.generated_date}（清单版本 v{ir.checklist_version}）"])
    ws.append([])
    for section in ir.sections:
        ws.append([section.title])
        for paragraph in section.paragraphs:
            ws.append([paragraph])
        for row in section.table or []:
            ws.append(row)
        ws.append([])
    wb.save(str(target))


RENDERERS = {"docx": render_docx, "pdf": render_pdf, "xlsx": render_xlsx}


def render_report(ir: ReportIR, fmt: str, target: Path) -> bytes:
    """渲染到文件并返回字节（content_hash 由调用方计算）。"""
    RENDERERS[fmt](ir, target)
    return target.read_bytes()


def extract_pdf_text(path: Path) -> str:
    """读取 PDF 全文文本（用于双格式一致性测试）。"""
    from pypdf import PdfReader

    with open(path, "rb") as fh:
        reader = PdfReader(fh)
        return "\n".join((page.extract_text() or "") for page in reader.pages)
