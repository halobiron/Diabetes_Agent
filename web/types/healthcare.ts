import type { SymptomInput } from "@/lib/symptoms";

export const ASKABLE_FIELDS = [
  "high_chol",
  "smoker",
  "stroke",
  "heart_disease_or_attack",
  "phys_activity",
  "fruits",
  "veggies",
  "heavy_alcohol_consump",
  "diff_walk",
] as const;
export type AskableField = (typeof ASKABLE_FIELDS)[number];

export type RiskLevel = "Low" | "Medium" | "High";

export type PatientInput = {
  screening_mode?: "lifestyle" | "symptoms";
  symptoms?: SymptomInput | null;
  patient_id?: string;
  age: number;
  height_cm: number | null;
  weight_kg: number | null;
  bmi?: number | null;
  bp: number;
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
  sex: "female" | "male" | null;
  education: number | null;
  income: number | null;
  skipped_fields?: string[];
};

export type PatientProfile = {
  patient_id: string;
  assessment_id: string;
  saved_at: string;
  input: PatientInput;
};

export type PreparedPatient = {
  patient_id?: string;
  age: number;
  height_cm: number | null;
  weight_kg: number | null;
  bmi: number;
  bp: number;
  high_bp?: number;
  age_bucket?: number;
  sex?: number;
};

export type FeatureImpact = {
  feature: string;
  value: number;
  impact: number;
  direction: string;
  magnitude: number;
  defaulted?: boolean;
};

export type FeatureExplanation = {
  method: string;
  method_note?: string;
  features: FeatureImpact[];
  inputs_not_in_model?: string[];
};

export type RuleResult = {
  code: string;
  name: string;
  category: "measurement" | "prediction" | "data_quality" | "conflict";
  priority: number;
  escalation: SafetyResult["escalation"] | null;
  message: string;
  basis: string;
  resolution?: string;
};

export type SupportPolicyResult = {
  next_step:
    | "retrieve_more_evidence"
    | "recommend_routine"
    | "recommend_followup"
    | "escalate_to_clinician";
  overridden_by_rules: boolean;
  steps: { action: string; state: number[]; source: string; evidence_status_after?: string }[];
  state_tracker?: {
    risk: string;
    evidence: string;
    retrieved_more: boolean;
    actions: string[];
  };
  q_values: Record<string, number> | null;
  version: string | null;
  feedback: string;
};

