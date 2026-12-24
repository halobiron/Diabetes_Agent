"""What an LLM prompt may present as the patient's own answers.

Optional model inputs the patient did not give (`defaulted_fields`) still carry a placeholder
in the prepared patient. Those values are not facts about the patient:
an LLM shown `phys_activity: 1` writes "the patient exercises regularly". Prompts therefore
get the supplied inputs only, plus an explicit list of what is unknown.
"""

import re

from models.risk_model import RiskModel
from models.symptoms import SYMPTOM_FIELDS
from tools.vietnamese import ESCALATION_LABELS, feature_label

# Bookkeeping keys that describe the request rather than the patient.
INTERNAL_KEYS = (
    "defaulted_fields",
    "skipped_fields",
    "optional_field_count",
    "patient_id",
    "unanswered_fields",
    "screening_mode",
)


def supplied_inputs(patient):
    """The patient dict without auto-filled values and bookkeeping keys."""
    hidden = {RiskModel.FEATURE_KEYS[feature] for feature in patient.get("defaulted_fields", [])}
    return {
        key: value
        for key, value in patient.items()
        if key not in hidden and key not in INTERNAL_KEYS
    }


def unknown_inputs(patient):
    """Vietnamese labels of the inputs the patient did not give."""
    missing = dict.fromkeys(
        [*patient.get("defaulted_fields", []), *patient.get("unanswered_fields", [])]
    )
    return [feature_label(feature) for feature in missing]


def supplied_features(feature_explanation):
    """The feature explanation without the auto-filled inputs."""
    explanation = dict(feature_explanation or {})
    explanation["features"] = [f for f in explanation.get("features", []) if not f.get("defaulted")]
    return explanation


def unknown_inputs_instruction(patient):
    """Prompt text that forbids stating anything about the inputs the patient did not give."""
    unknown = unknown_inputs(patient)
    if not unknown:
        return "Người dùng đã trả lời đủ các mục tùy chọn."
    if patient.get("screening_mode") == "symptoms":
        return (
            "Người dùng CHƯA trả lời các mục sau, không được suy diễn có hoặc không có: "
            + ", ".join(unknown)
            + ". Các mục này không được dùng để chấm mô hình triệu chứng."
        )
    return (
        "Người dùng CHƯA trả lời các mục sau; ước tính được lấy trung bình trên các câu trả lời có thể có: "
        + ", ".join(unknown)
        + ". Không được nói bệnh nhân có hay không có các mục này, cũng không được khen hay"
        " nhắc thói quen của họ về các mục này; nếu cần, chỉ gợi ý người dùng bổ sung thông tin."
    )


# Habits the survey model can score as "lowering risk"; never present them to a patient that way.
HARMFUL_HABITS = ("Smoker", "HvyAlcoholConsump")

STYLE_RULES = (
    "Viết hoàn toàn bằng tiếng Việt. Không dùng tên biến hay từ tiếng Anh (ví dụ GenHlth, HighBP,"
    " routine followup), không dùng LaTeX, không nêu điểm số đóng góp của từng yếu tố. Không nói"
    " hút thuốc hay uống rượu làm giảm nguy cơ. Không viết câu miễn trừ trách nhiệm, không liệt kê"
    " các mục người dùng chưa trả lời (giao diện đã hiển thị)."
)


def misleading(feature):
    """True for a harmful habit the model happens to count as protective."""
    return feature["feature"] in HARMFUL_HABITS and feature.get("impact", 0) < 0


def driver_label(item):
    name = item["feature"]
    label = feature_label(name)
    if name in SYMPTOM_FIELDS and item.get("value") == 0:
        return f"không có triệu chứng {label.lower()}"
    return label


def driver_summary(feature_explanation, limit=3):
    """The main supplied drivers in Vietnamese, without numbers or raw feature names."""
    raising, lowering = [], []
    for item in supplied_features(feature_explanation)["features"]:
        if misleading(item) or not item.get("impact"):
            continue
        (raising if item["impact"] > 0 else lowering).append(driver_label(item))
    groups = {"Làm tăng ước tính": raising, "Làm giảm ước tính": lowering}
    parts = [f"{title}: {', '.join(names[:limit])}" for title, names in groups.items() if names]
    return ". ".join(parts) or "Không có yếu tố nổi bật."


def escalation_label(safety):
    level = (safety or {}).get("escalation", "routine_followup")
    return ESCALATION_LABELS.get(level, level)


