import type { PatientInput } from "@/types/healthcare";

import { HABITS, HISTORY, type GroupItem } from "./choices";
import { bandOf, BMI_BANDS, vn } from "./measurements";
import { validBmi } from "./profile-form";
import { SYMPTOM_QUESTIONS } from "./symptoms";

export type Mood = "neutral" | "happy" | "worried" | "think" | "talk" | "wave";
export type Reaction = { mood: Mood; text: string };

const UNKNOWN: Reaction = { mood: "think", text: "Chưa rõ cũng không sao, mình sẽ hỏi lại nếu cần." };

const any = (form: PatientInput, items: GroupItem[]) => items.some(({ key }) => form[key] === true);
const unanswered = (form: PatientInput, items: GroupItem[]) => items.every(({ key }) => form[key] === null);

/** Câu đáp của nhân vật sau khi một mục thay đổi; null khi không có gì để nói. */
export function reactTo(field: keyof PatientInput, form: PatientInput): Reaction | null {
  switch (field) {
    case "bp":
      if (form.bp == null || form.bp < 60 || form.bp > 260) return null;
      return form.bp >= 180
        ? { mood: "worried", text: "Số này rất cao. Bạn xem lại giúp mình đã nhập đúng chưa nhé." }
        : form.bp >= 130
          ? { mood: "think", text: "Huyết áp hơi cao, mình sẽ lưu ý điều này." }
          : { mood: "neutral", text: "Mình ghi nhận huyết áp rồi." };
    case "height_cm":
    case "weight_kg":
    case "bmi": {
      const bmi = validBmi(form);
      const band = bmi == null ? undefined : bandOf(BMI_BANDS, bmi);
      if (bmi == null || !band) return null;
      return band.tone === "success"
        ? { mood: "happy", text: `BMI ${vn(bmi)}, đang ở khoảng khỏe mạnh!` }
        : { mood: band.tone === "danger" ? "worried" : "think", text: `BMI ${vn(bmi)}: ${band.label}. Mình sẽ lưu ý điều này.` };
    }
    case "symptoms": {
      const count = SYMPTOM_QUESTIONS.filter(([key]) => form.symptoms?.[key] === true).length;
      const complete = SYMPTOM_QUESTIONS.every(([key]) => typeof form.symptoms?.[key] === "boolean");
      if (complete) {
        return count
          ? { mood: "think", text: `Tôi ghi nhận ${count} triệu chứng, các mục còn lại là không.` }
          : { mood: "happy", text: "Không có triệu chứng nào, vậy là tốt." };
      }
      if (form.screening_mode === "lifestyle") return { mood: "neutral", text: "Không sao, tôi sẽ đánh giá theo sức khỏe và lối sống." };
      return count ? { mood: "think", text: `Tôi ghi nhận ${count} triệu chứng.` } : null;
    }
    case "family_history":
      return form.family_history === null
        ? UNKNOWN
        : form.family_history
          ? { mood: "think", text: "Cảm ơn bạn, thông tin này giúp ước tính sát hơn." }
          : { mood: "happy", text: "Tôi ghi nhận rồi." };
    case "general_health":
      if (form.general_health == null) return null;
      return form.general_health <= 2
        ? { mood: "happy", text: "Nghe vui quá!" }
        : form.general_health === 3
          ? { mood: "neutral", text: "Mình ghi nhận rồi." }
          : { mood: "worried", text: "Mình hiểu rồi, cảm ơn bạn đã nói thật." };
  }
  if (HISTORY.some(({ key }) => key === field)) {
    if (unanswered(form, HISTORY)) return UNKNOWN;
    return any(form, HISTORY)
      ? { mood: "worried", text: "Cảm ơn bạn đã chia sẻ, tôi ghi lại cẩn thận." }
      : { mood: "happy", text: "Tốt quá, tôi ghi nhận rồi!" };
  }
  if (HABITS.some(({ key }) => key === field)) {
    if (unanswered(form, HABITS)) return UNKNOWN;
    if (any(form, HABITS.filter(({ good }) => !good))) return { mood: "think", text: "Mình ghi lại rồi, ta cùng cải thiện dần nhé." };
    return HABITS.filter(({ key, good }) => good && form[key]).length >= 2
      ? { mood: "happy", text: "Tuyệt vời, thói quen tốt đó!" }
      : { mood: "think", text: "Mình ghi nhận rồi nhé." };
  }
  return null;
}
