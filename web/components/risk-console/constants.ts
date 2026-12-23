import type { PatientInput } from "@/types/healthcare";
import { EMPTY_SYMPTOMS } from "@/lib/symptoms";

/** Mọi mục đều chưa trả lời: giá trị gợi ý sẽ bị gửi đi như câu trả lời thật. */
export const BLANK_INPUT: PatientInput = {
  screening_mode: "symptoms",
  symptoms: { ...EMPTY_SYMPTOMS },
  age: null,
  height_cm: null,
  weight_kg: null,
  bp: null,
  high_chol: null,
  chol_check: null,
  smoker: null,
  stroke: null,
  heart_disease_or_attack: null,
  phys_activity: null,
  fruits: null,
  veggies: null,
  heavy_alcohol_consump: null,
  any_healthcare: null,
  no_doc_bc_cost: null,
  general_health: null,
  mental_health_days: null,
  physical_health_days: null,
  diff_walk: null,
  family_history: null,
  sex: null,
  education: null,
  income: null,
};
