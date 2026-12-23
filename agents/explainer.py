from agents.llm_client import complete, llm_client
from agents.llm_context import (
    STYLE_RULES,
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
from tools.vietnamese import (
    EVIDENCE_LABELS,
    METHOD_LABELS,
    RISK_LABELS,
    feature_label,
)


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
        Giải thích đơn giản cho người dùng vì sao mô hình ra ước tính này, trong tối đa 2 đoạn
        ngắn (dưới 100 từ), không tiêu đề, không danh sách. Mức xử trí là
        "{escalation_label(safety)}": nếu nhắc đến thì dùng đúng cụm này, không nói nặng hay nhẹ
        hơn. Nếu luật an toàn nâng mức so với mô hình, nói rõ vì sao. Chỉ dùng lịch sử để mô tả
        số đo thay đổi, không kết luận bệnh tiến triển hay cải thiện.
        Never compare probabilities across model versions.
        {STYLE_RULES}
        """

        try:
            text = plain_symbols(complete(self.client, self.model_name, prompt)).strip()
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
        if features:
            driver_text = self._driver_text(feature_explanation)
        else:
            driver_text = self._threshold_text(patient_data)
        memory_text = describe_memory(memory_context)

        return (
            f"Mô hình ước tính nguy cơ {self._estimate(patient_data, prob, risk)} với BMI tính được là {bmi:.1f}. "
            f"{driver_text}"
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
        method_key = feature_explanation.get("method", "model")
        method = METHOD_LABELS.get(method_key, method_key)
        features = [
            f
            for f in feature_explanation["features"]
            if not f.get("defaulted") and not misleading(f)
        ]
        raising = [f["feature"] for f in features if f["direction"] == "raises risk"][:3]
        lowering = [f["feature"] for f in features if f["direction"] == "lowers risk"][:2]
        parts = []
        if raising:
            parts.append(f"tăng nguy cơ: {', '.join(map(feature_label, raising))}")
        if lowering:
            parts.append(f"giảm nguy cơ: {', '.join(map(feature_label, lowering))}")
        if not parts:
            return f"Giải thích bằng {method} không tìm thấy đầu vào có tác động đáng kể. "
        return f"Giải thích bằng {method} cho thấy {'; '.join(parts)}. "

    def _threshold_text(self, patient_data):
        """Used only when no model explanation is available: plain range checks, not model output."""
        notable = []
        if patient_data["age"] >= 55:
            notable.append("tuổi cao")
        if patient_data["bmi"] >= 30:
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
