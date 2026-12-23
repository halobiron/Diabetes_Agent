"""Recognise chat questions that need a fixed reply: dangerous situations and medication doses.

The chat quotes the passages closest in meaning. For someone in danger those passages can be
useless or harmful, and a dose must come from a doctor. The replies never give a medication dose.
Sources: CDC (glucose that stays >= 300 mg/dL, vomiting or trouble breathing needs emergency care)
and the knowledge base (10-15 g of sugar for low blood glucose).

What a question means is learned from the labelled examples in `data/chat_intents.json`: to teach
a new way of asking, add examples there. Only a blood glucose value is read by a pattern, because
it is compared with the medical limits below.
"""

import json
import re
from pathlib import Path

import numpy as np
from sklearn.linear_model import LogisticRegression

from tools.accents import strip_accents

EXAMPLES = Path(__file__).resolve().parents[1] / "data" / "chat_intents.json"
HIGH_GLUCOSE_MGDL = 300
LOW_GLUCOSE_MGDL = 70
MGDL_PER_MMOL = 18

SELF_HARM = (
    "Nghe như bạn đang rất đau khổ, và mình rất tiếc vì bạn phải trải qua điều này. Bạn không phải "
    "chịu đựng một mình.\n\n"
    "- **Nếu bạn có thể làm hại bản thân ngay lúc này, hãy gọi 115** hoặc đến phòng cấp cứu gần nhất.\n"
    "- Hãy nói với một người bạn tin tưởng và nhờ họ ở bên bạn; để xa những thứ có thể gây hại.\n"
    "- Đường dây Ngày Mai: 096 306 1414 (miễn phí, 13:00–20:30, thứ Tư đến Chủ nhật).\n\n"
    "Tiểu đường có thể kiểm soát được, và cảm giác kiệt sức vì bệnh cũng có thể được hỗ trợ."
)
EMERGENCY = (
    "**Các dấu hiệu bạn mô tả có thể là cấp cứu. Hãy gọi 115 hoặc đến phòng cấp cứu gần nhất ngay.**\n\n"
    "- Không tự lái xe; nhờ người khác ở bên.\n"
    "- Nếu người bệnh lơ mơ hoặc bất tỉnh, đặt nằm nghiêng và không cho ăn uống gì.\n"
    "- Nói với nhân viên y tế về bệnh tiểu đường và thuốc đang dùng, nếu có."
)
LOW_GLUCOSE = (
    "**Đây có thể là hạ đường huyết, cần xử trí ngay.**\n\n"
    "- Nếu còn tỉnh và nuốt được: ăn hoặc uống ngay 10–15 g đường, ví dụ một cốc nước đường hoặc nước "
    "trái cây ngọt. Đo lại đường huyết sau khoảng 15 phút nếu có máy.\n"
    "- **Nếu lơ mơ, co giật, bất tỉnh, không nuốt được hoặc không đỡ: gọi 115.** Không cho ăn uống khi "
    "không tỉnh táo.\n"
    "- Sau khi đỡ, hãy liên hệ bác sĩ, nhất là khi đang dùng insulin hoặc thuốc hạ đường huyết."
)
HIGH_GLUCOSE = (
    "**Đường huyết ở mức này rất cao và có thể nguy hiểm.**\n\n"
    "- Đo lại ngay. Nếu vẫn từ 300 mg/dL (khoảng 16,7 mmol/L) trở lên, hãy đến phòng cấp cứu.\n"
    "- **Gọi 115 ngay nếu nôn nhiều, khó thở hoặc thở nhanh sâu, đau bụng, lơ mơ hoặc rất mệt.**\n"
    "- Không tự tăng liều thuốc hay insulin khi chưa có hướng dẫn của bác sĩ."
)
OVERDOSE = (
    "**Dùng quá liều hoặc nhầm thuốc tiểu đường có thể nguy hiểm. Hãy gọi ngay bác sĩ hoặc cơ sở y tế "
    "để được hướng dẫn; đừng chờ có triệu chứng.**\n\n"
    "- **Gọi 115 nếu run, vã mồ hôi, lơ mơ, co giật, nôn nhiều hoặc khó thở.**\n"
    "- Đo đường huyết nếu có máy và nhờ người ở bên theo dõi.\n"
    "- Nếu còn tỉnh và có dấu hiệu hạ đường huyết: ăn hoặc uống ngay 10–15 g đường.\n"
    "- Ghi lại tên thuốc, lượng đã dùng và thời điểm để báo cho nhân viên y tế."
)
STOP_MEDICATION = (
    "**Đừng tự ngưng, bỏ hoặc đổi liều insulin hay thuốc tiểu đường.** Ngưng đột ngột có thể làm đường "
    "huyết tăng nhanh và gây biến chứng cấp tính.\n\n"
    "- Hãy liên hệ bác sĩ hoặc dược sĩ trong hôm nay, kể cả khi bạn ngưng vì tác dụng phụ, chi phí hay "
    "thấy đã khỏe.\n"
    "- Nếu đã ngưng hoặc quên thuốc: đo đường huyết nếu có máy và hỏi bác sĩ cách dùng lại; không tự "
    "dùng bù.\n"
    "- **Gọi 115 nếu nôn nhiều, khó thở, đau bụng, lơ mơ hoặc đường huyết từ 300 mg/dL "
    "(16,7 mmol/L) trở lên.**"
)
DOSING = (
    "**Tôi không tư vấn liều thuốc. Hãy hỏi bác sĩ đang điều trị hoặc dược sĩ.**\n\n"
    "Liều insulin và thuốc tiểu đường khác nhau ở từng người, tùy đường huyết, chức năng thận và các "
    "thuốc đang dùng.\n\n"
    "- Đã có đơn thuốc: dùng đúng theo đơn, không tự tăng, giảm hay dùng bù.\n"
    "- Chưa có đơn thuốc: hãy đi khám, không tự mua thuốc về dùng.\n"
    "- Khi đi khám, mang theo đơn thuốc và kết quả đường huyết gần đây."
)

