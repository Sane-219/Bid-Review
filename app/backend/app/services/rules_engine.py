"""规则引擎：四类条款模式库 + 证据跨度（T028，FR-006/FR-008/FR-014 降级兜底）。

模式库为中文招投标常见表述；命中即产出候选条款，excerpt 为命中句（证据强制非空）。
"""
import re
from dataclasses import dataclass

SENTENCE_SPLIT = re.compile(r"(?<=[。；;！!？?])")
DATE_PATTERN = re.compile(
    r"\d{4}\s*年\s*\d{1,2}\s*月\s*\d{1,2}\s*日"
    r"|\d{4}[-/年.]\d{1,2}[-/月.]\d{1,2}"
)

CATEGORY_PATTERNS: dict[str, list[re.Pattern[str]]] = {
    "qualification": [
        re.compile(r"(?:投标人|供应商|申请人).{0,12}(?:须|应|需|必须).{0,20}(?:资质|资格|许可证|认证)"),
        re.compile(r"(?:具备|持有|取得).{0,20}(?:资质|资格|证书|执照|许可)"),
        re.compile(r"(?:营业执照|资质证书|安全生产许可证|体系认证|信用等级)"),
        re.compile(r"(?:业绩要求|类似业绩|近\s*\d+\s*年.{0,8}(?:业绩|项目))"),
        re.compile(r"(?:项目经理|负责人).{0,16}(?:资格|证书|职称)"),
    ],
    "scoring": [
        re.compile(r"(?:评分标准|评标办法|评审标准|综合评分)"),
        re.compile(r"[（(]?\s*(?:满分|计|得)?\s*\d{1,3}(?:\.\d)?\s*分\s*[)）]?"),
        re.compile(r"(?:技术标|商务标|价格分|报价得分).{0,16}(?:分|权重|占)"),
        re.compile(r"(?:加分|扣分|得分|分值).{0,20}(?:条件|项|标准)?"),
    ],
    "disqualification": [
        re.compile(r"(?:废标|否决投标|投标无效|视为无效|不予受理)"),
        re.compile(r"(?:有下列.{0,8}情形.{0,12}(?:废标|无效|否决))"),
        re.compile(r"(?:未.{0,8}(?:密封|盖章|签字|缴纳保证金).{0,12}(?:废标|无效|否决))"),
        re.compile(r"(?:逾期送达|未按要求提交).{0,12}(?:拒收|无效|废标)?"),
    ],
    "timeline": [
        re.compile(r"(?:投标截止|投标文件递交.{0,6}截止|提交.{0,6}截止)"),
        re.compile(r"(?:开标时间|开标日期|评标时间)"),
        re.compile(r"(?:保证金.{0,10}(?:缴纳|提交|到账).{0,10}(?:截止|前))"),
        re.compile(r"(?:答疑|澄清|提问).{0,10}(?:截止|时间)"),
        re.compile(r"(?:投标有效期|保证金.{0,6}(?:天|日))"),
    ],
}


@dataclass
class ClauseCandidate:
    category: str
    content: str
    excerpt: str
    page_no: int
    confidence: float


def _sentences(text: str) -> list[str]:
    return [s.strip() for s in SENTENCE_SPLIT.split(text) if s.strip()]


def scan_page(category: str, page_no: int, text: str) -> list[ClauseCandidate]:
    """对单页文本运行某一类模式，返回候选条款（去重按句）。"""
    candidates: list[ClauseCandidate] = []
    seen: set[str] = set()
    for sentence in _sentences(text):
        for pattern in CATEGORY_PATTERNS[category]:
            if not pattern.search(sentence):
                continue
            content = sentence
            if category == "timeline":
                dates = DATE_PATTERN.findall(sentence)
                if dates:
                    content = f"{sentence}（关键日期：{'、'.join(dates)}）"
            key = content
            if key in seen:
                break
            seen.add(key)
            candidates.append(
                ClauseCandidate(
                    category=category,
                    content=content,
                    excerpt=sentence,
                    page_no=page_no,
                    confidence=0.7,
                )
            )
            break
    return candidates


def scan_pages(pages: list[tuple[int, str]]) -> list[ClauseCandidate]:
    """全量四类扫描：pages = [(page_no, text), ...]。"""
    results: list[ClauseCandidate] = []
    for category in CATEGORY_PATTERNS:
        for page_no, text in pages:
            results.extend(scan_page(category, page_no, text))
    return results
