import type { PredictionResult } from "@/types/healthcare";

/** Có luật về số đo huyết áp được kích hoạt, khác với cảnh báo chỉ dựa trên ước tính của mô hình. */
export function hasDangerousMeasurement(result: PredictionResult) {
  return (result.safety.rules ?? []).some((rule) => rule.category === "measurement" || rule.category === "low_measurement");
}
