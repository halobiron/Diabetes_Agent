import type { Action, Measure } from "@/types/healthcare";

/**
 * Số người còn mắc trong `base` người giống bạn: áp mức giảm của nghiên cứu lên điểm mô hình.
 * Chỉ để hình dung: điểm mô hình là tỷ lệ đang mắc, còn nghiên cứu đo ca mắc mới.
 */
export function peopleAfter(probability: number, percent: number, base: number): number {
  return Math.round(probability * (1 - percent / 100) * base);
}

/** Tách việc có mức giảm đã công bố khỏi các việc khác. Lời của luật an toàn đã nằm ngay phía trên. */
export function splitActions(actions: Action[]): { measures: Measure[]; others: Action[] } {
  return {
    measures: actions.filter((action): action is Measure => action.effect !== null),
    others: actions.filter(({ effect, kind }) => effect === null && kind !== "safety"),
  };
}
