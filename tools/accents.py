"""Put the accents back on a Vietnamese question typed without them.

The embedding model and the risk-factor names need accented text: "duong huyet luc doi" is close
to no passage. The words and word pairs of the knowledge base decide which accents are likely.
"""

import math
import re
import unicodedata
from collections import Counter, defaultdict

WORD = re.compile(r"[^\W_]+")
CLAUSE = re.compile(r"[.!?;:,()\n]")
# How people talk in a chat. Medical documents hardly contain these words, so without them
# "toi" would become "tối" (evening) instead of "tôi" (I).
EVERYDAY = (
    "tôi bị, tôi mới, tôi đang, tôi có, của tôi, như tôi, nhà tôi, con tôi, con gái tôi, con trai tôi, "
    "chồng tôi, vợ tôi, vợ chồng, ông tôi, bà tôi, bạn tôi, bà bầu, em bé, mẹ cháu, mình bị, em bị, "
    "cho hỏi, cho tôi hỏi, xin hỏi, làm sao, phải làm sao, thế nào, thì sao, có sao không, được không, "
    "đúng không, phải không, có nên, nên làm gì, là gì, vì sao, tại sao, bao nhiêu, bao lâu, khi nào, "
    "lúc nào, ở đâu, chỗ nào, loại nào, cái gì, cái đó, nữa không, rồi, vậy, hay là, thì, mà, nghe nói, "
    "năm nay, hôm nay, dạo này, mấy tháng, mấy năm, một ngày, một tuần, một lần, mỗi ngày, buổi sáng, "
    "buổi tối, có tốt không, có hại không, có chữa được không, có đáng lo không, cần phải, muốn, sợ, "
    "giúp tôi, cảm ơn, bác sĩ ơi, ăn được không, uống được không, liên quan gì, giống, khác nhau, "
    "bắt đầu từ đâu, đi khám, đi thử máu, uống thuốc, chích, tiêm, hoài, hơi, chưa, luôn, lại, ký, "
    "cân, phân, bệnh đường, tuýp, loại"
)
EVERYDAY_WORDS = set(WORD.findall(EVERYDAY))
EVERYDAY_WEIGHT = 3
PAIR_WEIGHT = 0.8
MIN_KNOWN_WORDS = 0.6  # below this the question is probably not Vietnamese


def strip_accents(text):
    text = unicodedata.normalize("NFD", text.replace("đ", "d").replace("Đ", "D"))
    return "".join(ch for ch in text if not unicodedata.combining(ch))


class AccentRestorer:
    def __init__(self, texts):
        self.words, self.pairs = Counter(), Counter()
        for text in [*texts, *[EVERYDAY] * EVERYDAY_WEIGHT]:
            for clause in CLAUSE.split(unicodedata.normalize("NFC", text).lower()):
                words = ["", *WORD.findall(clause)]  # "" marks the start of a clause
                self.words.update(words)
                self.pairs.update(zip(words, words[1:]))
        self.total = sum(self.words.values())
        self.spellings = defaultdict(list)
        for word in self.words:
            self.spellings[strip_accents(word)].append(word)

    def restore(self, question):
        """The question with its most likely accents; unchanged if it has any accent already."""
        words = WORD.findall(question.lower())
        known = sum(word in self.spellings for word in words)
        if strip_accents(question) != question or known < MIN_KNOWN_WORDS * len(words):
            return question
        paths = {"": (0.0, [])}  # last word -> (log-likelihood, best spelling so far)
        for word in words:
            paths = {
                spelling: max(
                    (score + self._log_likelihood(previous, spelling), [*path, spelling])
                    for previous, (score, path) in paths.items()
                )
                for spelling in self.spellings.get(word, [word])
            }
        best = max(paths.values())[1]
        if best == words:
            return question
        spelling = iter(best)
        return WORD.sub(lambda _match: next(spelling), question)

    def _log_likelihood(self, previous, word):
        after = self.pairs[previous, word] / self.words[previous] if self.words[previous] else 0
        alone = self.words[word] / self.total
        return math.log(PAIR_WEIGHT * after + (1 - PAIR_WEIGHT) * alone or 1e-9)
