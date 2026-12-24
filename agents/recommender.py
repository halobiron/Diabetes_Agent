import re

from agents.llm_client import complete, llm_client
from agents.llm_context import (
    STYLE_RULES,
    bullet_lines,
    driver_summary,
    fixed_actions,
    plain_action,
    safety_summary,
    supplied_inputs,
    unknown_inputs_instruction,
    without_repeats,
)
from agents.retriever import evidence_status, excerpt, source_language_note
from memory.context import describe_memory
from tools.vietnamese import RISK_LABELS

GENERAL_ADVICE = {
    "High": "Sớm khám bác sĩ, đo lại các chỉ số và xét nghiệm; lập kế hoạch chăm sóc tập trung vào huyết áp, đường huyết, dinh dưỡng, vận động và tuân thủ dùng thuốc.",
    "Medium": "Tiếp tục theo dõi, điều chỉnh lối sống theo hướng dẫn và trao đổi với bác sĩ về diễn biến huyết áp, đường huyết.",
    "Low": "Chăm sóc dự phòng định kỳ, vận động phù hợp, ăn uống cân bằng và theo dõi sức khỏe thường xuyên.",
}
# "weight_loss: ..." says how to carry out one of the measures already on the list.
TAGGED = re.compile(r"[`*\[]*(\w+)[`*\]]*\s*:[*\s]*(.+)")
CITED = re.compile(r"\s*\[\d+(?:\s*,\s*\d+)*\]")
PERCENT = re.compile(r"\d+(?:[.,]\d+)?(?=\s*(?:%|percent))")
MAX_ADVICE = 4  # LLM bullets when the list has no measure yet


