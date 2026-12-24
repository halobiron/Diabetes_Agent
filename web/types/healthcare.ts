import type { SymptomInput } from "@/lib/symptoms";

export type AskableField =
  | "family_history"
  | "high_chol"
  | "smoker"
  | "stroke"
  | "heart_disease_or_attack"
  | "phys_activity"
  | "fruits"
  | "veggies"
  | "heavy_alcohol_consump"
  | "diff_walk";

export type RiskLevel = "Low" | "Medium" | "High";

export type PatientInput = {
  screening_mode?: "lifestyle" | "symptoms";
  symptoms?: SymptomInput | null;
  patient_id?: string;
  /** null = chưa nhập; phải có trước khi gửi (xem bodyInputError). */
  age: number | null;
  height_cm: number | null;
  weight_kg: number | null;
  bmi?: number | null;
  bp: number | null;
  high_chol: boolean | null;
  chol_check: boolean | null;
  smoker: boolean | null;
  stroke: boolean | null;
  heart_disease_or_attack: boolean | null;
  phys_activity: boolean | null;
  fruits: boolean | null;
  veggies: boolean | null;
  heavy_alcohol_consump: boolean | null;
  any_healthcare: boolean | null;
  no_doc_bc_cost: boolean | null;
  general_health: number | null;
  mental_health_days: number | null;
  physical_health_days: number | null;
  diff_walk: boolean | null;
  /** Bố, mẹ hoặc anh chị em ruột mắc tiểu đường. */
  family_history: boolean | null;
  sex: "female" | "male" | null;
  education: number | null;
  income: number | null;
  skipped_fields?: string[];
};

export type PatientProfile = {
  patient_id: string;
  saved_at: string;
  input: PatientInput;
};

export type PreparedPatient = {
  height_cm: number | null;
  weight_kg: number | null;
  bmi: number;
  bp: number;
};

type FeatureImpact = {
  feature: string;
  value: number;
  impact: number;
  magnitude: number;
  defaulted: boolean;
};

export type FeatureExplanation = {
  method: string;
  features: FeatureImpact[];
};

type RuleResult = {
  code: string;
  name: string;
  category: "measurement" | "low_measurement" | "prediction" | "conflict";
  escalation: SafetyResult["escalation"] | null;
  message: string;
  basis: string;
  resolution?: string;
};

export type SafetyResult = {
  alerts: string[];
  rules: RuleResult[];
  conflicts: RuleResult[];
  effective_risk: "Low" | "Medium" | "High";
  escalation: "routine_followup" | "prompt_clinician_followup" | "urgent_clinician_review";
  confidence_score: number;
  /** Vắng mặt khi bước kiểm tra luật bị lỗi, cũng như `defaulted_fields`. */
  confidence_reasons?: {
    code: "defaulted_inputs" | "bp_outside_check_range" | "bmi_outside_check_range";
    fields: string[];
    penalty: number;
    message: string;
  }[];
  defaulted_fields?: string[];
  disclaimers: string[];
};

export type Citation = {
  evidence_id: string;
  text: string;
  source_title: string;
  publisher?: string | null;
  year?: number | null;
  url?: string | null;
  lang?: string | null;
};

export type RetrievedContext = Citation & {
  title: string;
  relevance: number;
  via: "semantic" | "graph+semantic";
  supports: string[];
  factors: string[];
};

export type EvidenceTrailItem = {
  feature: string;
  value: number | null;
  impact: number;
  evidence: (Citation & { relevance: number; supports: string[] })[];
};

type TraceStep = {
  component: string;
  status: "ok" | "degraded";
  ms: number;
  detail: string;
};

export type AgentMessage = {
  sender: string;
  receiver: string;
  performative: "challenge" | "accept" | "propose" | "inform";
  content: string;
  rule: string | null;
  /** Việc Orchestrator thực hiện theo đề xuất này (chỉ có ở `propose`). */
  action: string | null;
  /** Số bước đã ghi trong `trace.steps` lúc thông điệp được gửi; dùng để xen vào đúng chỗ. */
  after_step: number;
};

export type AgentTrace = {
  steps: TraceStep[];
  dialogue: AgentMessage[];
  total_ms: number;
  evidence_count: number;
  evidence_status: "none" | "limited" | "sufficient";
  disagreement: {
    model_risk: RiskLevel;
    effective_risk: RiskLevel;
    rules: { code: string; message: string }[];
  } | null;
};

/** Mức giảm nguy cơ mắc tiểu đường típ 2 do một nghiên cứu công bố; `percent_max` khi nguồn ghi một khoảng. */
type Effect = { percent: number; percent_max: number | null; per: string | null; study: string; citation: Citation };

