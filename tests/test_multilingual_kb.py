import re

import numpy as np
import pytest

from agents.retriever import NOT_IN_DOCUMENTS, RetrievalAgent, source_language_note
from tools.neo4j_kb import KnowledgeBaseError, to_cypher, validate_kb


def kb_with(**source):
    return {
        "version": "v1",
        "sources": [
            {"id": "s1", "title": "T", "publisher": "P", "year": 2024, "url": "u", **source}
        ],
        "entities": [],
        "evidence": [{"id": "e1", "source": "s1", "section": "S", "text": "text"}],
        "relations": [],
    }


def test_source_lang_is_validated_but_optional():
    assert validate_kb(kb_with(lang="en"))
    assert validate_kb(kb_with())  # KB exported before `lang` existed
    with pytest.raises(KnowledgeBaseError, match="unsupported lang fr"):
        validate_kb(kb_with(lang="fr"))


def test_cypher_script_stores_source_lang():
    assert "s.lang = 'en'" in to_cypher(kb_with(lang="en"))
    assert "s.lang = null" in to_cypher(kb_with())


def test_source_language_note_marks_only_foreign_passages():
    assert source_language_note({"lang": "en"}) == "(nguồn tiếng Anh) "
    assert source_language_note({"lang": "vi"}) == ""
    assert source_language_note({}) == ""
    assert source_language_note({"lang": None}) == ""


class OneHotEmbeddings:
    """Question and every passage share one vector, so all passages are equally relevant."""

    name = "test-constant"

    def embed_texts(self, texts):
        return [[1.0, 0.0] for _ in texts]

    def embed_text(self, text):
        return [1.0, 0.0]


class StubKB:
    def __init__(self, languages):
        self.languages = languages

    def all_evidence(self):
        return [
            {
                "evidence_id": f"e{i}",
                "text": f"Đoạn số {i} nói về đường huyết.",
                "section": "Mục",
                "source_id": f"s{i}",
                "source_title": f"Nguồn {i}",
                "publisher": "P",
                "year": 2024,
                "url": f"https://example.org/{i}",
                "lang": lang,
            }
            for i, lang in enumerate(self.languages)
        ]

    def risk_factor_terms(self):
        return {}

    def interventions(self):
        return []

    def support_for_factor_ids(self, factors, limit=50):
        return []


def test_chat_answer_marks_passages_from_other_language_sources():
    agent = RetrievalAgent(
        StubKB(["vi", "en", None]),
        OneHotEmbeddings(),
        ask_min_relevance=0.5,
        triage=lambda question, vector: None,
    )

    result = agent.ask("đường huyết là gì?")

    assert {c["evidence_id"]: c["lang"] for c in result["citations"]} == {
        "e0": "vi",
        "e1": "en",
        "e2": None,
    }
    lines = [line for line in result["answer"].splitlines() if line.startswith("- ")]
    assert sum("(nguồn tiếng Anh)" in line for line in lines) == 1
    assert [line for line in lines if "(nguồn tiếng Anh)" in line][0].startswith(
        "- (nguồn tiếng Anh) Đoạn số 1"
    )
    assert np.isclose(result["trace"]["best_score"], 1.0)


class WordEmbeddings:
    """One dimension per word, so only texts that share words are similar."""

    name = "test-words"

    def __init__(self):
        self.words = {}

    def embed_text(self, text):
        vector = np.zeros(200)
        for word in re.findall(r"\w+", text.lower()):
            vector[self.words.setdefault(word, len(self.words))] = 1
        return (vector / np.linalg.norm(vector)).tolist()

    def embed_texts(self, texts):
        return [self.embed_text(text) for text in texts]


class TranslatedKB(StubKB):
    def __init__(self, texts):
        super().__init__([lang for lang, _text, _translation in texts])
        self.texts = texts

    def all_evidence(self):
        rows = super().all_evidence()
        for row, (_lang, text, translation) in zip(rows, self.texts):
            row["text"] = text
            if translation:
                row.update(section_vi="Mục", text_vi=translation)
        return rows


def ask(question, *texts):
    agent = RetrievalAgent(
        TranslatedKB(texts), WordEmbeddings(), ask_min_relevance=0.3, triage=lambda *_: None
    )
    return agent.ask(question)


def test_foreign_passage_is_found_by_its_translation_but_quoted_in_the_original():
    english = "Gum disease is common."
    reply = ask(
        "viêm nướu có thường gặp không",
        ("en", english, "Viêm nướu thường gặp."),
        ("vi", "Nên đi bộ.", ""),
    )

    assert [c["text"] for c in reply["citations"]] == [english]
    assert f"(nguồn tiếng Anh) {english}" in reply["answer"]
    assert "Viêm nướu thường gặp" not in reply["answer"]
    assert NOT_IN_DOCUMENTS not in reply["answer"]  # the translation covers the question's words


def test_vietnamese_passage_comes_first_when_both_fit_equally():
    text = "Viêm nướu thường gặp."
    reply = ask("viêm nướu thường gặp", ("en", "Gum disease is common.", text), ("vi", text, ""))

    assert [c["lang"] for c in reply["citations"]] == ["vi", "en"]


def test_cypher_script_stores_the_translation_only_when_there_is_one():
    kb = kb_with(lang="en")
    assert "text_vi" not in to_cypher(kb)
    kb["evidence"][0].update(section_vi="Mục", text_vi="bản dịch")
    assert "e.section_vi = 'Mục', e.text_vi = 'bản dịch'" in to_cypher(kb)
