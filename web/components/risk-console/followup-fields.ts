import type { AskableField, PredictionResult } from "@/types/healthcare";

const FOLLOWUP_FIELDS: { field: AskableField; feature: string; group: string }[] = [
  { field: "family_history", feature: "FamilyHistory", group: "Gia đình" },
  { field: "high_chol", feature: "HighChol", group: "Tiền sử bệnh" },
  { field: "stroke", feature: "Stroke", group: "Tiền sử bệnh" },
  { field: "heart_disease_or_attack", feature: "HeartDiseaseorAttack", group: "Tiền sử bệnh" },
  { field: "diff_walk", feature: "DiffWalk", group: "Tiền sử bệnh" },
  { field: "smoker", feature: "Smoker", group: "Thói quen" },
  { field: "phys_activity", feature: "PhysActivity", group: "Thói quen" },
  { field: "fruits", feature: "Fruits", group: "Thói quen" },
  { field: "veggies", feature: "Veggies", group: "Thói quen" },
  { field: "heavy_alcohol_consump", feature: "HvyAlcoholConsump", group: "Thói quen" },
];

export function missingFollowupFields(result: PredictionResult) {
  const missing = new Set(result.safety.defaulted_fields ?? []);
  return FOLLOWUP_FIELDS.filter(({ feature }) => missing.has(feature));
}
