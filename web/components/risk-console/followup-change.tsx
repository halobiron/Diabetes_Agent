import { ESCALATION_LABELS } from "@/lib/labels";
import type { PredictionResult } from "@/types/healthcare";

import { Say, Seal } from "./agents";

/** So kết quả trước và sau khi người dùng bổ sung câu trả lời. */
export function FollowupChange({ before, after }: { before: PredictionResult; after: PredictionResult }) {
  const delta = (after.probability - before.probability) * 100;
  const mood = delta < -0.05 ? "happy" : delta > 0.05 ? "worried" : "think";
  const line =
    delta < -0.05
      ? `Cảm ơn bạn! Nhờ thông tin này, xác suất giảm từ ${(before.probability * 100).toFixed(1)}% xuống ${(after.probability * 100).toFixed(1)}%.`
      : delta > 0.05
        ? `Cảm ơn bạn! Xác suất nhích lên từ ${(before.probability * 100).toFixed(1)}% thành ${(after.probability * 100).toFixed(1)}%. Cả đội đã tính lại mọi thứ bên dưới.`
        : `Cảm ơn bạn! Xác suất của mô hình vẫn quanh ${(after.probability * 100).toFixed(1)}%, nhưng cảnh báo và khuyến nghị bên dưới đã được tính lại.`;
  return (
    <section role="status" className="rise rounded-3xl border-2 border-borderSoft bg-panelMuted p-5 md:p-6">
      <Say id="mo" size={72} mood={mood} text={line} />
      <div className="mt-4 flex flex-wrap gap-x-3 gap-y-2 md:pl-[84px]">
        <Seal id="mo" tilt={-2}>Cảnh báo {before.safety.alerts.length} → {after.safety.alerts.length}</Seal>
        <Seal id="chung" tilt={2}>Bằng chứng {before.retrieved_context.length} → {after.retrieved_context.length}</Seal>
        <Seal id="luat" tilt={-1}>{ESCALATION_LABELS[after.safety.escalation]}</Seal>
      </div>
    </section>
  );
}
