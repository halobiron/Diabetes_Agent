import logging
import re

import numpy as np

from agents.chat_answer import write_answer
from agents.llm_client import llm_client
from tools.accents import EVERYDAY_WORDS, WORD, AccentRestorer
from tools.chat_triage import REPLIES, ChatTriage
from tools.measures import has_factor, measures_for
from tools.neo4j_kb import KnowledgeGraph, create_driver
from tools.semantic_embeddings import SemanticEmbeddingModel
from tools.vietnamese import RISK_LABELS

logger = logging.getLogger(__name__)

# Thresholds are cosine scores of BAAI/bge-m3 and only mean something for that model. They come
# from score distributions on data/eval (labelled set, independent held-out chat questions and
# patient-profile queries), see docs/danh_gia_truy_xuat_va_do_tre.md:
# - MIN_RELEVANCE: patient-flow floor; unrelated questions top out at 0.49, the three passages
#   quoted for a profile never score below 0.63.
# - CHAT_MIN_RELEVANCE: chat floor; near-topic out-of-scope questions (lung cancer) top
#   out at 0.51 (seasonal flu, 0.61, gets through), labelled in-scope questions score at least 0.65.
# - STRONG_RELEVANCE: best passage needed for evidence_status "sufficient".
# - ASK_GRAPH_BOOST: chat graph boost; it only reorders near-ties (scores of the top ten sit
#   within ~0.08), a larger one let any graph-linked passage outrank the best match. The
#   patient flow keeps GRAPH_BOOST.
MIN_RELEVANCE = 0.5
CHAT_MIN_RELEVANCE = 0.55
STRONG_RELEVANCE = 0.6
ASK_GRAPH_BOOST = 0.03
# - VIETNAMESE_BOOST: chat boost for passages the reader can read; a foreign passage has to fit
#   clearly better to be quoted before a Vietnamese one.
VIETNAMESE_BOOST = 0.03
# A question whose meaning moves further than this when the words that occur nowhere in the KB are
# removed is about something the documents do not cover ("cà phê"); filler words barely move it.
SAME_MEANING = 0.94
# A word found in only a few passages ("xoài") says more about the question than its general topic,
# so those passages move ahead of near-ties about a similar subject ("chuối").
RARE_WORD_PASSAGES = 5
RARE_WORD_BOOST = 0.05
GRAPH_BOOST = 0.15
BROAD_N_RESULTS = 5
BROAD_QUERY = (
    "Hướng dẫn tầm soát, chẩn đoán, phòng ngừa và điều trị đái tháo đường típ 2 ở người lớn,"
    " gồm xét nghiệm đường huyết, thay đổi lối sống và khi nào cần đi khám bác sĩ."
)
# Chat follows every graph link of the risk factors named in the question: INCREASES_RISK_OF
# (how the factor affects risk) and interventions / tests (what to do). Choosing links by the
# question's intent did not answer better (docs/danh_gia_truy_xuat_va_do_tre.md, section 4).
ANSWER_PASSAGES = 3
ANSWER_CHARS = 320
# "ThS. BS. Nguyễn Văn A" is one name, not three sentences.
SENTENCE_SPLIT = re.compile(r"(?<=[.!?;])(?<!S\.)\s+|\s+(?=-\s)")
# A sentence that limits the one before it: "chứng minh hiệu quả… Tuy nhiên, trên người còn hạn chế".
CAVEAT = re.compile(r"(?:tuy nhiên|tuy vậy|nhưng|however|but)(?!\w)", re.IGNORECASE)
# Answers are written in Vietnamese; a passage from a source in another language is quoted as is
# (the system does not translate medical text) and marked so the reader knows.
ANSWER_LANGUAGE = "vi"
LANGUAGE_NAMES = {"vi": "tiếng Việt", "en": "tiếng Anh"}
ANSWER_OPENING = "Theo các tài liệu y khoa trong cơ sở tri thức:"
AI_NOTE = "(AI tóm tắt từ các đoạn trích dẫn bên dưới; hãy mở nguồn để đối chiếu.)"
NOT_IN_DOCUMENTS = "Tài liệu hiện có không nhắc đến đúng điều bạn hỏi. Dưới đây chỉ là thông tin gần nhất tìm được:"
NO_ANSWER = (
    "Tôi không tìm thấy nội dung phù hợp trong cơ sở tri thức về đái tháo đường để trả lời "
    "câu hỏi này. Bạn có thể hỏi về triệu chứng, chẩn đoán, xét nghiệm, yếu tố nguy cơ, "
    "phòng ngừa hoặc điều trị đái tháo đường típ 2."
)


