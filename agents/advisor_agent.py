from agents.llm_context import is_symptom_assessment, plain_action
from agents.retriever import evidence_status
from tools.rules import no_measured_danger
from tools.vietnamese import EVIDENCE_LABELS

NO_ADVICE = "Không tạo được khuyến nghị; hãy khám bác sĩ để được theo dõi."


class AdvisorAgent:
    """Turns a diagnosis into advice: RAG over the Neo4j KB, then recommendation and explanation.

    Every step is optional; a failure is noted in the run log and replaced by a fixed text or
    by the previous evidence, so the advice never blocks the diagnosis.
    """

    def __init__(self, retriever, recommender, explainer):
        self.retriever = retriever
        self.recommender = recommender
        self.explainer = explainer

    def retrieve(self, patient, risk, feature_explanation, log, broaden=False, previous=()):
        """Evidence search; if it fails, keep the `previous` passages instead of losing them."""
        return log.guard(
            "retriever",
            lambda: self.retriever.retrieve(patient, risk, feature_explanation, broaden=broaden),
            list(previous),
            detail=lambda value: (
                f"{'tìm mở rộng, ' if broaden else ''}{len(value)} đoạn bằng chứng"
                f" ({EVIDENCE_LABELS[evidence_status(value)]})"
            ),
            on_failure="giữ các đoạn bằng chứng trước đó",
        )

    def recommend(
        self, patient, safety, retrieved_context, memory_context, feature_explanation, log
    ):
        """The one list of things to do. Prevention measures wait when care comes first."""
        prevention = no_measured_danger(safety) and not is_symptom_assessment(patient)
        return log.guard(
            "recommender",
            lambda: self.recommender.recommend(
                patient,
                safety["effective_risk"],
                retrieved_context=retrieved_context,
                memory_context=memory_context,
                safety=safety,
                feature_explanation=feature_explanation,
                measures=self.retriever.measures(patient) if prevention else [],
            ),
            {"text": NO_ADVICE, "actions": [plain_action(NO_ADVICE)]},
            detail=lambda value: f"đã soạn {len(value['actions'])} việc",
            on_failure="dùng văn bản cố định",
        )

    def explain(
        self, patient, prob, risk, feature_explanation, memory_context, safety, status, log
    ):
        return log.guard(
            "explainer",
            lambda: self.explainer.explain(
                patient,
                prob,
                feature_explanation=feature_explanation,
                memory_context=memory_context,
                safety=safety,
                evidence_status=status,
                risk=risk,
            ),
            "Không tạo được giải thích; xem phần tác động đặc trưng để biết các yếu tố ảnh hưởng đến mô hình.",
            detail=lambda value: "đã tạo giải thích",
            on_failure="dùng văn bản cố định",
        )
