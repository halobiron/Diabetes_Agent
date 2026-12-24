import type { MeasurementBand } from "@/types/healthcare";

/**
 * Mốc tham khảo dùng lúc nhập liệu, khi chưa có kết quả từ API.
 * Phải khớp `tools/patient_guidance.py`; tests/measurements.test.mjs so hai nơi với nhau.
 */
export const BMI_BANDS: MeasurementBand[] = [
  { min: null, max: 18.5, label: "Thiếu cân", tone: "warning" },
  { min: 18.5, max: 23, label: "Bình thường", tone: "success" },
  { min: 23, max: 25, label: "Thừa cân", tone: "warning" },
  { min: 25, max: 30, label: "Béo phì độ I", tone: "danger" },
  { min: 30, max: null, label: "Béo phì độ II", tone: "danger" },
];

export const BP_SCALE = {
  title: "Huyết áp tâm thu",
  unit: "mmHg",
  display_min: 60,
  display_max: 220,
  bands: [
    { min: null, max: 120, label: "Tâm thu dưới 120", tone: "neutral" },
    { min: 120, max: 130, label: "Tâm thu 120–129", tone: "warning" },
    { min: 130, max: 140, label: "Tâm thu 130–139", tone: "warning" },
    { min: 140, max: 180, label: "Tâm thu 140–179", tone: "danger" },
    { min: 180, max: null, label: "Tâm thu từ 180", tone: "danger" },
  ] satisfies MeasurementBand[] as MeasurementBand[],
};

export function bandOf(bands: MeasurementBand[], value: number): MeasurementBand | undefined {
  return bands.find((band) => (band.min === null || value >= band.min) && (band.max === null || value < band.max));
}

/** Số theo cách viết tiếng Việt: 26,1. */
export function vn(value: number, digits = 1): string {
  return value.toLocaleString("vi-VN", { maximumFractionDigits: digits });
}