def safety_summary(safety):
    alerts = " ".join((safety or {}).get("alerts", [])) or "không có"
    return f"Mức xử trí: {escalation_label(safety)}. Cảnh báo: {alerts}"


def urgent_action(safety):
    """The escalation sentence written by code, so no model can soften or inflate it."""
    if (safety or {}).get("escalation", "routine_followup") == "routine_followup":
        return None
    return f"{escalation_label(safety)}: {' '.join(safety.get('alerts', [])[:1])}".strip()


def plain_action(text, kind="advice"):
    """One item of the to-do list. `effect` is only for measures with a published reduction."""
    return {"id": None, "kind": kind, "text": text, "detail": None, "effect": None}


HABIT_ADVICE = {
    "Smoker": "Bỏ thuốc lá; hỏi bác sĩ về hỗ trợ cai thuốc.",
    "HvyAlcoholConsump": "Giảm rượu bia; hỏi bác sĩ nếu thấy khó tự giảm.",
}


def habit_actions(patient, covered=()):
    """Advice that must appear whenever the patient reported the habit, unless `covered`."""
    answered = supplied_inputs(patient)
    return [
        advice
        for feature, advice in HABIT_ADVICE.items()
        if feature not in covered and answered.get(RiskModel.FEATURE_KEYS[feature]) in (1, True)
    ]


BLOOD_TEST = "xét nghiệm đường huyết"
CLASSIC_SYMPTOMS = ("polyuria", "polydipsia", "sudden_weight_loss")


def is_symptom_assessment(patient):
    return patient.get("screening_mode") == "symptoms"


def symptom_actions(patient, risk):
    """Symptoms call for a blood test, not for reading anything into the score."""
    if not is_symptom_assessment(patient):
        return []
    if risk == "Low" and not any(patient.get(name) == 1 for name in CLASSIC_SYMPTOMS):
        return []
    return [
        "Sớm đi xét nghiệm đường huyết (glucose lúc đói hoặc HbA1c); triệu chứng chưa đủ để kết luận."
    ]


def fixed_actions(patient, risk, safety, measures=()):
    """Every action not written by an LLM, most important first, each topic once."""
    urgent = urgent_action(safety)
    tests = [] if BLOOD_TEST in (urgent or "") else symptom_actions(patient, risk)
    covered = {feature for item in measures for feature in item["factors"]}
    return [
        *([plain_action(urgent, "safety")] if urgent else []),
        *map(plain_action, tests),
        *(
            {**plain_action(item["action"], "measure"), "id": item["id"], "effect": item["effect"]}
            for item in measures
        ),
        *map(plain_action, habit_actions(patient, covered)),
    ]


# Topics of the code-written actions, to recognise an LLM bullet that says the same again.
VISIT_TOPIC = r"\b115\b|đo lại|đi khám|khám (?:bác sĩ )?(?:ngay|sớm|khẩn)|sớm (?:đi )?khám"
TEST_TOPIC = r"xét nghiệm|HbA1c"
HABIT_TOPICS = {"smoker": r"thuốc lá|hút thuốc|cai thuốc", "heavy_alcohol_consump": r"rượu|bia\b"}


def without_repeats(items, patient, safety, risk):
    """Drop the LLM bullets on a topic that a code-written action already covers."""
    answered = supplied_inputs(patient)
    topics = [topic for key, topic in HABIT_TOPICS.items() if answered.get(key) in (1, True)]
    if urgent_action(safety):
        topics.append(VISIT_TOPIC)
    if symptom_actions(patient, risk) or BLOOD_TEST in (urgent_action(safety) or ""):
        topics.append(TEST_TOPIC)
    return [item for item in items if not any(re.search(t, item, re.IGNORECASE) for t in topics)]


def plain_symbols(text):
    """Markdown here has no math rendering."""
    text = re.sub(r"\$\s*\\geq?\s*\$", "≥", text)
    return re.sub(r"\$\s*\\leq?\s*\$", "≤", text)


def bullet_lines(text):
    """Only the list items; anything around the list is not an action."""
    items = re.findall(r"^[ \t]*(?:[-*•]|\d+[.)])[ \t]+(.+)$", plain_symbols(text), re.MULTILINE)
    items = [item.strip() for item in items if not item.rstrip(" *").endswith(":")]
    if not items:
        raise ValueError("LLM không trả về danh sách việc cần làm.")
    return items
