"""单元测试：有效期硬规则（不覆盖 / 30 天临期阈值）（T033）。"""
from datetime import date

from app.models.matching import QualificationItem
from app.services.matching import validity_check


def _item(valid_until: date | None) -> QualificationItem:
    return QualificationItem(
        project_id="p", document_id="d", name="某资质证书",
        valid_until=valid_until, evidence_excerpt="证据", evidence_page=1,
    )


def test_expired_before_deadline():
    item = _item(date(2026, 8, 1))
    assert validity_check(item, date(2026, 9, 1), 30) == "expired"


def test_expiring_within_threshold():
    # 距截止 20 天 < 30 天阈值 → 临期
    item = _item(date(2026, 9, 21))
    assert validity_check(item, date(2026, 9, 1), 30) == "expiring"


def test_valid_beyond_threshold():
    item = _item(date(2027, 1, 1))
    assert validity_check(item, date(2026, 9, 1), 30) is None


def test_boundary_exactly_threshold():
    # 恰好 30 天：不视为临期（< 30 才触发）
    item = _item(date(2026, 10, 1))
    assert validity_check(item, date(2026, 9, 1), 30) is None


def test_long_term_valid():
    assert validity_check(_item(None), date(2026, 9, 1), 30) is None