export type SafetyResult = {
  alerts: string[];
  rules: RuleResult[];
  conflicts: RuleResult[];
  effective_risk: "Low" | "Medium" | "High";
  escalation: "routine_followup" | "prompt_clinician_followup" | "urgent_clinician_review";
  confidence_score: number;
  confidence_label: "Low" | "Medium" | "High";
  confidence_note?: string;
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

export type TraceStep = {
  request_id?: string;
  /** Agent thực hiện bước này (diagnosis, advisor, memory hoặc orchestrator). */
  agent?: string;
  version?: string | null;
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
  after_step?: number | null;
};

export type AgentTrace = {
  request_id?: string;
  versions?: Record<string, string | null>;
  steps: TraceStep[];
  dialogue?: AgentMessage[];
  total_ms: number;
  evidence_count: number;
  evidence_status: "none" | "limited" | "sufficient";
  disagreement: {
    model_risk: RiskLevel;
    effective_risk: RiskLevel;
    rules: { code: string; message: string }[];
    conflicts: string[];
  } | null;
};

export type WhatIfScenario = {
  key: string;
  label: string;
  probability_after: number;
  change: number;
  risk_after: RiskLevel;
  evidence: Citation[];
};

export type WhatIfResult = {
  probability_before: number;
  scenarios: WhatIfScenario[];
  combined: WhatIfScenario | null;
};

export type SimilarCase = {
  metadata: {
    timestamp?: string;
    risk?: RiskLevel;
    probability?: number;
    age?: number;
    bmi?: number;
    bp?: number;
    outcome_confirmed?: boolean;
  };
  distance: number;
};

export type EvalMetrics = {
  roc_auc?: number;
  average_precision?: number;
  brier_score?: number;
  f1?: number;
  selected_threshold?: number;
  [key: string]: unknown;
};

export type ModelMetrics = {
  cv?: { roc_auc_mean?: number; roc_auc_std?: number };
  tuning?: { best_params?: Record<string, unknown>; cv_roc_auc?: number };
  validation?: EvalMetrics;
  test?: EvalMetrics;
};

export type ModelMetadata = {
  task?: "symptoms";
  source?: string;
  scope?: string;
  risk_bands?: { low_max: number; high_min: number };
  selected_model?: string;
  rows_total?: number;
  calibration?: string;
  dataset_slug?: string;
  selection_method?: string;
  metrics?: Record<string, ModelMetrics>;
};

export type PredictionResult = {
  patient_id?: string;
  assessment_id?: string;
  memory_saved?: boolean;
  memory_context?: PatientMemory;
  request_id?: string;
  probability: number;
  risk: RiskLevel;
  patient: PreparedPatient;
  feature_explanation: FeatureExplanation;
  retrieved_context: RetrievedContext[];
  similar_cases: SimilarCase[];
  safety: SafetyResult;
  policy?: SupportPolicyResult | null;
  evidence_trail?: EvidenceTrailItem[];
  what_if?: WhatIfResult | null;
  trace?: AgentTrace;
  degraded?: { component: string; error: string }[];
  explanation: string;
  recommendation: string;
  model?: ModelMetadata;
  measurement_scales?: MeasurementScale[];
  followup?: FollowupQuestion | null;
};

export type ChangeGroup = "habit" | "body" | "medical" | "profile";
export type ChangeDirection = "better" | "worse" | "neutral";

export type AssessmentChange = {
  field: string;
  label?: string;
  previous: string | number;
  current: string | number;
  unit: string | null;
  delta?: number | null;
  group?: ChangeGroup;
  direction?: ChangeDirection;
};

export type AssessmentRecord = {
  id: string;
  summary: string;
  /** Changes since the assessment right before this one; null for the very first one. */
  changes?: AssessmentChange[] | null;
  metadata: {
    patient_id?: string;
    assessment_id?: string;
    timestamp: string;
    model_version?: string;
    outcome_confirmed: boolean;
    age: number;
    bmi: number;
    bp: number;
    weight_kg?: number;
    height_cm?: number;
    probability: number;
    risk: RiskLevel;
  };
};

export type PatientMemory = {
  patient_id: string;
  status: "available" | "first_assessment" | "unavailable";
  assessment_count: number;
  previous: AssessmentRecord | null;
  recent_assessments: AssessmentRecord[];
  changes: AssessmentChange[];
  prediction_comparison: {
    comparable: boolean;
    probability_delta: number | null;
    previous_model_version: string | null;
    current_model_version: string | null;
    previous_probability: number | null;
    current_probability: number;
    previous_risk: RiskLevel | null;
    current_risk: RiskLevel;
    note: string;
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
  tone: MeasurementBand["tone"];
  note: string;
  sources: { title: string; url: string }[];
};

export type FollowupQuestion = {
  id: string;
  kind: "risk_factor";
  source: "model_sensitivity";
  /** Request field a risk_factor question fills in. */
  field: AskableField;
  question: string;
  reason: string;
  model_note: string;
};

export type ChatCitation = Citation & {
  title: string;
  relevance: number;
  final_score: number;
  via: "semantic" | "graph+semantic";
  supports: string[];
};

export type ChatTrace = {
  question: string;
  embedding_model: string;
  kb_source: string;
  passages_in_index: number;
  min_relevance: number;
  graph_factors: string[];
  graph_boost: number;
  best_score?: number;
  passages_above_floor?: number;
  graph_linked?: number;
};

export type ChatReply = {
  answer: string;
  citations: ChatCitation[];
  status: "none" | "limited" | "sufficient";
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
  source: "neo4j" | "file";
  neo4j_configured: boolean;
  version: string | null;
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
  section: string | null;
  source_id: string;
  source_title: string;
  publisher: string | null;
  year: number | null;
  url: string | null;
  lang?: string | null;
};

export type KbEntityDetail = { entity_id: string; relations: KbEvidenceRow[] };