# Passages that give medication doses stay in the KB but are never shown to users: the system must
# not prescribe. The rule is the same for both corpus languages: the word "dose" with a number in
# the same sentence, a change of dose, insulin units, or milligrams with a number of takings
# ("500 mg twice daily"). Food amounts are totals per day ("2,000 mg Na/ngày"), so they stay
# visible, and so do "dùng đúng liều lượng" and glucose cut-offs in mg/dL.
# Not caught: a dose with neither the word nor a number of takings ("one tablet twice a day",
# "850 mg with breakfast"); keep such text out with `exclude` in data/corpus/sources.json.
DOSING_PATTERN = re.compile(
    r"(?<!\w)(?:"
    r"(?:tăng|giảm|chỉnh) liều|liều(?!\w)[^.;]*\d"
    r"|(?:increas|rais|reduc|lower|decreas|adjust|doubl)\w*(?:\s+\w+){0,3}\s+dos(?:es?|ages?)(?!\w)"
    r"|dos(?:es?|ages?)(?!\w)[^.;]*\d"
    r"|đ\.?\s?v(?!\w)|units?(?!\w)"
    r")"
    r"|đ\.?\s?v\s*/\s*kg|\d+\s*đơn vị"
    r"|\d\s*-?(?:mg|mcg|µg|milligrams?|micrograms?)(?!\w)[^.;]*(?<!\w)"
    r"(?:once|twice|x\s*\d|(?:\d+|one|two|three|four|một|hai|ba|bốn)\s*(?:times|lần))(?!\w)",
    re.IGNORECASE,
)


def is_dosing_text(text):
    """True when a passage contains medication-dose instructions."""
    return bool(DOSING_PATTERN.search(text or ""))


def is_foreign(item):
    """True for a passage not in the answer language (unknown `lang` counts as Vietnamese)."""
    return item.get("lang") not in (None, ANSWER_LANGUAGE)


def source_language_note(item):
    """Note such as "(nguồn tiếng Anh) " for a passage not in the answer language, else ""."""
    if not is_foreign(item):
        return ""
    lang = item["lang"]
    return f"(nguồn {LANGUAGE_NAMES.get(lang, lang)}) "


