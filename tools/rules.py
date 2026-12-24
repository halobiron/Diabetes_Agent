"""Rule set for safety alerts and escalation.

Each rule has a code, a priority, a condition, an effect and a basis. Rules run in two
phases: *base* rules look at the patient's measurements, the model prediction and data
quality; *conflict* rules then look at how those results disagree with each other (and with
the retrieved evidence) and say how the disagreement is resolved.

Resolution policy, in order of precedence:
1. Measured blood pressure override the model prediction: a Low model risk never
   cancels a measured danger value, and the recommendation is written for `effective_risk`.
2. Escalation is the most severe level among fired rules; nothing lowers it, so missing
   guideline evidence or a reassuring prediction cannot downgrade an escalation.
3. A conflict never silently hides information: it is reported with its resolution.
"""

from dataclasses import dataclass, field
from typing import Callable, Optional

ESCALATION_LEVELS = ["routine_followup", "prompt_clinician_followup", "urgent_clinician_review"]
RISK_LEVELS = ["Low", "Medium", "High"]


@dataclass
class RuleContext:
    patient: dict
    risk: str
    evidence_status: Optional[str] = None
    confidence_label: Optional[str] = None
    fired: dict = field(default_factory=dict)  # code -> Rule, filled between the two phases
    escalation: str = ESCALATION_LEVELS[0]

    def fired_category(self, category):
        return [rule for rule in self.fired.values() if rule.category == category]


@dataclass(frozen=True)
class Rule:
    code: str
    name: str
    category: str  # measurement | low_measurement | prediction | conflict
    priority: int  # higher = more important; orders alerts
    condition: Callable[[RuleContext], bool]
    message: str
    basis: str
    escalation: Optional[str] = None  # level this rule requires, None = no change
    resolution: Optional[str] = None  # conflict rules: how the disagreement is settled

    def as_dict(self):
        item = {
            "code": self.code,
            "name": self.name,
            "category": self.category,
            "priority": self.priority,
            "escalation": self.escalation,
            "message": self.message,
            "basis": self.basis,
        }
        if self.resolution:
            item["resolution"] = self.resolution
        return item


def _bp_between(low, high):
    return lambda ctx: low <= ctx.patient["bp"] < high


BASE_RULES = [
    Rule(
        code="BP-180",
        name="Huyết áp tăng nghiêm trọng",
        category="measurement",
        priority=95,
        condition=_bp_between(180, float("inf")),
        message="Huyết áp tăng nghiêm trọng; cần khám khẩn trong ngày.",
        basis="Ngưỡng của dự án: huyết áp tâm thu >= 180 mmHg (khoảng cơn tăng huyết áp theo ACC/AHA).",
        escalation="urgent_clinician_review",
    ),
    Rule(
        code="BP-160",
        name="Huyết áp rất cao",
        category="measurement",
        priority=75,
        condition=_bp_between(160, 180),
        message="Phát hiện huyết áp rất cao; cần sớm khám bác sĩ.",
        basis="Ngưỡng của dự án: huyết áp tâm thu 160–179 mmHg (tăng huyết áp giai đoạn 2 trở lên theo ACC/AHA).",
        escalation="prompt_clinician_followup",
    ),
    # Low blood pressure raises the escalation but not the diabetes risk, so these rules use
    # their own category and leave `effective_risk` alone.
    Rule(
        code="BP-LOW-70",
        name="Huyết áp rất thấp",
        category="low_measurement",
        priority=96,
        condition=_bp_between(0, 70),
        message=(
            "Huyết áp tâm thu rất thấp; đo lại ngay. Nếu số đo đúng hoặc có choáng, ngất, lú lẫn,"
            " vã mồ hôi lạnh thì gọi cấp cứu 115."
        ),
        basis="Ngưỡng của dự án: huyết áp tâm thu < 70 mmHg.",
        escalation="urgent_clinician_review",
    ),
    Rule(
        code="BP-LOW-90",
        name="Huyết áp thấp",
        category="low_measurement",
        priority=70,
        condition=_bp_between(70, 90),
        message=(
            "Huyết áp tâm thu thấp; đo lại và sớm đi khám. Đi khám ngay nếu choáng, ngất hoặc mệt lả."
        ),
        basis="Ngưỡng của dự án: huyết áp tâm thu 70–89 mmHg.",
        escalation="prompt_clinician_followup",
    ),
    Rule(
        code="PRED-HIGH",
        name="Nguy cơ dự đoán cao",
        category="prediction",
        priority=60,
        condition=lambda ctx: ctx.risk == "High",
        message="Mô hình ước tính nguy cơ cao; nên sớm khám để được đánh giá và xét nghiệm đường huyết.",
        basis="Mức Cao theo ngưỡng của chính mô hình đang dùng.",
        escalation="prompt_clinician_followup",
    ),
]