class RecommendationAgent:
    """Writes the single to-do list of an assessment.

    Safety instructions, mandatory advice and the measures picked from the knowledge graph are
    fixed. The LLM explains each measure or suggests actions when none fit.
    """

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
        measures=(),
    ):
        """Return `actions` (structured, for the interface) and the same advice as `text`."""
        fixed = fixed_actions(patient_data, risk, safety, measures)
        if self.client is None:
            return self._fallback(fixed, risk, retrieved_context, memory_context)

        evidence = self._evidence_block(retrieved_context)
        chosen = "\n".join(f"- {item['id']}: {item['action']}" for item in measures)
        already = "\n".join(f"- {a['text']}" for a in fixed if a["kind"] != "measure")
        if measures:
            task = f"""gồm đúng một dòng cho mỗi việc đã chọn bên dưới.
        Viết theo dạng "- mã: bước đầu tiên có thể làm ngay tuần này".
        Giữ nguyên mã, không thêm việc khác. Nói rõ làm gì, lúc nào hoặc bao nhiêu trong sinh hoạt
        hằng ngày của người Việt. Không viết lại tên việc, mục tiêu hay lợi ích của nó vì giao diện
        đã ghi sẵn. Không kèm số nguồn.
        Các việc đã chọn:
        {chosen}"""
        else:
            task = f"gồm 3 đến {MAX_ADVICE} việc người dùng nên làm, mỗi dòng một việc."
        prompt = f"""
        Patient data (only what the patient supplied): {supplied_inputs(patient_data)}
        Inputs the patient did not supply: {unknown_inputs_instruction(patient_data)}
        Risk level for type 2 diabetes (đái tháo đường típ 2): {RISK_LABELS.get(risk, risk)}
        Numbered guideline evidence:
        {evidence}
        Same-patient assessment history (context only): {describe_memory(memory_context)}
        Safety assessment: {safety_summary(safety)}
        Main model drivers: {driver_summary(feature_explanation)}

        Trả về CHỈ một danh sách gạch đầu dòng "- " {task}
        Mỗi dòng tối đa 30 từ, không lồng cấp, không câu mở đầu, không tiêu đề, không mục lịch sử.
        Các việc sau đã được ghi sẵn, không nhắc lại chủ đề đó dù diễn đạt khác:
        {already or "không có"}
        Chỉ đưa lời khuyên phù hợp với người này; bỏ qua nội dung dành cho người đã mắc bệnh
        (khám đáy mắt, bàn chân, mục tiêu HbA1c, liều thuốc, làm chậm tiến triển bệnh) nếu họ chưa nói là đã mắc.
        Chỉ ghi số, ví dụ [1], khi đoạn đó thật sự nói điều vừa viết; chỉ dùng các đoạn đánh số ở trên,
        không bịa nguồn, không tự nêu số phần trăm. Khi số đo cần đi khám, không khuyên vận động
        trước khi được bác sĩ đánh giá. Không nới lỏng cảnh báo an toàn.
        Never compare probabilities across model versions.
        {STYLE_RULES}
        """

        try:
            bullets = bullet_lines(complete(self.client, self.model_name, prompt))
        except Exception:
            advice = self._fallback(fixed, risk, retrieved_context, memory_context)
            note = "Không thể tạo khuyến nghị bằng LLM; đang dùng nội dung dự phòng."
            return {**advice, "text": f"{advice['text']}\n\n{note}"}

        # A percentage next to a published reduction must come from a source, not from the LLM.
        known = set(PERCENT.findall(f"{evidence} {chosen}"))
        bullets = [item for item in bullets if set(PERCENT.findall(item)) <= known]
        if measures:
            details = {}
            ids = {item["id"] for item in measures}
            for bullet in bullets:
                tagged = TAGGED.match(bullet)
                if tagged and tagged[1] in ids:
                    # The source shown belongs to the published reduction, not the LLM tip.
                    details.setdefault(tagged[1], CITED.sub("", tagged[2]))
            actions = [{**action, "detail": details.get(action["id"])} for action in fixed]
        else:
            extra = without_repeats(bullets, patient_data, safety, risk)
            actions = [*fixed, *map(plain_action, extra[:MAX_ADVICE])]
        return self._advice(actions, retrieved_context, memory_context)

    def _fallback(self, actions, risk, retrieved_context, memory_context):
        """The same list without an LLM: general advice only when no measure fits."""
        if not any(action["kind"] == "measure" for action in actions):
            actions = [*actions, plain_action(GENERAL_ADVICE[risk])]
        note = self._context_note(retrieved_context)
        return self._advice(actions, retrieved_context, memory_context, note)

    def _advice(self, actions, retrieved_context, memory_context, note=""):
        text = "\n".join(f"- {self._line(action)}" for action in actions)
        history = describe_memory(memory_context)
        if note:
            text += f"\n\n{note}"
        if history:
            text += f"\n\nLịch sử đánh giá: {history}"
        return {"actions": actions, "text": text + self._sources_note(retrieved_context)}

    @staticmethod
    def _line(action):
        line = action["text"]
        if effect := action["effect"]:
            upper = f"–{effect['percent_max']}" if effect["percent_max"] else ""
            per = f" cho {effect['per']}" if effect["per"] else ""
            source = ", ".join(
                str(part)
                for part in (
                    effect["study"],
                    effect["citation"].get("publisher"),
                    effect["citation"].get("year"),
                )
                if part
            )
            line += f" (giảm khoảng {effect['percent']}{upper}% nguy cơ{per}; {source})"
        return f"{line}: {action['detail']}" if action["detail"] else line

    def _context_note(self, retrieved_context):
        status = evidence_status(retrieved_context)
        if status == "none":
            return (
                "Chưa truy xuất được bằng chứng hướng dẫn đủ phù hợp; khuyến nghị này mang tính"
                " tổng quát và cần được bác sĩ xác nhận."
            )

        points = " ".join(
            f"{source_language_note(item)}{excerpt(item['text'], 260)} [{number}]"
            for number, item in enumerate(retrieved_context, 1)
        )
        note = f"Bằng chứng hướng dẫn: {points}"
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
