"use client";

import { ArrowLeft, Check, Loader2, Plus } from "lucide-react";
import { useEffect, useRef, useState, type ReactNode } from "react";

import { EDUCATION, GENERAL_HEALTH, HABITS, HISTORY } from "@/lib/choices";
import { bodyInputError, hasCompleteSymptoms } from "@/lib/profile-form";
import { EMPTY_SYMPTOMS, SYMPTOM_QUESTIONS } from "@/lib/symptoms";
import type { PatientInput } from "@/types/healthcare";

import { NumberField, Option, OptionalRange } from "./controls";
import { missingFollowupFields } from "./followup-fields";

/** Đủ để thấy ô vừa chọn đổi màu trước khi sang câu sau. */
const ADVANCE_MS = 220;
const YES_NO = [[true, "Có"], [false, "Không"]] as const;
const days = (value: number) => `${value}/30 ngày`;
const levels = (labels: readonly string[]) => labels.map((label, index) => [index + 1, label] as const);

type Question = { id: string; title: string; hint?: string; answered: boolean; body: ReactNode };

type Props = {
  input: PatientInput;
  pending: boolean;
  error: Error | null;
  onAnswer: (answer: PatientInput) => void;
};

/** Hỏi từng câu một. Câu bỏ qua vẫn là chưa trả lời, không đổi thành "Không". */
export function Followup({ input, pending, error, onAnswer }: Props) {
  const [open, setOpen] = useState(false);
  const [index, setIndex] = useState(0);
  const [answers, setAnswers] = useState(input);
  const title = useRef<HTMLHeadingElement>(null);

  // Nút vừa bấm biến mất khi đổi câu: đưa tiêu điểm tới câu hỏi mới, chỉ cuộn khi câu đó nằm ngoài màn hình.
  useEffect(() => {
    if (!open) return;
    title.current?.focus({ preventScroll: true });
    title.current?.scrollIntoView({ block: "nearest" });
  }, [open, index]);

  const change = (patch: Partial<PatientInput>) => setAnswers((current) => ({ ...current, ...patch }));
  const advance = () => window.setTimeout(() => setIndex((current) => (current === index ? Math.min(index + 1, questions.length - 1) : current)), ADVANCE_MS);

  const missing = missingFollowupFields(input);
  const questions: Question[] = [];

  /** Câu chỉ có một đáp án: chọn xong thì tự sang câu sau. */
  function askOne<K extends keyof PatientInput>(key: K & (typeof missing)[number], text: string, options: readonly (readonly [PatientInput[K], string])[], columns: string, hint?: string) {
    if (!missing.includes(key)) return;
    questions.push({
      id: key, title: text, hint, answered: answers[key] != null,
      body: <Choices options={options} value={answers[key]} columns={columns} onPick={(value) => { change({ [key]: value }); if (value != null) advance(); }} />,
    });
  }

  function askGroup<K extends string>(id: string, text: string, items: { key: K; label: string }[], values: Record<K, boolean | null>, set: (patch: Partial<Record<K, boolean | null>>) => void) {
    if (!items.length) return;
    const answered = items.some(({ key }) => values[key] != null);
    const [{ key, label }] = items;
    questions.push(items.length === 1
      ? { id, title: `${label}?`, answered, body: <Choices options={YES_NO} value={values[key]} columns="grid-cols-2" onPick={(value) => { set({ [key]: value } as Partial<Record<K, boolean | null>>); if (value != null) advance(); }} /> }
      : { id, title: text, hint: "Chọn mọi mục đúng với bạn.", answered, body: <Pills items={items} values={values} onChange={set} onNone={advance} /> });
  }

  if (missing.includes("height_cm") || missing.includes("weight_kg")) {
    questions.push({
      id: "body", title: "Số đo cơ thể của bạn", answered: missing.some((key) => (key === "height_cm" || key === "weight_kg") && answers[key] != null),
      body: (
        <div className="grid gap-4 md:grid-cols-2">
          {missing.includes("height_cm") ? <NumberField id="followup-height" label="Chiều cao" unit="cm" value={answers.height_cm} min={100} max={250} step={1} start={160} onChange={(height_cm) => change({ height_cm })} /> : null}
          {missing.includes("weight_kg") ? <NumberField id="followup-weight" label="Cân nặng" unit="kg" value={answers.weight_kg} min={20} max={300} step={0.5} start={60} onChange={(weight_kg) => change({ weight_kg })} /> : null}
        </div>
      ),
    });
  }
  askOne("sex", "Giới tính của bạn", [["female", "Nữ"], ["male", "Nam"]], "grid-cols-2");
  const symptoms = { ...EMPTY_SYMPTOMS, ...answers.symptoms };
  askGroup(
    "symptoms", "Gần đây bạn có triệu chứng nào?",
    SYMPTOM_QUESTIONS.filter(([key]) => input.symptoms?.[key] == null).map(([key, label]) => ({ key, label })),
    symptoms, (patch) => change({ symptoms: { ...symptoms, ...patch } }),
  );
  askGroup("history", "Bạn từng có bệnh hoặc khó khăn nào?", HISTORY.filter(({ key }) => missing.includes(key)), answers, change);
  askOne("chol_check", "Bạn đã từng kiểm tra cholesterol chưa?", [[true, "Rồi"], [false, "Chưa"]], "grid-cols-2");
  askOne("family_history", "Bố, mẹ, anh chị em ruột có ai mắc tiểu đường không?", YES_NO, "grid-cols-2", "Tính cả người đã mất. Không tính ông bà, cô chú, họ hàng.");
  askGroup("habits", "Thói quen nào đúng với bạn?", HABITS.filter(({ key }) => missing.includes(key)), answers, change);
  askOne("general_health", "Nhìn chung, sức khỏe của bạn thế nào?", levels(GENERAL_HEALTH), "grid-cols-2 md:grid-cols-5");
  if (missing.includes("mental_health_days") || missing.includes("physical_health_days")) {
    questions.push({
      id: "days", title: "Trong 30 ngày qua, bao nhiêu ngày bạn thấy không khỏe?", answered: missing.some((key) => (key === "mental_health_days" || key === "physical_health_days") && answers[key] != null),
      body: (
        <div className="grid gap-x-8 gap-y-3 md:grid-cols-2">
          {missing.includes("mental_health_days") ? <OptionalRange id="followup-mental-days" label="Về tinh thần" value={answers.mental_health_days} min={0} max={30} format={days} onChange={(mental_health_days) => change({ mental_health_days })} /> : null}
          {missing.includes("physical_health_days") ? <OptionalRange id="followup-physical-days" label="Về thể chất" value={answers.physical_health_days} min={0} max={30} format={days} onChange={(physical_health_days) => change({ physical_health_days })} /> : null}
        </div>
      ),
    });
  }
  askOne("any_healthcare", "Bạn có dễ đến được cơ sở y tế không?", YES_NO, "grid-cols-2");
  askOne("no_doc_bc_cost", "Bạn từng ngại đi khám vì chi phí không?", YES_NO, "grid-cols-2");
  askOne("education", "Trình độ học vấn của bạn", levels(EDUCATION), "grid-cols-2 md:grid-cols-3");
  askOne("income", "Thu nhập của bạn ở mức nào?", levels(["1", "2", "3", "4", "5", "6", "7", "8"]), "grid-cols-4 md:grid-cols-8", "1 là thấp nhất, 8 là cao nhất.");

  if (!questions.length) return null;
  const question = questions[index];
  const last = index === questions.length - 1;
  const answered = questions.some((item) => item.answered);
  const useSymptoms = questions.some(({ id }) => id === "symptoms") && hasCompleteSymptoms(answers) && (answers.age ?? 0) <= 90;
  const problem = bodyInputError(answers);

  return (
    <section className="card" aria-label="Câu hỏi bổ sung">
      <div className="flex items-center justify-between gap-4">
        {open ? (
          <div className="flex min-w-0 flex-1 items-center gap-3">
            <p className="whitespace-nowrap text-sm font-semibold tabular-nums text-muted">Câu {index + 1}/{questions.length}</p>
            <div aria-hidden="true" className="h-1.5 max-w-60 flex-1 overflow-hidden rounded-full bg-line">
              <div className="h-full rounded-full bg-primary transition-[width] duration-300" style={{ width: `${((index + 1) / questions.length) * 100}%` }} />
            </div>
          </div>
        ) : <h2 className="title-2">Còn {questions.length} câu chưa trả lời</h2>}
        <button type="button" className={open ? "btn-link" : "btn"} aria-expanded={open} onClick={() => setOpen(!open)}>{open ? "Thu gọn" : "Trả lời thêm"}</button>
      </div>

      {open ? (
        <fieldset disabled={pending} className="min-w-0">
          <div key={question.id} className="pop mt-4 md:min-h-[150px]">
            <h2 ref={title} tabIndex={-1} className="title-2 scroll-mb-72 scroll-mt-36 text-balance outline-none">{question.title}</h2>
            {question.hint ? <p className="text-sm text-muted">{question.hint}</p> : null}
            <div className="mt-4">{question.body}</div>
          </div>
          {problem ? <p role="alert" className="mt-4 text-high">{problem}</p> : null}
          {useSymptoms ? <p role="status" className="mt-4 text-sm text-muted">Kết quả mới sẽ được đánh giá theo triệu chứng.</p> : null}
          <div className="mt-6 flex flex-wrap items-center gap-3">
            {index ? <button type="button" className="btn-icon -ml-3" aria-label="Câu trước" onClick={() => setIndex(index - 1)}><ArrowLeft aria-hidden="true" className="icon" /></button> : null}
            <span className="mr-auto" />
            {last ? null : (
              <button type="button" className={`btn ${question.answered ? "btn-primary" : ""}`} onClick={() => setIndex(index + 1)}>{question.answered ? "Tiếp theo" : "Bỏ qua"}</button>
            )}
            {answered ? (
              <button type="button" className={`btn ${last ? "btn-primary" : "max-md:w-full"}`} disabled={!!problem} onClick={() => onAnswer(useSymptoms ? { ...answers, screening_mode: "symptoms" } : answers)}>
                {pending ? <Loader2 aria-hidden="true" className="icon animate-spin" /> : null}
                {pending ? "Đang tính lại" : "Cập nhật kết quả"}
              </button>
            ) : null}
          </div>
        </fieldset>
      ) : null}
      {error ? <p role="alert" className="mt-4 font-semibold text-high">{error.message} Các lựa chọn của bạn vẫn còn, hãy thử lại.</p> : null}
    </section>
  );
}