CONFLICT_RULES = [
    Rule(
        code="CF-PRED-LOW-MEASURED-HIGH",
        name="Mô hình dự đoán thấp nhưng số đo nguy hiểm",
        category="conflict",
        priority=85,
        condition=lambda ctx: ctx.risk == "Low" and bool(ctx.fired_category("measurement")),
        message=(
            "Mô hình dự đoán nguy cơ thấp nhưng số đo nằm trong khoảng nguy hiểm; ưu tiên số đo thực tế hơn dự đoán."
        ),
        basis="Nguyên tắc: số đo lâm sàng thực tế được ưu tiên hơn dự đoán thống kê.",
        resolution="measurement_overrides_prediction",
    ),
    Rule(
        code="CF-PRED-HIGH-LOW-QUALITY",
        name="Nguy cơ mô hình cao trên dữ liệu chất lượng thấp",
        category="conflict",
        priority=40,
        condition=lambda ctx: ctx.risk == "High" and ctx.confidence_label == "Low",
        message=(
            "Nguy cơ cao từ mô hình dựa trên dữ liệu đầu vào chất lượng thấp; coi là kết quả tạm thời và xác nhận bằng số đo thực tế."
        ),
        basis="Nguyên tắc: dự đoán trên đầu vào thiếu hoặc không hợp lý chỉ có tính tạm thời.",
        resolution="prediction_kept_marked_provisional",
    ),
    Rule(
        code="CF-ESCALATION-NO-EVIDENCE",
        name="Chuyển bác sĩ khi thiếu bằng chứng hướng dẫn",
        category="conflict",
        priority=30,
        condition=lambda ctx: (
            ctx.evidence_status in ("none", "limited")
            and ESCALATION_LEVELS.index(ctx.escalation) > 0
        ),
        message=(
            "Hướng xử trí do các luật trên quyết định trong khi bằng chứng hướng dẫn còn thiếu hoặc hạn chế; không hạ mức chuyển bác sĩ vì thiếu bằng chứng."
        ),
        basis="Nguyên tắc: hướng xử trí an toàn không phụ thuộc kết quả truy xuất.",
        resolution="escalation_kept_evidence_limited",
    ),
]


def _max_level(levels, order):
    return max(levels, key=order.index, default=order[0])


def only_predicted(safety):
    """True when nothing but the model's own estimate asks for a visit: no measurement is in danger."""
    rules = [rule for rule in safety.get("rules", []) if rule.get("escalation")]
    return bool(rules) and all(rule["category"] == "prediction" for rule in rules)


def no_measured_danger(safety):
    """Prevention advice may show: it must not distract from a dangerous reading or a failed check."""
    return safety["escalation"] == "routine_followup" or only_predicted(safety)


def measurement_outcome(patient, risk):
    """Outcome of the measurement rules alone, for when the full safety check has failed.

    A dangerous blood pressure must stay as urgent as it was; the rest is unknown, so the
    escalation is never below a clinician visit.
    """
    rules = [r for r in BASE_RULES if r.category in ("measurement", "low_measurement")]
    outcome = RuleEngine(rules, []).evaluate(RuleContext(patient=patient, risk=risk))
    outcome["escalation"] = _max_level(
        [outcome["escalation"], "prompt_clinician_followup"], ESCALATION_LEVELS
    )
    return outcome


class RuleEngine:
    def __init__(self, base_rules=None, conflict_rules=None):
        self.base_rules = BASE_RULES if base_rules is None else base_rules
        self.conflict_rules = CONFLICT_RULES if conflict_rules is None else conflict_rules
        codes = [rule.code for rule in self.base_rules + self.conflict_rules]
        if len(codes) != len(set(codes)):
            raise ValueError("Rule codes must be unique.")

    def evaluate(self, ctx):
        for rule in self.base_rules:
            if rule.condition(ctx):
                ctx.fired[rule.code] = rule
        ctx.escalation = _max_level(
            [r.escalation for r in ctx.fired.values() if r.escalation], ESCALATION_LEVELS
        )

        conflicts = []
        for rule in self.conflict_rules:
            if rule.condition(ctx):
                ctx.fired[rule.code] = rule
                conflicts.append(rule)

        # Measurements that demand escalation override a lower model risk for the advice.
        effective_risk = ctx.risk
        if ctx.fired_category("measurement"):
            effective_risk = _max_level([ctx.risk, "High"], RISK_LEVELS)

        fired = sorted(ctx.fired.values(), key=lambda r: r.priority, reverse=True)
        return {
            "escalation": ctx.escalation,
            "effective_risk": effective_risk,
            "alerts": [rule.message for rule in fired],
            "rules": [rule.as_dict() for rule in fired if rule.category != "conflict"],
            "conflicts": [rule.as_dict() for rule in fired if rule.category == "conflict"],
        }
