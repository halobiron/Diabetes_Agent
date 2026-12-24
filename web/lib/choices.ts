import type { AskableField } from "@/types/healthcare";

export type GroupKey = Exclude<AskableField, "family_history">;
export type GroupItem = { key: GroupKey; label: string; good?: boolean };

export const HISTORY: GroupItem[] = [
  { key: "high_chol", label: "Cholesterol cao" },
  { key: "stroke", label: "Từng bị đột quỵ" },
  { key: "heart_disease_or_attack", label: "Bệnh tim hoặc nhồi máu" },
  { key: "diff_walk", label: "Khó đi lại, leo cầu thang" },
];

export const HABITS: GroupItem[] = [
  { key: "phys_activity", label: "Vận động thường xuyên", good: true },
  { key: "fruits", label: "Ăn trái cây hằng ngày", good: true },
  { key: "veggies", label: "Ăn rau hằng ngày", good: true },
  { key: "smoker", label: "Hút thuốc" },
  { key: "heavy_alcohol_consump", label: "Uống nhiều rượu bia" },
];

export const GENERAL_HEALTH = ["Rất tốt", "Tốt", "Khá", "Trung bình", "Kém"];

/** Sáu bậc học vấn của BRFSS (EDUCA), bộ dữ liệu huấn luyện mô hình; vị trí + 1 là giá trị gửi đi. */
export const EDUCATION = ["Chưa đi học", "Lớp 1 đến 8", "Lớp 9 đến 11", "Tốt nghiệp THPT", "Trung cấp, cao đẳng", "Đại học trở lên"];
