import type { PatientInput } from "@/types/healthcare";

import { bandOf, BMI_BANDS, vn } from "./measurements";
import { validBmi } from "./profile-form";
import type { Figure, FigureLabel } from "./stage/stage";
import { SYMPTOM_QUESTIONS } from "./symptoms";

/** Hình người 3D của hồ sơ. */
export function figureOf(form: PatientInput): Figure {
  return {
    age: form.age,
    sex: form.sex === null ? null : form.sex === "male" ? "m" : "f",
    h: form.height_cm,
    w: form.weight_kg,
    bp: form.bp,
    gh: form.general_health,
    active: form.phys_activity,
    stroke: form.stroke,
    heart: form.heart_disease_or_attack,
    chol: form.high_chol,
    walk: form.diff_walk,
    fam: form.family_history,
    smoker: form.smoker,
    alcohol: form.heavy_alcohol_consump,
    fruits: form.fruits,
    veggies: form.veggies,
    sym: SYMPTOM_QUESTIONS.map(([key]) => key).filter((key) => form.symptoms?.[key] === true),
  };
}

/** Nhãn tuổi, huyết áp, BMI cạnh hình người; chỉ hiện số đã nhập và hợp lệ. */
export function measurementLabels(form: PatientInput): FigureLabel[] {
  const labels: FigureLabel[] = [];
  const bmi = validBmi(form);
  if (form.age != null && form.age >= 18 && form.age <= 120) labels.push({ id: "age", k: "Tuổi", v: String(form.age), at: "head", side: -1 });
  if (form.bp != null && form.bp >= 60) labels.push({ id: "bp", k: "Huyết áp", v: String(form.bp), at: "heart", side: 1, hot: form.bp >= 130 });
  if (bmi != null) labels.push({ id: "bmi", k: "BMI", v: vn(bmi), at: "belly", side: -1, hot: bandOf(BMI_BANDS, bmi)?.tone !== "success" });
  return labels;
}
