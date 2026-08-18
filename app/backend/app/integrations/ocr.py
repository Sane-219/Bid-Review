"""OCR / 文档解析适配器（research R-02：Unstructured 原生 + PaddleOCR 扫描）。

重依赖惰性导入，保证核心模块可在无重依赖环境导入与测试（测试以 monkeypatch 覆盖）。
PaddleOCR 缺失时：PDF 降级为文本层结果（空页标低置信转复核）；纯图像文件抛可操作错误。
"""
from dataclasses import dataclass
from pathlib import Path

from app.core.config import get_settings
from app.core.logging import get_logger

log = get_logger("ocr")

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".tiff"}


@dataclass
class PageResult:
    page_no: int
    text: str
    confidence: float


def _parse_pdf_pdfminer(path: Path) -> list[PageResult]:
    """pdfminer 直提兜底：与 unstructured fast 策略同引擎，但不依赖 NLTK 数据模型。"""
    from pdfminer.high_level import extract_pages
    from pdfminer.layout import LTTextContainer

    results: list[PageResult] = []
    for page_no, layout in enumerate(extract_pages(str(path)), start=1):
        parts = [
            el.get_text().strip()
            for el in layout
            if isinstance(el, LTTextContainer) and el.get_text().strip()
        ]
        results.append(PageResult(page_no=page_no, text="\n".join(parts), confidence=1.0))
    return results


def _parse_native(path: Path) -> list[PageResult]:
    """Unstructured.io 分区提取原生 PDF/Word 文本。

    strategy="fast" 走纯 pdfminer 文本提取，不依赖 poppler/torch 推理；
    扫描页（文本稀疏）由 parse_pages 转交 PaddleOCR。
    """
    from unstructured.partition.auto import partition

    elements = partition(filename=str(path), strategy="fast")
    if not elements and path.suffix.lower() == ".pdf":
        # 环境缺 NLTK 数据时 unstructured fast 静默返回空，回退 pdfminer 直提
        return _parse_pdf_pdfminer(path)
    pages: dict[int, list[str]] = {}
    for el in elements:
        page = int(getattr(el, "metadata", None) and el.metadata.page_number or 1)
        pages.setdefault(page, []).append(str(el))
    results = [
        PageResult(page_no=no, text="\n".join(parts), confidence=1.0)
        for no, parts in sorted(pages.items())
    ]
    if path.suffix.lower() == ".pdf":
        # unstructured 会跳过无文本页（扫描页），按页号补空页保证扫描判定不漏页
        have = {r.page_no for r in results}
        results.extend(
            PageResult(page_no=no, text="", confidence=1.0)
            for no in range(1, _pdf_page_count(path) + 1)
            if no not in have
        )
        results.sort(key=lambda r: r.page_no)
    return results


def _pdf_page_count(path: Path) -> int:
    from pypdf import PdfReader

    return len(PdfReader(str(path)).pages)


def _parse_ocr(path: Path) -> list[PageResult]:
    """PaddleOCR 全本地识别扫描件；依赖缺失时抛可操作错误。"""
    try:
        from paddleocr import PaddleOCR
    except ImportError as exc:
        raise RuntimeError(
            "扫描页识别需要 PaddleOCR，请执行 pip install paddleocr paddlepaddle 后重试"
        ) from exc

    ocr = PaddleOCR(use_angle_cls=True, lang="ch", show_log=False)
    raw = ocr.ocr(str(path), cls=True)
    results: list[PageResult] = []
    for idx, page_lines in enumerate(raw or [], start=1):
        texts, confs = [], []
        for line in page_lines or []:
            texts.append(line[1][0])
            confs.append(float(line[1][1]))
        conf = sum(confs) / len(confs) if confs else 0.0
        results.append(PageResult(page_no=idx, text="\n".join(texts), confidence=conf))
    return results


def parse_pages(path: Path) -> list[PageResult]:
    ext = path.suffix.lower()
    threshold = get_settings().ocr_confidence_threshold
    if ext in IMAGE_EXTS:
        return _parse_ocr(path)
    native = _parse_native(path)
    # 无文本页视为扫描页，转 PaddleOCR（页脚等短文本页是正常页，不触发 OCR）
    sparse = [p for p in native if not p.text.strip()]
    if not sparse:
        return native
    try:
        ocr_pages = {p.page_no: p for p in _parse_ocr(path)}
    except RuntimeError as exc:
        # PaddleOCR 未安装时降级：保留文本层结果，空页标低置信由 worker 转复核
        log.warning("paddleocr 未安装，降级为文本层结果：%s", exc)
        return [
            p
            if p.text.strip()
            else PageResult(page_no=p.page_no, text="", confidence=0.0)
            for p in native
        ]
    merged: list[PageResult] = []
    for p in native:
        if not p.text.strip() and p.page_no in ocr_pages:
            merged.append(ocr_pages[p.page_no])
        else:
            merged.append(p)
    _ = threshold  # 置信度阈值在 worker 层用于 needs_review 判定
    return merged
