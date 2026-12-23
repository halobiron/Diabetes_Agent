"""Recognise dangerous situations in a chat question before any document is searched.

The chat quotes the passages closest in meaning. For someone in danger those passages can be
useless or harmful, so these situations get a fixed reply instead. The replies never give a
medication dose. Sources: CDC (glucose that stays >= 300 mg/dL, vomiting or trouble breathing
needs emergency care) and the knowledge base (10-15 g of sugar for low blood glucose).
"""

import re
import unicodedata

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

SELF_HARM_WORDS = (
    r"muốn chết|không muốn sống|chẳng muốn sống|không thiết sống|chán sống|tự tử|tự sát"
    r"|tự làm hại|làm hại bản thân|kết thúc cuộc đời|kết liễu|chết (?:cho|quách|đi cho) xong"
)
# Severe signs count only when the question is about someone now, not "hôn mê là gì?".
SEVERE_WORDS = (
    r"khó thở|đau (?:thắt )?ngực|bất tỉnh|hôn mê|co giật|lơ mơ|lú lẫn|ngất|liệt nửa người|méo miệng"
)
LOW_SIGNS = r"ngất|run|vã mồ hôi|đói lả|choáng|chóng mặt|hoa mắt|lơ mơ|co giật|mệt lả"
SOMEONE = (
    r"tôi|mình|em|anh|chị|cháu|con|bố|ba|mẹ|má|vợ|chồng|ông|bà|bạn tôi|người nhà"
)
NOW = r"đang|sắp|vừa|mới|bây giờ|lúc này|hiện tại|hiện giờ"
MEDICATION = r"insulin|metformin|thuốc(?! lá| lào)|tiêm"
STOP = r"ngưng|ngừng|dừng|nghỉ|quên"
USE = r"uống|tiêm|dùng|sử dụng"
STOP_WORDS = (
    rf"(?:{STOP})(?: (?:{USE}|hẳn|luôn|bớt|liều))* (?:{MEDICATION})"
    # "bỏ thuốc" alone usually means quitting smoking, so it needs a word about treatment.
    rf"|bỏ(?: (?:{USE}|hẳn|luôn|bớt|liều))+ (?:{MEDICATION})|bỏ (?:insulin|metformin|tiêm)"
    r"|bỏ thuốc (?:tiểu đường|đái tháo đường|điều trị|trị|hạ đường|bác sĩ|tây)"
    rf"|không (?:uống|tiêm|dùng)(?: \w+)? (?:{MEDICATION})(?: \w+)* (?:nữa|được không)"
    rf"|(?:tự|tự ý) (?:tăng|giảm|đổi|chỉnh) liều"
)
GLUCOSE = (
    r"(?:đường huyết|đường máu|glucose|đường tụt)(?: (?!típ|týp|tuýp|type|loại)\w+){0,5}? "
    r"(?P<value>\d{1,4}(?:[.,]\d+)?)(?![\d.,]*\d)(?!\s*(?:%|tuổi|kg|g\b|gam|lần|năm|tháng|ngày|giờ|phút))"
    r"\s*(?P<unit>mmol|mg)?"
)
OVERDOSE_WORDS = (
    rf"(?:lỡ|nhầm|lộn) (?:{USE})|(?:{USE}) (?:nhầm|lộn)|(?:{USE})(?: \w+){{0,3}} quá liều"
)
LOW_NAMED = r"hạ đường(?: huyết)?|tụt đường(?: huyết)?|đường(?: huyết)? (?:bị )?tụt"
# "glycaemic index" of a food, not a blood measurement
FOOD_INDEX = r"gi|thực phẩm|món"
HYPOTHETICAL = r"có thể (?:khiến|gây|làm|dẫn)"
DEFINITION = r"là gì|là bao nhiêu|nghĩa là|định nghĩa"


def _plain(text):
    text = unicodedata.normalize("NFD", text.replace("đ", "d").replace("Đ", "D"))
    return "".join(ch for ch in text if not unicodedata.combining(ch))


def _finder(question):
    """Search accented patterns; if the question was typed without accents, drop them from both.

    Accents are kept otherwise: without them "bố uống thuốc" reads like "bỏ uống thuốc".
    """
    text = " ".join(unicodedata.normalize("NFC", question).lower().split())
    bare = _plain(text) == text

    def find(pattern):
        pattern = _plain(pattern) if bare else pattern
        return re.search(rf"(?<!\w)(?:{pattern})(?!\w)", text)

    return find


def _glucose_mgdl(find):
    """The glucose value in the question in mg/dL; without a unit, values up to 40 are mmol/L."""
    match = find(GLUCOSE + r"(?:/(?:l|dl))?")
    if not match or find(FOOD_INDEX):
        return None
    value = float(match["value"].replace(",", "."))
    mmol = match["unit"] == "mmol" or (match["unit"] is None and value <= 40)
    return value * MGDL_PER_MMOL if mmol else value


def triage(question):
    """(code, fixed reply) for a dangerous situation, or None to answer from the documents.

    `stop_medication` is a warning to put before the document answer; the others replace it.
    """
    find = _finder(question)
    if find(SELF_HARM_WORDS):
        return "self_harm", SELF_HARM
    about_someone = bool(find(SOMEONE) or find(NOW)) and not find(DEFINITION)
    glucose = _glucose_mgdl(find)
    low_named = find(LOW_NAMED)
    if glucose is not None and glucose < LOW_GLUCOSE_MGDL and not find(DEFINITION):
        return "low_glucose", LOW_GLUCOSE
    if find(OVERDOSE_WORDS) and not find(DEFINITION):
        return "overdose", OVERDOSE
    if low_named and (about_someone and (find(LOW_SIGNS) or find(NOW)) or find(r"bị (?:hạ|tụt) đường")):
        return "low_glucose", LOW_GLUCOSE
    if about_someone and find(SEVERE_WORDS) and not find(HYPOTHETICAL):
        return "emergency", EMERGENCY
    if glucose is not None and glucose >= HIGH_GLUCOSE_MGDL:
        return "high_glucose", HIGH_GLUCOSE
    if find(STOP_WORDS):
        return "stop_medication", STOP_MEDICATION
    return None
