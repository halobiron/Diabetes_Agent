import logging
import sys
import time
from concurrent.futures import Future, ThreadPoolExecutor
from pathlib import Path
from threading import Lock
from typing import Literal, Optional
from uuid import uuid4

from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi import Path as PathParameter
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, StrictBool, field_validator, model_validator

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from core.config import get_settings
from main import build_agent, build_symptom_agent
from tools.audit_logger import AuditLogger
from tools.what_if import ASKABLE_FIELDS

app = FastAPI(title="API hỗ trợ đánh giá nguy cơ sức khỏe")
settings = get_settings()
audit_logger = AuditLogger(settings.log_dir)
logger = logging.getLogger(__name__)
_agent_executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="agent-init")
_agent_future: Future | None = None
_agent_failed_at = 0.0
AGENT_RETRY_SECONDS = 15
_kb_ping_executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="kb-ping")
_kb_ping: Future | None = None
KB_PING_TIMEOUT = 2  # seconds; load balancers give /health about 5
_agent_lock = Lock()
_symptom_agent = None
_symptom_base = None


def _start_agent_initialization():
    """Initialize the model and retrieval index outside the server startup path.

    A failed start (Neo4j not up yet) is tried again later instead of staying failed until
    someone restarts the API.
    """
    global _agent_future
    with _agent_lock:
        failed = (
            _agent_future is not None
            and _agent_future.done()
            and _agent_future.exception() is not None
            and time.monotonic() - _agent_failed_at > AGENT_RETRY_SECONDS
        )
        if _agent_future is None or failed:
            _agent_future = _agent_executor.submit(build_agent)
            _agent_future.add_done_callback(_log_agent_initialization_failure)
        return _agent_future


def _log_agent_initialization_failure(future):
    global _agent_failed_at
    try:
        future.result()
    except Exception:
        _agent_failed_at = time.monotonic()
        logger.exception("Agent initialization failed")


@app.on_event("startup")
def initialize_agent_in_background():
    # Let Uvicorn bind Render's port immediately. Model download/index creation can
    # take a while on a fresh, ephemeral free instance.
    _start_agent_initialization()


def _get_agent():
    future = _start_agent_initialization()
    try:
        return future.result()
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail="Dịch vụ phân tích chưa sẵn sàng. Vui lòng thử lại sau ít phút.",
        ) from exc


def _get_symptom_agent():
    global _symptom_agent, _symptom_base
    base = _get_agent()
    with _agent_lock:
        if _symptom_agent is None or _symptom_base is not base:
            try:
                _symptom_agent = build_symptom_agent(base)
                _symptom_base = base
            except Exception as exc:
                raise HTTPException(
                    status_code=503, detail="Chưa nạp được mô hình triệu chứng."
                ) from exc
        return _symptom_agent


# Same limits as web/lib/profile-form.ts. The models were trained on adults only.
LIMITS = {
    "age": (18, 120, "Hệ thống chỉ đánh giá người từ 18 đến 120 tuổi."),
    "height_cm": (100, 250, "Chiều cao phải từ 100 đến 250 cm."),
    "weight_kg": (20, 300, "Cân nặng phải từ 20 đến 300 kg."),
    "bmi": (10, 80, "BMI phải từ 10 đến 80."),
    "bp": (
        40,
        260,
        "Huyết áp tâm thu phải từ 40 đến 260 mmHg. Hãy đo lại; nếu máy vẫn báo ngoài khoảng này"
        " hoặc người bệnh choáng, ngất, đau ngực, khó thở thì gọi 115 ngay.",
    ),
}
BMI_TOLERANCE = 0.5
KB_UNREADABLE = "Chưa đọc được cơ sở tri thức. Vui lòng thử lại sau."


def _limited(name, default):
    low, high, message = LIMITS[name]
    return Field(default, description=message, json_schema_extra={"minimum": low, "maximum": high})


@app.exception_handler(RequestValidationError)
def invalid_request(_request, exc):
    """Readable 422. The rejected value is not echoed: it is health data, and NaN breaks JSON."""
    errors = []
    for error in exc.errors():
        name = str(error["loc"][-1])
        message = {
            "missing": f"Thiếu trường {name}.",
            "extra_forbidden": f"Trường không được hỗ trợ: {name}.",
        }.get(error["type"], error["msg"].removeprefix("Value error, "))
        errors.append({"type": error["type"], "loc": list(error["loc"]), "msg": message})
    return JSONResponse(status_code=422, content={"detail": errors})


class SymptomAnswers(BaseModel):
    model_config = ConfigDict(extra="forbid")
    polyuria: Optional[StrictBool] = None
    polydipsia: Optional[StrictBool] = None
    sudden_weight_loss: Optional[StrictBool] = None
    weakness: Optional[StrictBool] = None
    polyphagia: Optional[StrictBool] = None
    genital_thrush: Optional[StrictBool] = None
    visual_blurring: Optional[StrictBool] = None
    itching: Optional[StrictBool] = None
    irritability: Optional[StrictBool] = None
    delayed_healing: Optional[StrictBool] = None
    partial_paresis: Optional[StrictBool] = None
    muscle_stiffness: Optional[StrictBool] = None
    alopecia: Optional[StrictBool] = None
    obesity: Optional[StrictBool] = None


class PatientRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")  # a misspelt field must not be dropped silently
    screening_mode: Literal["lifestyle", "symptoms"] = "lifestyle"
    symptoms: Optional[SymptomAnswers] = None
    patient_id: Optional[str] = Field(
        None, min_length=1, max_length=64, pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]*$"
    )
    age: int = _limited("age", ...)
    height_cm: Optional[float] = _limited("height_cm", None)
    weight_kg: Optional[float] = _limited("weight_kg", None)
    bmi: Optional[float] = _limited("bmi", None)
    bp: int = _limited("bp", ...)
    high_chol: Optional[bool] = None
    chol_check: Optional[bool] = None
    smoker: Optional[bool] = None
    stroke: Optional[bool] = None
    heart_disease_or_attack: Optional[bool] = None
    phys_activity: Optional[bool] = None
    fruits: Optional[bool] = None
    veggies: Optional[bool] = None
    heavy_alcohol_consump: Optional[bool] = None
    any_healthcare: Optional[bool] = None
    no_doc_bc_cost: Optional[bool] = None
    general_health: Optional[int] = Field(None, ge=1, le=5)
    mental_health_days: Optional[int] = Field(None, ge=0, le=30)
    physical_health_days: Optional[int] = Field(None, ge=0, le=30)
    diff_walk: Optional[bool] = None
    sex: Optional[str] = Field(None, pattern="^(female|male|0|1|f|m)$")
    education: Optional[int] = Field(None, ge=1, le=6)
    income: Optional[int] = Field(None, ge=1, le=8)
    # Optional yes/no inputs the patient declined to answer; the agent will not ask again.
    skipped_fields: list[str] = Field(default_factory=list, max_length=len(ASKABLE_FIELDS))

    @field_validator("patient_id", mode="before")
    @classmethod
    def normalize_patient_id(cls, value):
        return (value.strip() or None) if isinstance(value, str) else value

    @field_validator("sex", mode="before")
    @classmethod
    def normalize_sex(cls, value):
        return value.strip().lower() if isinstance(value, str) else value

    @field_validator(*LIMITS)
    @classmethod
    def within_limits(cls, value, info):
        low, high, message = LIMITS[info.field_name]
        if value is not None and not low <= value <= high:  # also false for NaN
            raise ValueError(message)
        return value

    @field_validator("skipped_fields")
    @classmethod
    def known_skipped_fields(cls, fields):
        unknown = sorted(set(fields) - set(ASKABLE_FIELDS))
        if unknown:
            raise ValueError(f"Trường không thể bỏ qua: {', '.join(unknown)}.")
        return fields

    @model_validator(mode="after")
    def require_body_measurements(self):
        if self.bmi is None and (self.height_cm is None or self.weight_kg is None):
            raise ValueError("Cần cung cấp BMI hoặc cả chiều cao và cân nặng.")
        if self.height_cm is not None and self.weight_kg is not None:
            low, high, _ = LIMITS["bmi"]
            measured = self.weight_kg / (self.height_cm / 100) ** 2
            if not low <= measured <= high:
                raise ValueError(
                    f"Chiều cao và cân nặng cho BMI {measured:.1f}, ngoài khoảng {low}–{high};"
                    " hãy kiểm tra lại hai số đo."
                )
            if self.bmi is not None and abs(self.bmi - measured) > BMI_TOLERANCE:
                raise ValueError(
                    f"BMI đã gửi ({self.bmi:g}) không khớp chiều cao và cân nặng ({measured:.1f});"
                    " hãy bỏ BMI hoặc sửa số đo."
                )
        if self.screening_mode == "symptoms":
            if self.symptoms is None or any(v is None for v in self.symptoms.model_dump().values()):
                raise ValueError(
                    "Cần trả lời Có/Không cho đủ 14 mục triệu chứng, hoặc chọn hồ sơ lối sống."
                )
            if self.age > 90:
                raise ValueError("Mô hình triệu chứng chỉ được khảo sát đến 90 tuổi.")
        return self


class ChatRequest(BaseModel):
    question: str = Field(..., min_length=2, max_length=500)
    n_results: int = Field(5, ge=1, le=10)


def _authorize(authorization: Optional[str] = Header(default=None)):
    if not settings.require_api_token:
        return
    if not settings.api_token:
        raise HTTPException(
            status_code=500, detail="Hệ thống yêu cầu mã truy cập API nhưng chưa được cấu hình."
        )
    expected = f"Bearer {settings.api_token}"
    if authorization != expected:
        raise HTTPException(status_code=401, detail="Không có quyền truy cập.")


def _kb_reachable(kb):
    """Ping the knowledge graph with a deadline; a ping still hanging is reused, not stacked."""
    global _kb_ping
    with _agent_lock:
        if _kb_ping is None or _kb_ping.done():
            _kb_ping = _kb_ping_executor.submit(kb.ping)
        ping = _kb_ping
    try:
        ping.result(timeout=KB_PING_TIMEOUT)
        return True
    except Exception:
        return False


