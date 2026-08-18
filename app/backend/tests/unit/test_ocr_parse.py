"""单测：OCR parse_pages 扫描判定与 PaddleOCR 降级（FR-003）。"""
from pathlib import Path

from app.integrations import ocr as ocr_module
from app.integrations.ocr import PageResult, parse_pages

PDF = Path("t.pdf")


def test_short_text_page_does_not_trigger_ocr(monkeypatch):
    """页脚/续页等短文本页是正常页，不得误判为扫描页触发 OCR。"""
    monkeypatch.setattr(
        ocr_module,
        "_parse_native",
        lambda path: [
            PageResult(page_no=1, text="第一章 招标公告" * 5, confidence=1.0),
            PageResult(page_no=2, text="共 22 页", confidence=1.0),
        ],
    )

    def should_not_call(path):
        raise AssertionError("短文本页不应触发 OCR")

    monkeypatch.setattr(ocr_module, "_parse_ocr", should_not_call)

    pages = parse_pages(PDF)
    assert len(pages) == 2
    assert all(p.confidence == 1.0 for p in pages)


def test_missing_paddleocr_degrades_to_native(monkeypatch):
    """PaddleOCR 未安装时任务不崩溃：空页标低置信转复核，文本页保留。"""
    monkeypatch.setattr(
        ocr_module,
        "_parse_native",
        lambda path: [
            PageResult(page_no=1, text="原生页文本", confidence=1.0),
            PageResult(page_no=2, text="", confidence=1.0),
        ],
    )

    def no_paddle(path):
        raise RuntimeError("扫描页识别需要 PaddleOCR")

    monkeypatch.setattr(ocr_module, "_parse_ocr", no_paddle)

    pages = parse_pages(PDF)
    assert len(pages) == 2
    assert pages[0].confidence == 1.0
    assert pages[1].confidence == 0.0  # 空页低置信 → worker 标 needs_review


def test_scan_page_merged_with_ocr_result(monkeypatch):
    """PaddleOCR 可用时，无文本页以 OCR 结果按页号替换。"""
    monkeypatch.setattr(
        ocr_module,
        "_parse_native",
        lambda path: [
            PageResult(page_no=1, text="原生页文本", confidence=1.0),
            PageResult(page_no=2, text="", confidence=1.0),
        ],
    )
    monkeypatch.setattr(
        ocr_module,
        "_parse_ocr",
        lambda path: [PageResult(page_no=2, text="扫描识别文本", confidence=0.9)],
    )

    pages = parse_pages(PDF)
    assert pages[1].text == "扫描识别文本"
    assert pages[1].confidence == 0.9
