import type { PredictionResult } from "@/types/healthcare";

import { vn } from "@/lib/measurements";

/** Hỏi lại số đo nằm ngoài khoảng kiểm tra đầu vào. Xác nhận chỉ ghi nhận câu trả lời, không bỏ cảnh báo. */
export function MeasurementCheck({ result, confirmed, onConfirm, onEdit }: { result: PredictionResult; confirmed: string[]; onConfirm: (signature: string) => void; onEdit: () => void }) {
  const { patient, safety } = result;
  const checks = (safety.confidence_reasons ?? []).flatMap(({ code }) => {
    // Gắn xác nhận với đúng số đo, để sửa số thì phải xác nhận lại.
    if (code === "bp_outside_check_range") return [{ signature: `${code}:${patient.bp}`, text: `huyết áp ${vn(patient.bp)} mmHg` }];
    if (code === "bmi_outside_check_range") {
      const size = patient.height_cm != null && patient.weight_kg != null ? ` (${vn(patient.height_cm)} cm, ${vn(patient.weight_kg)} kg)` : "";
      return [{ signature: `${code}:${patient.bmi}:${patient.height_cm}:${patient.weight_kg}`, text: `BMI ${vn(patient.bmi)}${size}` }];
    }
    return [];
  }).filter(({ signature }) => !confirmed.includes(signature));

  return checks.map(({ signature, text }) => (
    <section key={signature} className="card flex flex-wrap items-center justify-between gap-3">
      <div className="min-w-0 flex-[1_1_320px]">
        <h2 className="title-3">Kiểm tra lại giúp: {text}</h2>
        <p className="text-sm text-muted">Số này hiếm gặp, nên hệ thống hỏi lại để tránh gõ nhầm.</p>
      </div>
      <div className="flex gap-2">
        <button type="button" className="btn btn-sm" onClick={() => onConfirm(signature)}>Đúng số của tôi</button>
        <button type="button" className="btn btn-sm" onClick={onEdit}>Sửa</button>
      </div>
    </section>
  ));
}