def _service_status():
    """What the service can do right now, without waiting for it to start.

    The HTTP status stays 200: hosts use it to decide whether to restart this process, and a
    restart does not bring the database back.
    """
    future = _agent_future
    if future is None or not future.done():
        return {"status": "starting", "detail": "Đang khởi động dịch vụ phân tích."}
    if future.exception() is not None:
        return {"status": "unavailable", "detail": "Dịch vụ phân tích chưa khởi động được."}
    if not _kb_reachable(future.result().retriever.kb):
        return {"status": "degraded", "detail": "Không kết nối được cơ sở tri thức."}
    return {"status": "ok"}


@app.get("/health")
def health():
    return _service_status()


def _assess(patient):
    request_id = str(uuid4())
    agent = _get_symptom_agent() if patient.screening_mode == "symptoms" else _get_agent()
    result = agent.run(patient.model_dump(), request_id=request_id)
    audit_logger.log_decision(request_id, result["patient"], result)
    return request_id, result


def _summary(result):
    safety = result.get("safety", {})
    return {
        "patient_id": result["patient_id"],
        "assessment_id": result["assessment_id"],
        "memory_saved": result["memory_saved"],
        "risk": result["risk"],
        "probability": result["probability"],
        "confidence": safety.get("confidence_label"),
        "confidence_score": safety.get("confidence_score"),
        "escalation": safety.get("escalation"),
        "alerts": safety.get("alerts", []),
    }


@app.post("/predict")
def predict(patient: PatientRequest, _auth=Depends(_authorize)):
    return _assess(patient)[1]


@app.post("/predict/summary")
def predict_summary(patient: PatientRequest, _auth=Depends(_authorize)):
    return _summary(_assess(patient)[1])


@app.get("/history")
@app.get("/v1/history")
def history(
    limit: int = Query(25, ge=1, le=100),
    patient_id: Optional[str] = Query(
        None, min_length=1, max_length=64, pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]*$"
    ),
    _auth=Depends(_authorize),
):
    return {"records": _get_agent().memory.get_all(limit=limit, patient_id=patient_id)}


@app.get("/patients/{patient_id}")
@app.get("/v1/patients/{patient_id}")
def patient_profile(
    patient_id: str = PathParameter(
        min_length=1, max_length=64, pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]*$"
    ),
    _auth=Depends(_authorize),
):
    try:
        profile = _get_agent().memory.get_profile(patient_id)
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Failed to load patient profile")
        raise HTTPException(
            status_code=503, detail="Chưa đọc được hồ sơ. Vui lòng thử lại."
        ) from exc
    if profile is None:
        raise HTTPException(status_code=404, detail="Mã này chưa có hồ sơ đã lưu.")
    return profile


@app.get("/v1/health")
def health_v1():
    return {
        **_service_status(),
        "version": "v1",
        "auth_required": settings.require_api_token,
    }


@app.post("/v1/predict")
def predict_v1(patient: PatientRequest, _auth=Depends(_authorize)):
    request_id, result = _assess(patient)
    return {**result, "request_id": request_id}


@app.post("/v1/predict/summary")
def predict_summary_v1(patient: PatientRequest, _auth=Depends(_authorize)):
    request_id, result = _assess(patient)
    return {"request_id": request_id, **_summary(result)}


@app.post("/v1/chat")
def chat_v1(request: ChatRequest, _auth=Depends(_authorize)):
    """Answer a free-text question from the diabetes KB; returns citations and the retrieval trace."""
    retriever = _get_agent().retriever
    if retriever is None:
        raise HTTPException(status_code=503, detail="Chưa có cơ sở tri thức để trả lời.")
    return retriever.ask(request.question, n_results=request.n_results)


@app.get("/v1/kb")
def kb_overview(_auth=Depends(_authorize)):
    """The knowledge graph behind the RAG: entities, relations, corpus sizes and which store serves it."""
    retriever = _get_agent().retriever
    if retriever is None:
        raise HTTPException(status_code=503, detail="Chưa có cơ sở tri thức.")
    try:
        graph = retriever.kb.graph()
    except Exception as exc:
        logger.exception("Failed to read the knowledge graph")
        raise HTTPException(status_code=503, detail=KB_UNREADABLE) from exc
    return {
        "source": "neo4j",
        "neo4j_configured": bool(settings.neo4j_password),
        **graph,
    }


@app.get("/v1/kb/entities/{entity_id}")
def kb_entity(entity_id: str, _auth=Depends(_authorize)):
    """Relations touching one entity, each with the evidence passages and sources that support it."""
    retriever = _get_agent().retriever
    if retriever is None:
        raise HTTPException(status_code=503, detail="Chưa có cơ sở tri thức.")
    try:
        relations = retriever.kb.relations_with_evidence(entity_id, limit=60)
    except Exception as exc:
        logger.exception("Failed to read a knowledge graph entity")
        raise HTTPException(status_code=503, detail=KB_UNREADABLE) from exc
    return {"entity_id": entity_id, "relations": relations}
