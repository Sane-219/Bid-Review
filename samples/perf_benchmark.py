"""性能基准（T061，SC-001）：记录轻量环境可实测的管线吞吐基线。

实测范围（无需重依赖）：
- 规则引擎：100 页文本四类扫描吞吐
- 匹配引擎：条款 × 资质库匹配吞吐
- 报告渲染：100 条结论的 docx/pdf/xlsx 渲染耗时

PaddleOCR/Unstructured 端到端时延需在安装重依赖后按同口径补测。
"""
import sys
import tempfile
import time
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app" / "backend"))

from app.models.clause import ExtractedClause  # noqa: E402
from app.models.matching import QualificationItem  # noqa: E402
from app.services.matching import rule_match  # noqa: E402
from app.services.report.ir import IRSection, ReportIR  # noqa: E402
from app.services.report.renderers import render_report  # noqa: E402
from app.services.rules_engine import scan_pages  # noqa: E402

PAGE_TEXT = (
    "招标公告。投标人须具备市政公用工程施工总承包一级资质。"
    "评分标准：技术标占 60 分，商务标占 40 分。"
    "有下列情形之一的，作废标处理：未按要求密封的。"
    "投标截止时间为 2026 年 9 月 10 日 9 时 30 分。"
)


def bench_rules_engine(pages: int = 100) -> float:
    page_list = [(i + 1, PAGE_TEXT) for i in range(pages)]
    start = time.perf_counter()
    candidates = scan_pages(page_list)
    elapsed = time.perf_counter() - start
    assert candidates, "规则引擎应产出候选条款"
    return elapsed


def bench_matching(clauses: int = 100, quals: int = 50) -> float:
    req = ExtractedClause(
        project_id="perf", document_id="perf-doc", category="qualification",
        content="投标人须具备市政公用工程施工总承包一级资质",
        excerpt="投标人须具备市政公用工程施工总承包一级资质", page_no=1, source="rules",
    )
    qual_pool = [
        QualificationItem(
            project_id="perf", document_id="perf-doc",
            name=f"资质证书 {i}（市政公用工程施工总承包）",
            evidence_excerpt=f"我公司持有证书 {i}，涵盖市政公用工程范围",
            evidence_page=1, valid_until=date(2027, 12, 31),
        )
        for i in range(quals)
    ]
    start = time.perf_counter()
    for _ in range(clauses):
        rule_match(req, qual_pool, date(2026, 9, 10), 30)
    return time.perf_counter() - start


def bench_report_render(conclusions: int = 100) -> dict[str, float]:
    table = [["要求", "结论", "理由", "要求证据", "资质证据"]]
    for i in range(conclusions):
        table.append(
            [f"要求条款 {i}：须具备相应资质", "满足", f"理由 {i}", f"证据 {i}", f"资质证据 {i}"]
        )
    ir = ReportIR(
        title="招投标文件智能审查报告",
        project_name="性能基准项目",
        generated_date=date.today().isoformat(),
        checklist_version=1,
        degraded=False,
        summary_counts={"satisfied": conclusions, "missing": 0, "at_risk": 0},
        sections=[
            IRSection("一、审查概要", [f"共 {conclusions} 条结论。"]),
            IRSection("二、逐项审查清单", [], table=table),
        ],
    )
    result: dict[str, float] = {}
    for fmt in ("docx", "pdf", "xlsx"):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / f"report.{fmt}"
            start = time.perf_counter()
            render_report(ir, fmt, target)
            result[fmt] = time.perf_counter() - start
    return result


def main() -> None:
    rules = bench_rules_engine()
    print(f"rules_engine  100 pages          : {rules * 1000:8.1f} ms")
    match = bench_matching()
    print(f"matching      100 clauses x 50   : {match * 1000:8.1f} ms")
    render = bench_report_render()
    for fmt, sec in render.items():
        print(f"render {fmt:<5} 100 conclusions      : {sec * 1000:8.1f} ms")


if __name__ == "__main__":
    main()
