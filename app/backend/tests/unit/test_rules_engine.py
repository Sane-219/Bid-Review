"""单元测试：规则引擎四类模式与证据跨度（T026）。"""
from app.services.rules_engine import scan_page, scan_pages

SAMPLE_PAGES = [
    (
        1,
        "招标公告。投标人须具备市政公用工程施工总承包一级资质。"
        "评分标准：技术标占 60 分，商务标占 40 分。",
    ),
    (
        2,
        "有下列情形之一的，作废标处理：未按要求密封的。"
        "投标截止时间为 2026 年 9 月 1 日 9 时 30 分。",
    ),
]


def test_qualification_pattern():
    hits = scan_page("qualification", 1, SAMPLE_PAGES[0][1])
    assert hits and all(h.category == "qualification" for h in hits)
    assert any("资质" in h.excerpt for h in hits)


def test_scoring_pattern():
    hits = scan_page("scoring", 1, SAMPLE_PAGES[0][1])
    assert any("评分标准" in h.excerpt or "技术标" in h.excerpt for h in hits)


def test_disqualification_pattern():
    hits = scan_page("disqualification", 2, SAMPLE_PAGES[1][1])
    assert any("废标" in h.excerpt for h in hits)


def test_timeline_pattern_with_date():
    hits = scan_page("timeline", 2, SAMPLE_PAGES[1][1])
    assert hits
    deadline = next(h for h in hits if "截止" in h.excerpt)
    assert "2026" in deadline.content  # 日期并入 content


def test_evidence_span_always_present():
    for candidate in scan_pages(SAMPLE_PAGES):
        assert candidate.excerpt.strip()
        assert candidate.page_no in (1, 2)


def test_no_cross_page_leakage():
    hits = scan_page("qualification", 9, "今天天气不错。")
    assert hits == []
