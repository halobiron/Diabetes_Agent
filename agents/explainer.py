import re

from agents.llm_client import complete, llm_client
from agents.llm_context import (
    STYLE_RULES,
    driver_label,
    driver_summary,
    escalation_label,
    is_symptom_assessment,
    misleading,
    plain_symbols,
    safety_summary,
    supplied_inputs,
    unknown_inputs_instruction,
    urgent_action,
)
from memory.context import describe_memory
from tools.patient_guidance import OVERWEIGHT_BMI
from tools.vietnamese import EVIDENCE_LABELS, RISK_LABELS


class ExplanationAgent:
    def __init__(self):
        self.client, self.model_name = llm_client()

    def explain(
        self,
        patient_data,
        prob,
        feature_explanation=None,
        memory_context=None,
        safety=None,
        evidence_status=None,
        risk=None,
    ):
        if self.client is None:
            return self._fallback_explanation(
                patient_data,
                prob,
                feature_explanation,
                memory_context,
                safety,
                evidence_status,
                risk,
            )

        prompt = f"""
        Patient data (only what the patient supplied): {supplied_inputs(patient_data)}
        Inputs the patient did not supply: {unknown_inputs_instruction(patient_data)}
        Estimated risk of type 2 diabetes (nguy cơ đái tháo đường típ 2): {self._estimate(patient_data, prob, risk)}
        Main model drivers: {driver_summary(feature_explanation)}
        Same-patient assessment history: {describe_memory(memory_context)}
        Safety assessment (rules applied to the measurements): {safety_summary(safety)}
        Guideline evidence status: {EVIDENCE_LABELS.get(evidence_status, "chưa rõ")}

        Mô hình chỉ ước tính nguy cơ đái tháo đường, không ước tính bệnh nào khác; gọi đúng tên đó.
        Viết một đoạn 2–3 câu ngắn, tối đa 45 từ, ngay dưới mức nguy cơ trên màn hình.
        Giải thích bằng lời dễ hiểu 1–3 yếu tố chính đã làm tăng hoặc giảm ước tính.
        Chỉ dùng các yếu tố trong Main model drivers và số liệu người dùng đã cung cấp.
        Không suy diễn nguyên nhân hay chẩn đoán. Không lặp mức nguy cơ, tỷ lệ, cảnh báo
        hoặc lời khuyên đã hiện riêng. Không tiêu đề, không danh sách.
        Nếu nhắc lịch sử, chỉ mô tả số đo thay đổi, không kết luận bệnh tiến triển hay cải thiện.
        Never compare probabilities across model versions.
        {STYLE_RULES}
        """

        try:
            text = " ".join(plain_symbols(complete(self.client, self.model_name, prompt)).split())
            # Keep the whole thought or use the model's drivers. Never clip a qualifier.
            if len(text.split()) > 45 or len(re.split(r"(?<=[.!?])\s+", text)) > 3:
                text = self._driver_text(feature_explanation or {})
            urgent = urgent_action(safety)
            return f"**{urgent}**\n\n{text}" if urgent else text
        except Exception:
            fallback = self._fallback_explanation(
                patient_data,
                prob,
                feature_explanation,
                memory_context,
                safety,
                evidence_status,
                risk,
            )
            return f"{fallback} Không thể tạo giải thích bằng LLM; đang dùng nội dung dự phòng."

    def _fallback_explanation(
        self,
        patient_data,
        prob,
        feature_explanation=None,
        memory_context=None,
        safety=None,
        evidence_status=None,
        risk=None,
    ):
        bmi = patient_data["bmi"]
        features = (feature_explanation or {}).get("features", [])
        if features or is_symptom_assessment(patient_data):
            driver_text = self._driver_text(feature_explanation or {})
        else:
            driver_text = self._threshold_text(patient_data)
        memory_text = describe_memory(memory_context)

        return (
            f"{driver_text.strip()}\n\n"
            f"Mô hình ước tính nguy cơ {self._estimate(patient_data, prob, risk)} với BMI tính được là {bmi:.1f}. "
            f"{self._defaults_text(patient_data)}{memory_text}"
            f"{self._safety_text(safety)}{self._evidence_text(evidence_status)}"
        )

    @staticmethod
    def _estimate(patient_data, prob, risk):
        """Symptom scores come from a mostly-sick sample, so only their level is reported."""
        if is_symptom_assessment(patient_data):
            return f"mức {RISK_LABELS.get(risk, 'chưa rõ').lower()} (không nêu phần trăm)"
        return f"{prob:.1%}"

    def _driver_text(self, feature_explanation):
        """Describe only what the model used; auto-filled inputs are not claimed as patient facts."""
        features = [
            f
            for f in feature_explanation.get("features", [])
            if not f.get("defaulted") and not misleading(f) and f["direction"] != "no effect"
        ][:3]
        parts = []
        for direction, verb in (("raises risk", "tăng"), ("lowers risk", "giảm")):
            names = [driver_label(f) for f in features if f["direction"] == direction]
            if names:
                factors = ", ".join(names)
                parts.append(f"{factors[0].upper()}{factors[1:]} làm {verb} mức nguy cơ ước tính.")
        return " ".join(parts) or "Mô hình chưa xác định được yếu tố nào ảnh hưởng rõ đến kết quả."

    def _threshold_text(self, patient_data):
        """Used only when no model explanation is available: plain range checks, not model output."""
        notable = []
        if patient_data["age"] >= 55:
            notable.append("tuổi cao")
        if patient_data["bmi"] >= OVERWEIGHT_BMI:
            notable.append("BMI cao")
        if patient_data["bp"] >= 140:
            notable.append("huyết áp cao")
        if not notable:
            return (
                "Chưa có giải thích từ mô hình; phần lớn số đo nằm trong khoảng nguy cơ thấp hơn. "
            )
        return f"Chưa có giải thích từ mô hình; các yếu tố đáng chú ý: {', '.join(notable)}. "

    def _defaults_text(self, patient_data):
        defaulted = patient_data.get("defaulted_fields", [])
        if not defaulted:
            return ""
        return f"Có {len(defaulted)} đầu vào tùy chọn chưa được cung cấp; ước tính được lấy trung bình trên các câu trả lời có thể có. "

    def _safety_text(self, safety):
        if not safety or not safety.get("alerts"):
            return ""
        text = f" Luật an toàn: {' '.join(safety['alerts'][:2])}"
        if safety.get("escalation", "routine_followup") != "routine_followup":
            text += f" Hướng xử trí: {escalation_label(safety)}."
        return text

    def _evidence_text(self, evidence_status):
        if evidence_status in ("none", "limited"):
            return f" Bằng chứng hướng dẫn cho hồ sơ này: {EVIDENCE_LABELS[evidence_status]}."
        return ""
