import type { PatientInput } from "@/types/healthcare";

// BMI là giá trị thay thế cho cặp số đo ở hồ sơ cũ. Tuổi và huyết áp luôn bắt buộc.
const FIELDS = [
  "sex", "height_cm", "weight_kg",
  "family_history", "high_chol", "chol_check", "stroke", "heart_disease_or_attack", "diff_walk",
  "phys_activity", "fruits", "veggies", "smoker", "heavy_alcohol_consump",
  "general_health", "mental_health_days", "physical_health_days",
  "any_healthcare", "no_doc_bc_cost", "education", "income",
] as const satisfies readonly (keyof PatientInput)[];

/** Mô hình chỉ báo thiếu những biến nó dùng. Người dùng có thể bổ sung cả các ô khác. */
export function missingFollowupFields(input: PatientInput) {
  return FIELDS.filter((field) => input[field] == null);
}
