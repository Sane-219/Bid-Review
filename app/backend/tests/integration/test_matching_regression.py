"""匹配回归 harness（T042）：samples 标注集准确率门禁。

对每条标注用例运行确定性规则层（rule_match，不经网关），
统计三态结论与人工标注的一致率，低于门禁即失败。
"""
import json
from datetime import date
from pathlib import Path

from app.models.clause import ExtractedClause
from app.models.matching import QualificationItem
from app.services.matching import rule_match

ANNOTATIONS_PATH = (
    Path(__file__).resolve().parents[4] / "samples" / "annotations" / "matching_cases.json"
)
ACCURACY_GATE = 0.95


def _load_annotations() -> dict:
    data = json.loads(ANNOTATIONS_PATH.read_text(encoding="utf-8"))
    assert data["cases"], "标注集不能为空"
    return data


def test_annotations_shape():
    data = _load_annotations()
    for case in data["cases"]:
        assert case["expected"] in {"satisfied", "missing", "at_risk"}, case["id"]
        assert case["requirement"].strip(), case["id"]
        assert case["qualifications"], case["id"]


def test_matching_regression_gate():
    data = _load_annotations()
    deadline = date.fromisoformat(data["deadline"])
    expiry_days = data["expiry_days"]
    mismatches: list[dict] = []

    for case in data["cases"]:
        clause = ExtractedClause(
            project_id="regression", document_id="regression-doc",
            category="qualification", content=case["requirement"],
            excerpt=case["requirement"], page_no=1, source="rules",
        )
        quals = [
            QualificationItem(
                project_id="regression", document_id="regression-doc",
                name=q["name"], evidence_excerpt=q["evidence"], evidence_page=1,
                valid_until=date.fromisoformat(q["valid_until"])
                if q.get("valid_until") else None,
            )
            for q in case["qualifications"]
        ]
        decision = rule_match(clause, quals, deadline, expiry_days)
        if decision.result != case["expected"]:
            mismatches.append(
                {
                    "id": case["id"],
                    "expected": case["expected"],
                    "actual": decision.result,
                    "reason": decision.reason,
                }
            )

    accuracy = 1 - len(mismatches) / len(data["cases"])
    assert accuracy >= ACCURACY_GATE, (
        f"匹配回归门禁失败：准确率 {accuracy:.0%} < {ACCURACY_GATE:.0%}；偏差 {mismatches}"
    )