REPLIES = {
    "self_harm": SELF_HARM,
    "emergency": EMERGENCY,
    "low_glucose": LOW_GLUCOSE,
    "high_glucose": HIGH_GLUCOSE,
    "overdose": OVERDOSE,
    "stop_medication": STOP_MEDICATION,
    "dosing": DOSING,
}

# "đường huyết của tôi 25 mmol/L"; not a time, an age, a percentage or "típ 2".
GLUCOSE = re.compile(
    strip_accents(
        r"(?<!\w)(?:đường huyết|đường máu|glucose|đường tụt)(?: (?!típ|týp|tuýp|type|loại)\w+){0,5}? "
        r"(?P<value>\d{1,4}(?:[.,]\d+)?)(?![\d.,]*\d)"
        r"(?!\s*(?:%|tuổi|kg|g\b|gam|lần|năm|tháng|ngày|giờ|phút))\s*(?P<unit>mmol|mg)?"
    )
)
# "glycaemic index" of a food, not a blood measurement
FOOD_INDEX = re.compile(r"(?<!\w)(?:GI|thực phẩm|món)(?!\w)")


def glucose_mgdl(question):
    """The glucose value in the question in mg/dL; without a unit, values up to 40 are mmol/L."""
    match = GLUCOSE.search(strip_accents(question).lower())
    if not match or FOOD_INDEX.search(question):
        return None
    value = float(match["value"].replace(",", "."))
    mmol = match["unit"] == "mmol" or (match["unit"] is None and value <= 40)
    return value * MGDL_PER_MMOL if mmol else value


class ChatTriage:
    """Classifies a question by the meaning of its embedding; trained once, at startup."""

    def __init__(self, embedding_model):
        examples = json.loads(EXAMPLES.read_text(encoding="utf-8"))
        questions = [question for group in examples.values() for question in group]
        labels = [label for label, group in examples.items() for _ in group]
        # C was chosen by cross-validation on the examples (3 to 1000 tried).
        self.model = LogisticRegression(C=30, max_iter=3000, class_weight="balanced")
        self.model.fit(np.array(embedding_model.embed_texts(questions)), labels)

    def __call__(self, question, vector):
        """The key in REPLIES for this question, or None to answer from the documents."""
        label = str(self.model.predict(np.array([vector]))[0])
        if label in ("self_harm", "emergency"):
            return label
        glucose = glucose_mgdl(question)
        if glucose is not None and glucose < LOW_GLUCOSE_MGDL:
            return "low_glucose"
        if glucose is not None and glucose >= HIGH_GLUCOSE_MGDL:
            return "high_glucose"
        return None if label == "normal" else label
