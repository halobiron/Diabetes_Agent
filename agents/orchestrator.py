import logging
import time
from uuid import uuid4

from agents.advisor_agent import AdvisorAgent
from agents.diagnosis_agent import DiagnosisAgent
from agents.dialogue import (
    RETRIEVE_MORE,
    conflict_exchanges,
    override_exchange,
    requested_actions,
    retrieval_outcome,
)
from agents.retriever import evidence_status
from memory.profiles import generate_patient_id
from rl.environment import TERMINAL_ACTIONS
from rl.state_tracker import StateTracker
from tools.explainability import evidence_trail
from tools.patient_guidance import build_followup, measurement_scales
from tools.rules import measurement_outcome, only_predicted
from tools.vietnamese import ESCALATION_LABELS, EVIDENCE_LABELS

logger = logging.getLogger(__name__)

MAX_POLICY_STEPS = 2
AGENT_VERSION = "agents-v3"

# Which agent owns each traced component (the orchestrator owns everything not listed).
AGENT_OF = {
    "risk_model": "diagnosis",
    "feature_explainer": "diagnosis",
    "retriever": "advisor",
    "recommender": "advisor",
    "explainer": "advisor",
    "memory_search": "memory",
    "memory_store": "memory",
}


class RunLog:
    """One request's record of each agent step: how long it took, how it ended, what it did.

    `degraded` keeps the failures (and is returned as such); `steps` is the full trace.
    """

    def __init__(self, request_id=None, versions=None):
        self.request_id = request_id or str(uuid4())
        self.versions = dict(versions or {})
        self.degraded = []
        self.steps = []
        self._started = time.perf_counter()

    def record(self, component, started, status, detail):
        self.steps.append(
            {
                "request_id": self.request_id,
                "component": component,
                "agent": AGENT_OF.get(component, "orchestrator"),
                "version": self.versions.get(component, self.versions.get("default")),
                "status": status,
                "ms": round((time.perf_counter() - started) * 1000, 1),
                "detail": detail,
            }
        )

    def guard(self, component, call, fallback, detail=lambda value: "", on_failure=""):
        """Run an optional step; on failure note it, trace `on_failure`, and return `fallback`."""
        started = time.perf_counter()
        try:
            value = call()
        except Exception as exc:
            logger.warning("%s failed: %s", component, exc)
            self.degraded.append({"component": component, "error": f"{type(exc).__name__}: {exc}"})
            self.record(component, started, "degraded", on_failure)
            return fallback
        self.record(component, started, "ok", detail(value))
        return value

    def trace(self, risk, safety, retrieved_context, evidence_status, dialogue=()):
        rules = [rule for rule in safety["rules"] if rule.get("escalation")]
        disagrees = safety["effective_risk"] != risk or bool(safety["conflicts"])
        return {
            "request_id": self.request_id,
            "versions": self.versions,
            "steps": self.steps,
            "dialogue": list(dialogue),
            "total_ms": round((time.perf_counter() - self._started) * 1000, 1),
            "evidence_count": len(retrieved_context),
            "evidence_status": evidence_status,
            "disagreement": {
                "model_risk": risk,
                "effective_risk": safety["effective_risk"],
                "rules": [{"code": rule["code"], "message": rule["message"]} for rule in rules],
                "conflicts": [conflict["message"] for conflict in safety["conflicts"]],
            }
            if disagrees
            else None,
        }


