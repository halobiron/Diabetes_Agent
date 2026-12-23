import { Choice } from "./inputs";

const ANSWERS: Array<{ value: boolean | null; label: string }> = [
  { value: true, label: "Có" },
  { value: false, label: "Không" },
  { value: null, label: "Chưa rõ" },
];

export function familySummary(value: boolean | null) {
  return value == null ? "Chưa rõ" : value ? "Có người mắc tiểu đường" : "Không có ai mắc tiểu đường";
}

/**
 * Tách khỏi nhóm chọn nhiều ô: trong nhóm đó, chọn một ô thì các ô còn lại thành "Không",
 * nên câu này có thể bị ghi "Không" khi người dùng chưa hề trả lời.
 */
export function FamilyHistoryQuestion({ value, onChange }: { value: boolean | null; onChange: (value: boolean | null) => void }) {
  return (
    <fieldset className="min-w-0">
      <legend className="text-base font-bold">Bố, mẹ hoặc anh chị em ruột của bạn có ai từng được chẩn đoán tiểu đường không?</legend>
      <p className="mt-1 text-sm text-muted">Tính cả người đã mất. Không tính ông bà, cô chú, họ hàng.</p>
      <div className="mt-3 grid grid-cols-3 gap-2">
        {ANSWERS.map((answer) => (
          <Choice key={answer.label} active={value === answer.value} onClick={() => onChange(answer.value)}>{answer.label}</Choice>
        ))}
      </div>
    </fieldset>
  );
}