/** Một việc trong danh sách agent soạn. `safety` là lời của luật an toàn. */
export type Action = { id: string | null; kind: "safety" | "advice" | "measure"; text: string; detail: string | null; effect: Effect | null };
export type Measure = Action & { id: string; effect: Effect };

export type ModelMetadata = {
  task?: "symptoms";
  /** high_min rỗng khi không ngưỡng nào đạt độ chính xác yêu cầu lúc huấn luyện; API khi đó dùng 0,7. */
  risk_bands: { low_max: number; high_min: number | null };
  /** Chỉ có ở nhánh lối sống: hiệu chỉnh theo kết quả xét nghiệm của NHANES. */
  adjustment?: { source: string; final_test: { source: string; roc_auc: number } };
  selected_model?: string;
  rows_total?: number;
  calibration?: string;
  metrics?: Record<string, { test?: { roc_auc: number } }>;
};

export type PredictionResult = {
  request_id: string;
  patient_id: string;
  memory_saved: boolean;
  memory_context: PatientMemory;
  probability: number;
  risk: RiskLevel;
  patient: PreparedPatient;
  feature_explanation: FeatureExplanation;
  retrieved_context: RetrievedContext[];
  safety: SafetyResult;
  evidence_trail: EvidenceTrailItem[];
  trace: AgentTrace;
  degraded: { component: string; error: string }[];
  explanation: string;
  actions: Action[];
  model: ModelMetadata;
  measurement_scales: MeasurementScale[];
};

export type ChangeGroup = "habit" | "body" | "medical" | "profile";
export type ChangeDirection = "better" | "worse" | "neutral";

export type AssessmentChange = {
  field: string;
  label: string;
  previous: string | number;
  current: string | number;
  unit: string | null;
  group: ChangeGroup;
  direction: ChangeDirection;
};

type AssessmentRecord = {
  id: string;
  /** Changes since the assessment right before this one; null for the very first one. */
  changes: AssessmentChange[] | null;
  metadata: {
    timestamp: string;
    probability: number;
    risk: RiskLevel;
    model_version?: string;
  };
};

export type PatientMemory = {
  status: "available" | "first_assessment" | "unavailable";
  assessment_count: number;
  previous: AssessmentRecord | null;
  recent_assessments: AssessmentRecord[];
  changes: AssessmentChange[];
  prediction_comparison: {
    /** null khi hai lần không cùng phiên bản mô hình. */
    probability_delta: number | null;
    current_model_version: string;
  } | null;
};

export type MeasurementBand = {
  min: number | null;
  max: number | null;
  label: string;
  tone: "neutral" | "success" | "warning" | "danger";
};

export type MeasurementScale = {
  key: string;
  title: string;
  unit: string;
  value: number | null;
  display_min: number;
  display_max: number;
  bands: MeasurementBand[];
  status: string;
  note: string;
  sources: { title: string; url: string }[];
};

export type ChatCitation = Citation & {
  title: string;
  relevance: number;
  final_score: number;
  via: "semantic" | "graph+semantic";
  supports: string[];
};

export type ChatTrace = {
  embedding_model: string;
  kb_source: string;
  passages_in_index: number;
  min_relevance: number;
  graph_factors: string[];
  graph_boost: number;
  vietnamese_boost: number;
  best_score?: number;
  passages_above_floor?: number;
  graph_linked?: number;
  /** Tên mô hình LLM đã viết câu trả lời, hoặc "extractive" khi ghép câu trích. */
  generation?: string;
};

export type ChatReply = {
  answer: string;
  citations: ChatCitation[];
  /** urgent: câu trả lời cố định cho tình huống nguy hiểm, không trích tài liệu. */
  status: "none" | "limited" | "sufficient" | "urgent";
  trace: ChatTrace;
};

export type KbEntity = {
  id: string;
  name: string;
  description: string | null;
  key: string | null;
  label: "Condition" | "RiskFactor" | "Test" | "Intervention" | string;
};

export type KbRelation = {
  from: string;
  to: string;
  type: string;
  evidence_count: number;
};

export type KbGraph = {
  entities: KbEntity[];
  relations: KbRelation[];
  evidence_count: number;
  source_count: number;
};

export type KbEvidenceRow = {
  relation: string;
  outgoing: boolean;
  other_id: string;
  other_name: string;
  evidence_id: string;
  evidence: string;
  source_title: string;
  publisher: string | null;
  year: number | null;
  url: string | null;
  lang?: string | null;
};

export type KbEntityDetail = { entity_id: string; relations: KbEvidenceRow[] };
