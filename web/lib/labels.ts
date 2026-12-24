import { GENERAL_HEALTH } from "./choices";
import { vn } from "./measurements";
import { SYMPTOM_QUESTIONS } from "./symptoms";

const FEATURE_LABELS: Record<string, string> = {
  ...Object.fromEntries(SYMPTOM_QUESTIONS),
  HighBP: "Tăng huyết áp",
  HighChol: "Cholesterol cao",
  CholCheck: "Đã kiểm tra cholesterol",
  BMI: "BMI",
  Smoker: "Hút thuốc",
  Stroke: "Tiền sử đột quỵ",
  HeartDiseaseorAttack: "Tiền sử bệnh tim",
  PhysActivity: "Vận động thể chất",
  Fruits: "Ăn trái cây",
  Veggies: "Ăn rau",
  HvyAlcoholConsump: "Uống nhiều rượu bia",
  AnyHealthcare: "Tiếp cận dịch vụ y tế",
  NoDocbcCost: "Rào cản chi phí",
  GenHlth: "Sức khỏe tổng quát",
  MentHlth: "Số ngày tinh thần kém",
  PhysHlth: "Số ngày thể chất kém",
  DiffWalk: "Khó khăn khi đi lại",
  FamilyHistory: "Gia đình có người mắc tiểu đường",
  Sex: "Giới tính",
  Age: "Tuổi",
  Education: "Trình độ học vấn",
  Income: "Mức thu nhập",
  age: "Tuổi",
};

const BINARY_FEATURES = new Set([
  ...SYMPTOM_QUESTIONS.map(([key]) => key),
  "HighBP",
  "HighChol",
  "CholCheck",
  "Smoker",
  "Stroke",
  "HeartDiseaseorAttack",
  "PhysActivity",
  "Fruits",
  "Veggies",
  "HvyAlcoholConsump",
  "AnyHealthcare",
  "NoDocbcCost",
  "DiffWalk",
  "FamilyHistory",
]);

export const ESCALATION_LABELS: Record<string, string> = {
  routine_followup: "Theo dõi định kỳ",
  prompt_clinician_followup: "Sớm khám bác sĩ",
  urgent_clinician_review: "Khám bác sĩ khẩn cấp",
};

export const RISK_COLORS: Record<string, string> = {
  Low: "#1b7a4b",
  Medium: "#d79a1e",
  High: "#b5382a",
};

/** Màu chữ của mức nguy cơ: vàng phải đậm hơn mới đọc được trên nền trắng. */
export const RISK_TEXT: Record<string, string> = { ...RISK_COLORS, Medium: "#85560a" };

export const RISK_LABELS: Record<string, string> = {
  Low: "Thấp", Medium: "Trung bình", High: "Cao",
};

export const EVIDENCE_LABELS: Record<string, string> = {
  none: "không có", limited: "hạn chế", sufficient: "đầy đủ",
};

export const METHOD_LABELS: Record<string, string> = {
  sensitivity: "Phân tích độ nhạy", none: "Chưa có",
};

export function featureLabel(feature: string) {
  return FEATURE_LABELS[feature] ?? feature;
}

/** Mô hình nhận tuổi theo 13 nhóm của BRFSS: 18–24, rồi mỗi nhóm 5 tuổi, nhóm cuối từ 80. */
function ageRange(group: number) {
  if (group <= 1) return "18–24";
  if (group >= 13) return "Từ 80";
  return `${15 + group * 5}–${19 + group * 5}`;
}

export function formatFeatureValue(feature: string, value: number) {
  if (BINARY_FEATURES.has(feature)) {
    return Math.round(value) === 1 ? "Có" : "Không";
  }
  if (feature === "Sex") {
    return Math.round(value) === 1 ? "Nam" : "Nữ";
  }
  if (feature === "GenHlth") {
    return GENERAL_HEALTH[Math.round(value) - 1] ?? String(value);
  }
  if (feature === "BMI") {
    return vn(value);
  }
  if (feature === "Age") return ageRange(Math.round(value));
  if (feature === "Education") return `${Math.round(value)}/6`;
  if (feature === "Income") return `${Math.round(value)}/8`;
  if (feature === "MentHlth" || feature === "PhysHlth") return `${Math.round(value)} ngày`;
  return vn(value, 2);
}

export function formatModelName(modelName?: string) {
  if (!modelName) return "Chưa rõ";
  if (modelName.startsWith("blend_mlp")) return "MLP + LightGBM";
  return modelName
    .split("_")
    .map((part) => part.charAt(0).toUpperCase() + part.slice(1))
    .join(" ");
}
