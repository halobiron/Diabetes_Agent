from agents.llm_client import complete, llm_client
from agents.llm_context import (
    STYLE_RULES,
    bullet_lines,
    driver_summary,
    escalation_label,
    fixed_actions,
    habit_actions,
    safety_summary,
    supplied_inputs,
    symptom_actions,
    unknown_inputs_instruction,
    without_repeats,
)
from agents.retriever import evidence_status, excerpt, source_language_note
from memory.context import describe_memory
from tools.vietnamese import RISK_LABELS, feature_label


class RecommendationAgent:
    def __init__(self):
        self.client, self.model_name = llm_client()

    def recommend(
        self,
        patient_data,
        risk,
        retrieved_context=None,
        memory_context=None,
        safety=None,
        feature_explanation=None,
    ):
        if self.client is None:
            return self._fallback_recommendation(
                patient_data, risk, retrieved_context, memory_context, safety, feature_explanation
            )

        fixed = fixed_actions(patient_data, risk, safety)
        prompt = f"""
        Patient data (only what the patient supplied): {supplied_inputs(patient_data)}
        Inputs the patient did not supply: {unknown_inputs_instruction(patient_data)}
        Risk level for type 2 diabetes (đái tháo đường típ 2): {RISK_LABELS.get(risk, risk)}
        Numbered guideline evidence:
        {self._evidence_block(retrieved_context)}
        Same-patient assessment history (context only): {describe_memory(memory_context)}
        Safety assessment: {safety_summary(safety)}
        Main model drivers: {driver_summary(feature_explanation)}

        Trả về CHỈ một danh sách gạch đầu dòng "- " gồm 3 đến 4 việc người dùng nên làm,
        mỗi dòng một việc, tối đa 30 từ, không lồng cấp, không câu mở đầu, không tiêu đề,
        không mục lịch sử. Các việc sau đã được ghi sẵn, không nhắc lại chủ đề đó dù diễn đạt khác:
        {fixed or "không có"}
        Chỉ đưa lời khuyên phù hợp với người này; bỏ qua nội dung dành cho người đã mắc bệnh
        (khám đáy mắt, bàn chân, mục tiêu HbA1c, liều thuốc, làm chậm tiến triển bệnh) nếu họ chưa nói là đã mắc.
        Lời khuyên dựa trên tài liệu phải kèm số, ví dụ [1]; chỉ dùng các đoạn đánh số ở trên,
        không bịa nguồn. Không nới lỏng cảnh báo an toàn.
        Never compare probabilities across model versions.
        {STYLE_RULES}
        """

        try:
            answer = complete(self.client, self.model_name, prompt)
            actions = [*fixed, *without_repeats(bullet_lines(answer), patient_data, safety, risk)]
            text = "\n".join(f"- {action}" for action in actions)
            history = describe_memory(memory_context)
            if history:
                text += f"\n\nLịch sử đánh giá: {history}"
            return text + self._sources_note(retrieved_context)
        except Exception:
            fallback = self._fallback_recommendation(
                patient_data, risk, retrieved_context, memory_context, safety, feature_explanation
            )
            return f"{fallback} Không thể tạo khuyến nghị bằng LLM; đang dùng nội dung dự phòng."

    def _fallback_recommendation(
        self,
        patient_data,
        risk,
        retrieved_context=None,
        memory_context=None,
        safety=None,
        feature_explanation=None,
    ):
        if risk == "High":
            recommendation = "Nên sớm khám bác sĩ, đo lại các chỉ số và xét nghiệm; lập kế hoạch chăm sóc tập trung vào huyết áp, đường huyết, dinh dưỡng, vận động và tuân thủ dùng thuốc."
        elif risk == "Medium":
            recommendation = "Nên tiếp tục theo dõi, được hướng dẫn điều chỉnh lối sống và trao đổi với bác sĩ về diễn biến huyết áp, đường huyết."
        else:
            recommendation = "Nên chăm sóc dự phòng định kỳ, vận động phù hợp, ăn uống cân bằng và theo dõi sức khỏe thường xuyên."

        context_note = self._context_note(retrieved_context)
        memory_note = (
            f"\n\nLịch sử đánh giá: {describe_memory(memory_context)}" if memory_context else ""
        )
        drivers = self._drivers(feature_explanation)
        driver_note = (
            f" Chú ý các yếu tố chính làm tăng nguy cơ theo mô hình: {drivers}." if drivers else ""
        )

        actions = [*symptom_actions(patient_data, risk), *habit_actions(patient_data)]

        return (
            self._safety_note(safety)  # an urgent instruction never comes after routine advice
            + " ".join([recommendation, *actions])
            + driver_note
            + context_note
            + memory_note
            + self._sources_note(retrieved_context)
        )

    def _drivers(self, feature_explanation, limit=3):
        """Names of the features that raise risk the most, e.g. 'BMI, HighBP'."""
        features = (feature_explanation or {}).get("features", [])
        raising = [item["feature"] for item in features if item["impact"] > 0]
        return ", ".join(map(feature_label, raising[:limit]))

    def _context_note(self, retrieved_context):
        status = evidence_status(retrieved_context)
        if status == "none":
            return (
                " Chưa truy xuất được bằng chứng hướng dẫn đủ phù hợp; khuyến nghị này mang tính"
                " tổng quát và cần được bác sĩ xác nhận."
            )

        points = " ".join(
            f"{source_language_note(item)}{excerpt(item['text'], 260)} [{number}]"
            for number, item in enumerate(retrieved_context, 1)
        )
        note = f" Bằng chứng hướng dẫn: {points}"
        if status == "limited":
            note += " Bằng chứng hỗ trợ còn hạn chế; cần xác nhận với bác sĩ."
        return note

    def _evidence_block(self, retrieved_context):
        if not retrieved_context:
            return "(chưa truy xuất được bằng chứng)"
        return "\n".join(
            f"[{number}] {source_language_note(item)}{excerpt(item['text'], 700)}"
            f" ({item['source_title']}, {item.get('year')})"
            for number, item in enumerate(retrieved_context, 1)
        )

    def _sources_note(self, retrieved_context):
        if not retrieved_context:
            return ""
        lines = [
            f"[{number}] {item['source_title']}"
            + (f", {item['publisher']}" if item.get("publisher") else "")
            + (f" ({item['year']})" if item.get("year") else "")
            + (f" - {item['url']}" if item.get("url") else "")
            for number, item in enumerate(retrieved_context, 1)
        ]
        return "\n\nNguồn tham khảo:\n" + "\n".join(lines)

    def _safety_note(self, safety):
        if (safety or {}).get("escalation", "routine_followup") == "routine_followup":
            return ""
        alert_text = " ".join(safety["alerts"][:2])
        resolutions = "; ".join(c["message"] for c in safety.get("conflicts", []))
        conflict_text = f" Xử lý xung đột luật: {resolutions}." if resolutions else ""
        return f"Hướng xử trí theo luật an toàn: {escalation_label(safety)}. {alert_text}{conflict_text} "