def excerpt(text, limit=ANSWER_CHARS):
    """Shorten a passage to about `limit` characters, ending at a sentence if one fits."""
    text = " ".join(text.split())
    if len(text) <= limit:
        return text
    cut = text[:limit]
    end = max(cut.rfind(". "), cut.rfind("; "))
    return (cut[: end + 1] if end > limit // 2 else cut.rsplit(" ", 1)[0]) + "…"


def split_sentences(text):
    """Sentences and list items of a passage (split after . ! ? ; and before "- " bullets)."""
    return [s for s in SENTENCE_SPLIT.split(" ".join(text.split())) if s.strip()]


def is_question(sentence):
    """Web articles repeat the reader's question ("Tiểu đường có ăn cơm được không?").

    It resembles every similar question but answers none, so it is neither matched nor quoted.
    """
    return sentence.rstrip().endswith("?")


def focused_excerpt(text, question_vector, embed, limit=ANSWER_CHARS):
    """The sentences of `text` closest to the question, in passage order, about `limit` chars.

    A long passage often answers the question only in its middle, so cutting it from the start
    (`excerpt`) can drop exactly the part that was asked about; blind grading of whole answers
    preferred this on 11 held-out questions and the cut on 2. A caveat (`CAVEAT`) is always
    quoted with the sentence it limits, even if that goes over `limit`. `embed` maps a list
    of sentences to unit vectors (the agent passes a per-passage cache).
    """
    text = " ".join(text.split())
    if len(text) <= limit:
        return text
    sentences = split_sentences(text)
    if len(sentences) < 2:
        return excerpt(text, limit)
    vectors = embed(sentences)
    scores = [sum(a * b for a, b in zip(v, question_vector)) for v in vectors]
    answering = [i for i, s in enumerate(sentences) if not is_question(s)] or range(len(sentences))
    chosen, used = [], 0
    for index in sorted(answering, key=lambda i: scores[i], reverse=True):
        if index in chosen or (chosen and used + len(sentences[index]) + 1 > limit):
            continue
        group = [index]
        while group[-1] + 1 < len(sentences) and CAVEAT.match(sentences[group[-1] + 1]):
            group.append(group[-1] + 1)
        group = [i for i in group if i not in chosen]
        chosen += group
        used += sum(len(sentences[i]) + 1 for i in group)
    if len(chosen) == 1 and len(sentences[chosen[0]]) > limit:
        return excerpt(sentences[chosen[0]], limit)
    chosen.sort()
    parts = []
    for position, index in enumerate(chosen):
        if position and index != chosen[position - 1] + 1:
            parts.append("…")
        parts.append(sentences[index])
    if chosen[0]:
        parts.insert(0, "…")
    if chosen[-1] != len(sentences) - 1:
        parts.append("…")
    return " ".join(parts)


def sentence_pairs(text):
    """Every two neighbouring sentences of a passage, questions left out (see `is_question`)."""
    sentences = split_sentences(text)
    sentences = [s for s in sentences if not is_question(s)] or sentences
    return [" ".join(sentences[i : i + 2]) for i in range(max(1, len(sentences) - 1))]


def term_pattern(terms):
    """Whole-word, case-insensitive match of any term (longest first, so phrases win)."""
    terms = sorted({t.strip().lower() for t in terms if t and t.strip()}, key=len, reverse=True)
    if not terms:
        return None
    return re.compile(r"(?<!\w)(?:" + "|".join(map(re.escape, terms)) + r")(?!\w)", re.IGNORECASE)


def evidence_status(contexts):
    """none / limited / sufficient, judged from how many passages are relevant and how strongly."""
    if not contexts:
        return "none"
    if len(contexts) < 2 or contexts[0]["relevance"] < STRONG_RELEVANCE:
        return "limited"
    return "sufficient"


class RetrievalAgent:
    """Semantic search over the diabetes KB evidence, boosted by the graph's risk-factor links.

    Applications, evaluation and integration tests read knowledge from Neo4j.
    Unit tests may inject doubles; startup errors propagate to the caller.
    """

    def __init__(
        self,
        knowledge_base,
        embedding_model,
        min_relevance=MIN_RELEVANCE,
        ask_min_relevance=None,
        triage=None,
    ):
        """`ask_min_relevance` defaults to `min_relevance`; from_settings sets the chat floor.

        `triage` is replaced only in tests, whose embeddings carry no meaning.
        """
        self.embedding_model = embedding_model
        self.client, self.model_name = llm_client()
        self.triage = triage or ChatTriage(embedding_model)
        self.min_relevance = min_relevance
        self.ask_min_relevance = min_relevance if ask_min_relevance is None else ask_min_relevance
        self.kb = knowledge_base
        self.kb_source = type(knowledge_base).__name__
        evidence = self.kb.all_evidence()

        # Chat questions are matched against each risk factor's name and KB `aliases`, so the
        # vocabulary is knowledge-base data; factors without a model key are found as well.
        terms = self.kb.risk_factor_terms()
        self.interventions = self.kb.interventions()
        # Model feature -> display name, for the factors the model knows.
        self.factor_names = {row["key"]: row["name"] for row in terms.values() if row["key"]}
        self.factor_patterns = {
            factor_id: pattern
            for factor_id, row in terms.items()
            if (pattern := term_pattern([row["name"], *row["aliases"]]))
        }
        self.evidence = {item["evidence_id"]: item for item in evidence}
        self.withheld = {i for i, item in self.evidence.items() if is_dosing_text(item["text"])}
        # evidence_id -> sentence vectors; the KB text is fixed for the agent's lifetime, so each
        # passage is split and embedded once, the first time it is shown in a chat answer.
        self._sentence_vectors = {}
        # The KB is small (a few hundred passages), so the index is a matrix of unit vectors built at
        # startup (well under a second on GPU) and searched by one matrix product.
        self.ids = [item["evidence_id"] for item in evidence]
        self.matrix = self._embed([f"{item['section'] or ''}. {item['text']}" for item in evidence])
        # Chat also searches pairs of sentences: a long passage covers several topics, so its own
        # vector hides the one line that answers a specific question ("ăn xoài được không").
        # The model scores a passage lower when it is not in the language of the question, so a
        # foreign passage is searched through its machine translation (never shown to users).
        pairs = []
        for row, item in enumerate(evidence):
            if item.get("text_vi"):
                section = item["section_vi"]
                texts = [item["text_vi"], *sentence_pairs(item["text_vi"])]
            else:
                section, texts = item["section"] or "", sentence_pairs(item["text"])
            pairs += [(row, f"{section}. {text}") for text in texts]
        self.pair_rows = [row for row, _text in pairs]
        self.pair_matrix = self._embed([text for _row, text in pairs])

        vietnamese = [
            f"{item['section_vi']}. {item['text_vi']}" if item.get("text_vi") else item["text"]
            for item in evidence
            if item.get("text_vi") or not is_foreign(item)
        ]
        names = [name for row in terms.values() for name in (row["name"], *row["aliases"])]
        self.accents = AccentRestorer([*vietnamese, *names])
        self.word_passages = {}  # word -> ids of the passages that contain it
        for item in evidence:
            for word in WORD.findall(f"{item['text']} {item.get('text_vi') or ''}".lower()):
                self.word_passages.setdefault(word, set()).add(item["evidence_id"])

    @classmethod
    def from_settings(cls, settings):
        """Initialize retrieval from the configured Neo4j database."""
        if not settings.neo4j_password:
            raise ValueError(
                "Thiếu NEO4J_PASSWORD. Ứng dụng bắt buộc dùng Neo4j; "
                "hãy cấu hình và nạp biến môi trường trước khi khởi chạy."
            )
        driver = create_driver(settings)
        try:
            return cls(
                KnowledgeGraph(driver, settings.neo4j_database),
                SemanticEmbeddingModel(),
                ask_min_relevance=CHAT_MIN_RELEVANCE,
            )
        except Exception:
            driver.close()
            raise

    def _embed(self, texts):
        vectors = self.embedding_model.embed_texts(texts) if texts else []
        return np.array(vectors, dtype=np.float32)

    def _scores(self, query_vector, pairs=False):
        """evidence_id -> cosine similarity with the query, for every indexed passage.

        With `pairs`, the best pair of sentences counts when it is closer than the whole passage.
        """
        query_vector = np.asarray(query_vector, dtype=np.float32)
        scores = self.matrix @ query_vector
        if pairs:
            np.maximum.at(scores, self.pair_rows, self.pair_matrix @ query_vector)
        return dict(zip(self.ids, scores.tolist()))

    def _rare_word_passages(self, question):
        """Ids of the passages sharing a rare word with the question (everyday words excluded)."""
        found = (
            self.word_passages.get(word, set())
            for word in WORD.findall(question.lower())
            if word not in EVERYDAY_WORDS
        )
        return set().union(*(ids for ids in found if len(ids) <= RARE_WORD_PASSAGES))

    def _not_in_documents(self, question, question_vector):
        """True when the words the KB never uses carry the meaning of the question."""
        words = {word for word in WORD.findall(question.lower()) if not word[0].isdigit()}
        unknown = {w for w in words if w not in self.word_passages and w not in self.accents.words}
        if not unknown:
            return False
        rest = WORD.sub(lambda m: "" if m[0].lower() in unknown else m[0], question)
        rest_vector = self.embedding_model.embed_text(" ".join(rest.split()))
        return float(np.dot(rest_vector, question_vector)) < SAME_MEANING

    def retrieve(self, patient_data, risk, feature_explanation, n_results=3, broaden=False):
        """Top passages above the relevance floor; `broaden` adds a general-guidance query.

        The broadened search keeps each passage's best score over both queries, so it can
        surface passages the patient-specific query missed (used when evidence is thin).
        """
        if not self.ids:
            return []

        factors = self._risk_factors(feature_explanation, patient_data)
        queries = [self._query_text(risk, factors)]
        if broaden:
            queries.append(BROAD_QUERY)
            n_results = max(n_results, BROAD_N_RESULTS)
        relevance = {}
        for query in queries:
            for evidence_id, score in self._scores(self.embedding_model.embed_text(query)).items():
                relevance[evidence_id] = max(score, relevance.get(evidence_id, score))
        linked = self._graph_links(factors)

        contexts = []
        for evidence_id, score in relevance.items():
            if score < self.min_relevance or evidence_id in self.withheld:
                continue
            rows = linked.get(evidence_id, [])
            contexts.append(
                {
                    **self.citation(evidence_id),
                    "relevance": round(score, 3),
                    "via": "graph+semantic" if rows else "semantic",
                    "supports": list(dict.fromkeys(row["support_name"] for row in rows)),
                    # Model features whose graph links lead to this passage.
                    "factors": sorted({row["factor_key"] for row in rows}),
                }
            )

        contexts.sort(
            key=lambda c: c["relevance"] + (GRAPH_BOOST if c["supports"] else 0.0), reverse=True
        )
        return contexts[:n_results]

    def ask(self, question, n_results=5):
        """Answer a free-text question from the KB and return the full retrieval trace.

        A dangerous situation or a dose question (see `tools/chat_triage.py`) gets its fixed reply
        without passages. Otherwise: rank every passage by cosine similarity with the question
        (whole or best pair of sentences), drop those below the relevance floor, then boost
        passages that share a rare word with the question, that the graph links to risk factors
        named in it (risk links and intervention / test links) or that are in Vietnamese. The
        LLM writes the answer from the retrieved passages (`agents/chat_answer.py`); without a key,
        after a failed call or a rejected text, and next to a fixed warning, the answer is stitched
        from the question-closest sentences of the top passages. Each statement is cited, and the
        answer says so when the documents do not cover what was asked.
        """
        asked = " ".join(str(question).split())
        question = self.accents.restore(asked)
        factors = self._question_factors(question)
        trace = {
            "question": question,
            "embedding_model": self.embedding_model.name,
            "kb_source": self.kb_source,
            "passages_in_index": len(self.ids),
            "min_relevance": self.ask_min_relevance,
            "graph_factors": factors,
            "graph_boost": ASK_GRAPH_BOOST,
            "vietnamese_boost": VIETNAMESE_BOOST,
            "withheld_dosing_passages": len(self.withheld),
        }
        question_vector = self.embedding_model.embed_text(question) if question else None
        danger = self.triage(asked, question_vector) if question else None
        if danger:
            trace["triage"] = danger
        without_passages = {
            "answer": REPLIES.get(danger, NO_ANSWER),
            "citations": [],
            "status": "none" if danger in (None, "dosing") else "urgent",
            "trace": trace,
        }
        if danger not in (None, "stop_medication") or not question or not self.ids:
            return without_passages

        semantic = self._scores(question_vector, pairs=True)
        trace["best_score"] = round(max(semantic.values()), 3)
        linked = self._graph_links(factors, by_id=True)
        risk_rows = self._risk_links(factors)
        for row in risk_rows:
            linked.setdefault(row["evidence_id"], []).append(
                {**row, "support_name": f"{row['factor_name']} → {row['condition_name']}"}
            )

        rare = self._rare_word_passages(question)
        ranked = []
        for evidence_id, score in semantic.items():
            if score < self.ask_min_relevance or evidence_id in self.withheld:
                continue
            rows = linked.get(evidence_id, [])
            boost = ASK_GRAPH_BOOST if rows else 0.0
            word_boost = RARE_WORD_BOOST if evidence_id in rare else 0.0
            language_boost = 0.0 if is_foreign(self.evidence[evidence_id]) else VIETNAMESE_BOOST
            ranked.append(
                {
                    **self.citation(evidence_id),
                    "relevance": round(score, 3),
                    "graph_boost": boost,
                    "final_score": round(score + boost + word_boost + language_boost, 3),
                    "via": "graph+semantic" if rows else "semantic",
                    "supports": list(dict.fromkeys(row["support_name"] for row in rows)),
                }
            )
        ranked.sort(key=lambda c: c["final_score"], reverse=True)
        citations = ranked[:n_results]
        trace["passages_above_floor"] = len(ranked)
        trace["graph_linked"] = sum(1 for c in ranked if c["graph_boost"])

        if not citations:
            return without_passages
        off_topic = self._not_in_documents(question, question_vector)
        written = None
        trace["generation"] = "extractive"
        if self.client is not None and not danger and not off_topic:
            try:
                written = write_answer(
                    self.client, self.model_name, question, citations, is_dosing_text
                )
                off_topic = written is None
                trace["generation"] = self.model_name
            except Exception as exc:
                logger.warning("Chat answer not written by the LLM: %s", exc)
        status = "limited" if off_topic else evidence_status(citations)
        shown = citations[:ANSWER_PASSAGES]
        lines = [f"{REPLIES[danger]}\n"] if danger else []
        if question != asked:
            lines.append(
                f"Câu hỏi được hiểu là: “{question}”. Nếu chưa đúng, bạn hãy gõ lại có dấu.\n"
            )
        if written:
            lines += [written, f"\n{AI_NOTE}"]
        else:
            lines.append(NOT_IN_DOCUMENTS if off_topic else ANSWER_OPENING)
            for number, item in enumerate(shown, start=1):
                text = focused_excerpt(
                    item["text"], question_vector, self._sentence_embedder(item["evidence_id"])
                )
                lines.append(f"- {source_language_note(item)}{text} [{number}]")
        if status == "limited":
            lines.append("(Bằng chứng tìm được còn hạn chế; hãy hỏi bác sĩ để được tư vấn thêm.)")
        answer = chr(10).join(lines)
        return {"answer": answer, "citations": citations, "status": status, "trace": trace}

    def _question_factors(self, question):
        """Ids of the risk factors whose name or KB alias appears in the question."""
        return [fid for fid, pattern in self.factor_patterns.items() if pattern.search(question)]

    def citation(self, evidence_id):
        """Display fields of one KB passage (no relevance score); None if the id is unknown."""
        item = self.evidence.get(evidence_id)
        if item is None:
            return None
        source, section = item["source_title"], item["section"]
        return {
            "evidence_id": evidence_id,
            # Some passages have no section of their own and carry the source title there.
            "title": source if section in (None, "", source) else f"{source} — {section}",
            "text": item["text"],
            "source_id": item["source_id"],
            "source_title": item["source_title"],
            "publisher": item.get("publisher"),
            "year": item.get("year"),
            "url": item.get("url"),
            "lang": item.get("lang"),
        }

    def measures(self, patient):
        """KB interventions with a published risk reduction that fit the patient, with the source."""
        measures = []
        for item in measures_for(self.interventions, patient):
            effect = dict(item["effect"])
            citation = self.citation(effect.pop("evidence_id"))
            measures.append({**item, "effect": {**effect, "citation": citation}})
        return measures

    def _risk_factors(self, feature_explanation, patient):
        """Factors that raise the estimate, minus those the patient's own answers rule out."""
        factors = []
        for item in feature_explanation.get("features", []):
            feature = item["feature"]
            if (
                feature in self.factor_names
                and item["impact"] > 0
                and feature not in factors
                and has_factor(patient, feature) is not False
            ):
                factors.append(feature)
        return factors

    def _graph_links(self, factors, by_id=False):
        """evidence_id -> graph rows (risk factor + intervention/test name) that cite it.

        The patient flow passes model feature keys; chat passes risk-factor entity ids.
        """
        if not factors:
            return {}
        try:
            if by_id:
                rows = self.kb.support_for_factor_ids(factors)
            else:
                rows = self.kb.support_for_risk_factors(factors)
        except Exception as exc:
            logger.warning("Graph lookup failed (%s); using semantic search only", exc)
            return {}
        linked = {}
        for row in rows:
            linked.setdefault(row["evidence_id"], []).append(row)
        return linked

    def _sentence_embedder(self, evidence_id):
        def embed(sentences):
            if evidence_id not in self._sentence_vectors:
                self._sentence_vectors[evidence_id] = self.embedding_model.embed_texts(sentences)
            return self._sentence_vectors[evidence_id]

        return embed

    def _risk_links(self, factors):
        """INCREASES_RISK_OF rows for factor ids; [] when there are none or the graph fails."""
        if not factors:
            return []
        try:
            return self.kb.risk_evidence_for_factors(factors)
        except Exception as exc:
            logger.warning("Graph risk lookup failed (%s); using semantic search only", exc)
            return []

    def _query_text(self, risk, factors):
        parts = [f"Nguy cơ đái tháo đường típ 2 ở mức {RISK_LABELS.get(risk, risk).lower()}."]
        if factors:
            parts.append(
                "Yếu tố nguy cơ: " + ", ".join(self.factor_names[f].lower() for f in factors) + "."
            )
        parts.append("Nên tầm soát, xét nghiệm, thay đổi lối sống hoặc can thiệp y khoa nào?")
        return " ".join(parts)
