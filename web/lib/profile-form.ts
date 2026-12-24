import type { AskableField, PatientInput } from "@/types/healthcare";

const outside = (value: number, min: number, max: number) => value < min || value > max;

/** BMI từ chiều cao và cân nặng; thiếu một trong hai thì lấy BMI đã lưu. */
function bmiOf({ height_cm: height, weight_kg: weight, bmi }: PatientInput): number | null {
  return height != null && weight != null ? weight / (height / 100) ** 2 : bmi ?? null;
}

function bmiError(form: PatientInput): string | null {
  const { height_cm: height, weight_kg: weight } = form;
  if (height != null && outside(height, 100, 250)) return "Chiều cao phải từ 100 đến 250 cm.";
  if (weight != null && outside(weight, 20, 300)) return "Cân nặng phải từ 20 đến 300 kg.";
  const bmi = bmiOf(form);
  if (bmi == null) return height == null ? "Bạn chưa nhập chiều cao." : "Bạn chưa nhập cân nặng.";
  if (!outside(bmi, 10, 80)) return null;
  return height != null && weight != null
    ? `Chiều cao và cân nặng cho BMI ${bmi.toFixed(1)}, không hợp lý. Hãy kiểm tra lại hai số đo.`
    : "BMI phải từ 10 đến 80.";
}

/** BMI để hiển thị; null khi số đo còn thiếu hoặc không hợp lệ. */
export function validBmi(form: PatientInput): number | null {
  return bmiError(form) ? null : bmiOf(form);
}

/** Lỗi đầu tiên của phần số đo cơ thể, cùng giới hạn với API; null khi đã đủ và hợp lệ. */
export function bodyInputError(form: PatientInput): string | null {
  const { age, bp } = form;
  if (age == null) return "Bạn chưa nhập tuổi.";
  if (!Number.isInteger(age) || outside(age, 0, 120)) return "Tuổi phải là số nguyên từ 18 đến 120.";
  if (age < 18) return "Hệ thống chỉ đánh giá người từ 18 tuổi. Trẻ em cần được bác sĩ nhi khoa đánh giá.";
  const error = bmiError(form);
  if (error) return error;
  if (bp == null) return "Bạn chưa nhập huyết áp tâm thu.";
  if (!Number.isInteger(bp) || outside(bp, 40, 260)) {
    return "Huyết áp tâm thu phải là số nguyên từ 40 đến 260 mmHg. Hãy đo lại; nếu máy vẫn báo ngoài khoảng này hoặc bạn choáng, ngất, đau ngực, khó thở thì gọi 115 ngay.";
  }
  return null;
}

/** Bước nhập liệu còn thiếu hoặc sai, theo thứ tự các bước; null khi gửi được. */
export function formProblem(form: PatientInput): { step: 0 | 1; message: string; ageLimit?: true } | null {
  const body = bodyInputError(form);
  if (body) return { step: 0, message: body };
  if (form.screening_mode !== "symptoms" || !hasCompleteSymptoms(form)) return null;
  return (form.age ?? 0) > 90
    ? { step: 1, message: "Mô hình triệu chứng chỉ dùng cho người đến 90 tuổi. Bạn có thể đánh giá theo sức khỏe và lối sống.", ageLimit: true }
    : null;
}

/** Nạp hồ sơ cũ nhưng giữ những gì vừa nhập: số đo mới không được bị số cũ ghi đè. */
export function mergeSavedProfile(blank: PatientInput, form: PatientInput, saved: PatientInput): PatientInput {
  const typed = Object.entries(form).filter(
    ([key, value]) => key !== "patient_id" && value != null && value !== blank[key as keyof PatientInput],
  );
  const merged: PatientInput = { ...blank, ...saved, ...Object.fromEntries(typed) };
  // Hồ sơ cũ có thể thiếu khóa. Giữ các triệu chứng đó ở trạng thái chưa trả lời.
  if (blank.symptoms) merged.symptoms = { ...blank.symptoms, ...merged.symptoms };
  return merged;
}

/** Chỉ chấm theo triệu chứng khi đã trả lời đủ và có ít nhất một câu "Có". */
export function hasCompleteSymptoms(form: PatientInput): boolean {
  const answers = Object.values(form.symptoms ?? {});
  return answers.includes(true) && answers.every((answer) => typeof answer === "boolean");
}

/**
 * Bỏ BMI đã lưu khi có đủ chiều cao và cân nặng, vì số cũ không còn khớp sau khi sửa.
 * Nếu bỏ trống triệu chứng hoặc không có triệu chứng, đánh giá theo sức khỏe và lối sống.
 */
export function assessmentInput(form: PatientInput): PatientInput {
  const input = { ...form };
  if (input.skipped_fields) input.skipped_fields = input.skipped_fields.filter((field) => input[field as AskableField] == null);
  if (input.height_cm != null && input.weight_kg != null) delete input.bmi;
  if (input.screening_mode === "symptoms" && !hasCompleteSymptoms(input)) input.screening_mode = "lifestyle";
  return input;
}
