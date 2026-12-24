export const SYMPTOM_QUESTIONS = [
  ["polyuria", "Đi tiểu nhiều"],
  ["polydipsia", "Khát nước nhiều"],
  ["sudden_weight_loss", "Sụt cân đột ngột"],
  ["weakness", "Mệt hoặc yếu sức"],
  ["polyphagia", "Ăn nhiều hoặc hay đói"],
  ["genital_thrush", "Nấm sinh dục (nếu bạn biết)"],
  ["visual_blurring", "Nhìn mờ"],
  ["itching", "Ngứa"],
  ["irritability", "Dễ cáu gắt"],
  ["delayed_healing", "Vết thương lâu lành"],
  ["partial_paresis", "Yếu hoặc liệt một phần cơ thể"],
  ["muscle_stiffness", "Cứng cơ"],
  ["alopecia", "Rụng tóc"],
  ["obesity", "Béo phì (theo thông tin bạn biết)"],
] as const;

export type SymptomKey = typeof SYMPTOM_QUESTIONS[number][0];
export type SymptomInput = Record<SymptomKey, boolean | null>;
export const EMPTY_SYMPTOMS = Object.fromEntries(SYMPTOM_QUESTIONS.map(([key]) => [key, null])) as SymptomInput;