class Orchestrator:
    def __init__(
        self,
        model,
        explanation_agent,
        recommendation_agent,
        memory_agent,
        feature_explainer=None,
        retrieval_agent=None,
        safety_guard=None,
        support_policy=None,
        what_if=None,
    ):
        self.model = model
        self.explainer = explanation_agent
        self.recommender = recommendation_agent
        self.memory = memory_agent
        self.feature_explainer = feature_explainer
        self.retriever = retrieval_agent
        self.safety_guard = safety_guard
        self.support_policy = support_policy
        self.what_if = what_if
        # Role split: the diagnosis agent runs the DL model, the advisor agent does RAG + KB
        # advice, and this class coordinates them and applies safety rules and the policy.
        self.diagnosis_agent = DiagnosisAgent(model, feature_explainer)
        self.advisor_agent = AdvisorAgent(retrieval_agent, recommendation_agent, explanation_agent)

    def _versions(self):
        """Version label of each traced component, so every step says what produced it."""
        model_version = getattr(self.model, "model_version", None)
        policy_version = None
        if self.support_policy is not None:
            policy_version = getattr(self.support_policy, "metadata", {}).get("version")
        retriever_version = getattr(self.retriever, "kb_source", None)
        return {
            "default": AGENT_VERSION,
            "risk_model": model_version,
            "feature_explainer": model_version,
            "retriever": retriever_version,
            "support_policy": policy_version,
        }

    def run(self, patient_data, request_id=None):
        log = RunLog(request_id, self._versions())
        patient_id = patient_data.get("patient_id") or getattr(self.memory, "new_patient_id", generate_patient_id)()
        assessment_id = f"assessment-{uuid4()}"
        diagnosis = self.diagnosis_agent.diagnose({**patient_data, "patient_id": patient_id}, log)
        prob, patient = diagnosis["probability"], diagnosis["patient"]
        patient = {**patient, "patient_id": patient_id}
        risk, prediction = diagnosis["risk"], diagnosis["prediction"]
        feature_explanation = diagnosis["feature_explanation"]
        memory_context = log.guard(
            "memory_search",
            lambda: self.memory.recall(patient, prob, risk, self.model.model_version),
            {
                "patient_id": patient_id,
                "status": "unavailable",
                "assessment_count": 0,
                "previous": None,
                "recent_assessments": [],
                "changes": [],
                "prediction_comparison": None,
            },
            detail=lambda value: (
                f"{value['assessment_count']} lần đánh giá trước của cùng mã hồ sơ"
            ),
            on_failure="không đọc được lịch sử của mã hồ sơ",
        )
        retrieved_context = self._retrieve(patient, risk, feature_explanation, log)

        status, safety, recommendation = self._advise(
            patient, prob, risk, retrieved_context, memory_context, feature_explanation, log
        )
        # Components that disagree talk first; a proposal such as "search wider" is acted on here.
        retrieved_context, status, safety, recommendation, dialogue, searched_wider = (
            self._negotiate(
                patient,
                prob,
                risk,
                feature_explanation,
                memory_context,
                (retrieved_context, status, safety, recommendation),
                log,
            )
        )
        policy = None
        if self.support_policy is not None:
            retrieved_context, status, safety, recommendation, policy = log.guard(
                "support_policy",
                lambda: self._choose_next_step(
                    patient,
                    prob,
                    risk,
                    feature_explanation,
                    memory_context,
                    (retrieved_context, status, safety, recommendation),
                    log,
                    retrieved_more=searched_wider,
                ),
                (retrieved_context, status, safety, recommendation, None),
                detail=lambda value: (
                    f"{len(value[4]['steps'])} bước, bước tiếp theo: {value[4]['next_step']}"
                    + (" (luật ghi đè)" if value[4]["overridden_by_rules"] else "")
                ),
                on_failure="giữ kết quả trước khi chạy policy",
            )
        override = self._stamp(self._override_messages(policy), log)

        what_if, unknown_input = log.guard(
            "what_if",
            lambda: self._counterfactuals(patient, safety),
            (None, None),
            detail=lambda value: (
                f"{len(value[0]['scenarios'])} kịch bản" if value[0] else "không áp dụng"
            ),
            on_failure="bỏ qua mô phỏng",
        )

        # Explained last so it sees the final evidence status and safety outcome.
        explanation = self.advisor_agent.explain(
            patient, prob, risk, feature_explanation, memory_context, safety, status, log
        )
        stored_id = log.guard(
            "memory_store",
            lambda: self.memory.store(
                patient,
                prob,
                risk,
                model_version=self.model.model_version,
                assessment_id=assessment_id,
                input_data=patient_data,
            ),
            None,
            detail=lambda value: "đã lưu hồ sơ",
            on_failure="không lưu hồ sơ",
        )

        if log.degraded:
            safety = {
                **safety,
                "disclaimers": [
                    *safety["disclaimers"],
                    "Một số thành phần gặp lỗi ("
                    + ", ".join(item["component"] for item in log.degraded)
                    + "); kết quả này chưa đầy đủ.",
                ],
            }

        return {
            "patient_id": patient_id,
            "assessment_id": assessment_id,
            "memory_saved": stored_id is not None,
            "probability": prob,
            "risk": risk,
            "prediction": prediction,
            "patient": patient,
            "feature_explanation": feature_explanation,
            "retrieved_context": retrieved_context,
            "evidence_status": status,
            "memory_context": memory_context,
            "safety": safety,
            "explanation": explanation,
            "recommendation": recommendation,
            "model": self.model.artifact_metadata,
            "policy": policy,
            "degraded": log.degraded,
            "trace": log.trace(risk, safety, retrieved_context, status, dialogue + override),
            "measurement_scales": measurement_scales(patient),
            "evidence_trail": evidence_trail(feature_explanation, retrieved_context),
            "what_if": what_if,
            "followup": build_followup(unknown_input),
        }

    @staticmethod
    def _stamp(messages, log):
        """Record where in the step trace each message was posted (`after_step` = steps so far)."""
        return [{**message, "after_step": len(log.steps)} for message in messages]

    @staticmethod
    def _override_messages(policy):
        """Dialogue for a policy overridden by the rules; never affects the result."""
        try:
            return override_exchange(policy)
        except Exception as exc:
            logger.warning("dialogue failed: %s", exc)
            return []

    def _negotiate(self, patient, prob, risk, feature_explanation, memory_context, current, log):
        """Let components that disagree exchange messages, and act on what they propose.

        The safety guard challenges whatever its conflict rules contradict. The one proposal
        that is carried out is the retriever's "search wider" (once): it changes the
        evidence, the recommendation and the citations. It cannot change the escalation:
        that comes from the base rules, which do not read the evidence. Returns the possibly
        updated state, the messages so far, and whether a wider search was run.
        """
        retrieved_context, status, safety, recommendation = current
        try:
            messages = self._stamp(
                conflict_exchanges(safety, retriever_available=self.retriever is not None), log
            )
        except Exception as exc:  # the dialogue is a record; losing it must not lose the result
            logger.warning("dialogue failed: %s", exc)
            return retrieved_context, status, safety, recommendation, [], False

        searched_wider = RETRIEVE_MORE in requested_actions(messages)
        if searched_wider:
            rule = next(m["rule"] for m in messages if m.get("action") == RETRIEVE_MORE)
            degraded_before = len(log.degraded)
            retrieved_context = self._retrieve(
                patient,
                risk,
                feature_explanation,
                log,
                broaden=True,
                previous=retrieved_context,
            )
            search_failed = len(log.degraded) > degraded_before
            status, safety, recommendation = self._advise(
                patient, prob, risk, retrieved_context, memory_context, feature_explanation, log
            )
            outcome = retrieval_outcome(
                len(retrieved_context), EVIDENCE_LABELS[status], rule, failed=search_failed
            )
            messages.extend(self._stamp([outcome], log))
        return retrieved_context, status, safety, recommendation, messages, searched_wider

    def _counterfactuals(self, patient, safety):
        """What-if scenarios and the most informative missing input.

        They must not distract from a dangerous measurement or a failed safety check. A high
        estimate alone is different: what would lower it is exactly what that person needs.
        """
        if self.what_if is None or (
            safety["escalation"] != "routine_followup" and not only_predicted(safety)
        ):
            return None, None
        result = self.what_if.scenarios(patient)
        cite = self.retriever.citation if self.retriever is not None else lambda _id: None
        for entry in (*result["scenarios"], result["combined"]):
            if entry is not None:
                entry["evidence"] = list(filter(None, map(cite, entry.pop("evidence_ids"))))
        return result, self.what_if.most_informative_unknown(patient)

    def _retrieve(self, patient, risk, feature_explanation, log, broaden=False, previous=()):
        """Evidence search; if it fails, keep the `previous` passages instead of losing them."""
        return self.advisor_agent.retrieve(
            patient, risk, feature_explanation, log, broaden=broaden, previous=previous
        )

    def _advise(
        self,
        patient,
        prob,
        risk,
        retrieved_context,
        memory_context,
        feature_explanation,
        log,
    ):
        """Safety rules then recommendation for the current evidence (rules never see the policy)."""
        status = evidence_status(retrieved_context)
        if self.safety_guard is None:
            safety = {
                "alerts": [],
                "rules": [],
                "conflicts": [],
                "effective_risk": risk,
                "escalation": "routine_followup",
                "confidence_score": 1.0,
                "confidence_label": "High",
                "disclaimers": [],
            }
        else:
            # A failed rule check must not read as "all clear": fail toward clinician review.
            safety = log.guard(
                "safety_guard",
                lambda: self.safety_guard.assess(patient, prob, risk, evidence_status=status),
                None,
                detail=lambda value: (
                    f"{len(value['rules'])} luật kích hoạt, hướng xử trí: "
                    f"{ESCALATION_LABELS[value['escalation']]}"
                ),
                on_failure="chỉ xét ngưỡng số đo, chuyển hướng sang bác sĩ đánh giá",
            )
            if safety is None:
                safety = self._unchecked_safety(patient, risk)
        recommendation = self.advisor_agent.recommend(
            patient, safety, retrieved_context, memory_context, feature_explanation, log
        )
        return status, safety, recommendation

    @staticmethod
    def _unchecked_safety(patient, risk):
        """Safety result when the guard failed: measured danger still counts, nothing is cleared."""
        outcome = measurement_outcome(patient, risk)
        return {
            **outcome,
            "alerts": [
                *outcome["alerts"],
                "Không kiểm tra được đầy đủ các luật an toàn; cần được bác sĩ đánh giá.",
            ],
            "confidence_score": 0.0,
            "confidence_label": "Low",
            "disclaimers": [],
        }

    def _choose_next_step(
        self,
        patient,
        prob,
        risk,
        feature_explanation,
        memory_context,
        current,
        log,
        retrieved_more=False,
    ):
        """Let the support policy pick the next step; only evidence retrieval is acted on here.

        The rules keep precedence: a policy answer below the rules' escalation
        is replaced by escalation.
        """
        retrieved_context, status, safety, recommendation = current
        steps = []
        tracker = StateTracker(risk, retrieved_more=retrieved_more)
        for _ in range(MAX_POLICY_STEPS):
            state = tracker.update(safety, status)
            decision = self.support_policy.decide(state)
            action = decision["action"]
            step = {"action": action, "state": list(state), "source": decision["source"]}
            steps.append(step)
            tracker.record(action)
            if action == "retrieve_more_evidence" and self.retriever is not None:
                retrieved_context = self._retrieve(
                    patient,
                    risk,
                    feature_explanation,
                    log,
                    broaden=True,
                    previous=retrieved_context,
                )
                status, safety, recommendation = self._advise(
                    patient,
                    prob,
                    risk,
                    retrieved_context,
                    memory_context,
                    feature_explanation,
                    log,
                )
                step["evidence_status_after"] = status
                continue
            break

        next_step = steps[-1]["action"]
        if next_step == "retrieve_more_evidence":  # no retriever configured
            next_step = "recommend_followup"
        overridden = (
            next_step in TERMINAL_ACTIONS
            and next_step != "escalate_to_clinician"
            and safety["escalation"] != "routine_followup"
        )
        if overridden:
            next_step = "escalate_to_clinician"
        policy = {
            "next_step": next_step,
            "overridden_by_rules": overridden,
            "steps": steps,
            "state_tracker": tracker.snapshot(),
            "q_values": decision["q_values"],
            "version": self.support_policy.metadata.get("version"),
            "feedback": self.support_policy.metadata.get("feedback", "simulated"),
        }
        return retrieved_context, status, safety, recommendation, policy