/** Chọn một; chạm lại ô đang chọn để bỏ. */
function Choices<T>({ options, value, columns, onPick }: { options: readonly (readonly [T, string])[]; value: T; columns: string; onPick: (value: T | null) => void }) {
  return (
    <div className={`grid gap-2.5 md:gap-3 ${columns}`}>
      {options.map(([option, label]) => <Option key={label} pressed={value === option} onClick={() => onPick(value === option ? null : option)}>{label}</Option>)}
    </div>
  );
}

/** Chọn nhiều. Mục không chọn chỉ thành "Không" khi người dùng xác nhận cả nhóm. */
function Pills<K extends string>({ items, values, onChange, onNone }: {
  items: { key: K; label: string }[];
  values: Record<K, boolean | null>;
  onChange: (patch: Partial<Record<K, boolean | null>>) => void;
  onNone: () => void;
}) {
  const complete = items.every(({ key }) => values[key] != null);
  const chosen = items.some(({ key }) => values[key] === true);
  const rest = complete ? null : false;
  return (
    <div className="flex flex-wrap gap-2.5">
      {items.map(({ key, label }) => {
        const pressed = values[key] === true;
        const Icon = pressed ? Check : Plus;
        return (
          <Option key={key} pressed={pressed} className="option-pill" onClick={() => onChange({ [key]: pressed ? (complete ? false : null) : true } as Partial<Record<K, boolean | null>>)}>
            <Icon aria-hidden="true" className="icon-sm" />{label}
          </Option>
        );
      })}
      <Option
        pressed={complete}
        className="option-pill option-unknown"
        onClick={() => {
          onChange(Object.fromEntries(items.map(({ key }) => [key, values[key] || rest])) as Partial<Record<K, boolean | null>>);
          if (!complete) onNone();
        }}
      >
        {chosen ? "Không có mục còn lại" : "Không có mục nào"}
      </Option>
    </div>
  );
}
