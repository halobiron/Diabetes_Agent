"use client";

import clsx from "clsx";
import { ArrowLeft, ArrowRight, Loader2, Pencil, Sparkles } from "lucide-react";
import { useState, type ReactNode } from "react";

import type { PatientInput } from "@/types/healthcare";
import { bodyInputError, hasNoSymptoms, validBmi } from "@/lib/profile-form";
import { symptomInputError, SYMPTOM_QUESTIONS } from "@/lib/symptoms";

import { Avatar, CAST, Say, type CastId, type Mood } from "./agents";
import { FamilyHistoryQuestion, familySummary } from "./family-history";
import { ChipGroup, HABITS, HISTORY, type GroupItem } from "./grouped-choices";
import { SliderField, Toggle } from "./form-controls";
import { Choice, Stepper } from "./inputs";
import type { PatientFieldChange } from "./types";
import { ProfileField, type ProfileLookupState } from "./profile-field";
import { SymptomQuestions } from "./symptom-questions";

type Props = {
  initialStep?: string | null;
  form: PatientInput;
  isPending: boolean;
  error: Error | null;
  hasResult: boolean;
  onSubmit: () => void;
  onFieldChange: PatientFieldChange;
  onCancel: () => void;
  profileLookup: ProfileLookupState;
  onLoadProfile: () => Promise<boolean>;
};

type Reaction = { mood: Mood; text: string };
type Ctx = { form: PatientInput; set: PatientFieldChange; answer: (reaction: Reaction | null) => void };

type Step = {
  id: string;
  cast: CastId;
  ask: string;
  body: (c: Ctx) => ReactNode;
  summary: (f: PatientInput) => string;
  /** Dòng thứ hai trong phần xem lại, khi một bước hỏi hai việc khác nhau. */
  secondSummary?: { label: string; text: (f: PatientInput) => string };
  label: string;
};

const GENERAL_HEALTH = ["Rất tốt", "Tốt", "Khá", "Trung bình", "Kém"];

function groupSummary(f: PatientInput, items: GroupItem[], none: string) {
  if (items.every((i) => f[i.key] === null)) return "Chưa rõ";
  const on = items.filter((i) => f[i.key] === true).map((i) => i.label);
  return on.length ? on.join(", ") : none;
}

/** Hồ sơ cũ chỉ có BMI. Ô nhập vẫn còn khi người dùng xóa số để gõ lại (null). */
function usesSavedBmi(form: PatientInput) {
  return (form.height_cm == null || form.weight_kg == null) && form.bmi !== undefined;
}

function bmiReaction(bmi: number): Reaction {
  if (bmi < 18.5) return { mood: "think", text: `BMI của bạn khoảng ${bmi.toFixed(1)}, hơi thấp cân.` };
  if (bmi < 23) return { mood: "happy", text: `BMI ${bmi.toFixed(1)}, đẹp lắm, đang ở mức bình thường!` };
  if (bmi < 25) return { mood: "think", text: `BMI ${bmi.toFixed(1)}, hơi thừa cân một chút.` };
  return { mood: "worried", text: `BMI ${bmi.toFixed(1)}, ở mức thừa cân. Mình sẽ lưu ý điều này.` };
}

const STEPS: Step[] = [
  {
    id: "body",
    cast: "tiep",
    label: "Số đo cơ thể",
    ask: "Chào bạn, mình là Bé Tiếp! Cho mình xin vài số đo cơ bản của bạn nhé. Mình sẽ tự tính BMI giúp bạn.",
    summary: (f) => bodyInputError(f) ?? `${f.age} tuổi, ${f.sex == null ? "chưa rõ giới tính" : f.sex === "male" ? "nam" : "nữ"}, ${f.height_cm != null && f.weight_kg != null ? `${f.height_cm} cm, ${f.weight_kg} kg` : `BMI ${f.bmi}`}, huyết áp ${f.bp}`,
    body: ({ form, set }) => (
      <div className="space-y-5">
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <Stepper label="Tuổi" unit="tuổi" value={form.age} min={18} max={120} step={1} start={40} onChange={(v) => set("age", v)} />
          <div>
            <div className="field-label mb-1.5">Giới tính</div>
            <div className="grid h-16 grid-cols-2 gap-2">
              <Choice active={form.sex === "female"} onClick={() => set("sex", "female")}>Nữ</Choice>
              <Choice active={form.sex === "male"} onClick={() => set("sex", "male")}>Nam</Choice>
            </div>
          </div>
          <Stepper label="Chiều cao" unit="cm" value={form.height_cm} min={100} max={250} step={1} start={160} onChange={(v) => set("height_cm", v)} />
          <Stepper label="Cân nặng" unit="kg" value={form.weight_kg} min={20} max={300} step={0.5} start={60} onChange={(v) => set("weight_kg", v)} />
        </div>
        {usesSavedBmi(form) ? (
          <div className="space-y-2">
            <Stepper label="BMI đã lưu" unit="kg/m²" value={form.bmi ?? null} min={10} max={80} step={0.1} start={22} onChange={(v) => set("bmi", v)} />
            <p className="text-sm text-muted">Hồ sơ cũ chỉ có BMI. Có thể cập nhật BMI hoặc bổ sung chiều cao và cân nặng thực tế.</p>
          </div>
        ) : null}
        <Stepper label="Huyết áp tâm thu (số trên)" unit="mmHg" value={form.bp} min={40} max={260} step={5} start={120} onChange={(v) => set("bp", v)} />
        <div className="flex items-baseline justify-between rounded-2xl bg-canvas px-5 py-3">
          <span className="text-sm text-muted">{usesSavedBmi(form) ? "BMI đã lưu" : "BMI tự tính"}</span>
          <strong className="text-3xl tabular-nums">{validBmi(form)?.toFixed(1) ?? "—"}</strong>
        </div>
      </div>
    ),
  },
  {
    id: "symptoms",
    cast: "mo",
    label: "Triệu chứng",
    ask: "Mình là Ông Mô. Chọn triệu chứng bạn đang gặp (nếu có), hoặc chuyển sang Chỉ lối sống.",
    summary: (f) => f.screening_mode !== "symptoms" ? "Chỉ dùng hồ sơ lối sống" : hasNoSymptoms(f) ? "Không có triệu chứng, đánh giá theo lối sống" : `${SYMPTOM_QUESTIONS.filter(([key]) => typeof f.symptoms?.[key] === "boolean").length}/${SYMPTOM_QUESTIONS.length} mục đã trả lời`,
    body: ({ form, set }) => <SymptomQuestions form={form} set={set} />,
  },
  {
    id: "history",
    cast: "luat",
    label: "Tiền sử bệnh",
    ask: "Mình là Chú Luật, phụ trách an toàn. Bạn có điều nào sau đây không? Chọn hết những điều đúng với bạn. Bên dưới mình hỏi thêm một câu về gia đình.",
    summary: (f) => groupSummary(f, HISTORY, "Không có điều nào"),
    secondSummary: { label: "Tiền sử gia đình", text: (f) => familySummary(f.family_history) },
    body: ({ form, set, answer }) => (
      <div className="space-y-6">
        <ChipGroup
          items={HISTORY}
          form={form}
          set={set}
          noneLabel="Không có điều nào"
          onChange={(next) => {
            const any = HISTORY.some((i) => next[i.key] === true);
            const none = HISTORY.every((i) => next[i.key] === false);
            const unknown = HISTORY.every((i) => next[i.key] === null);
            answer(
              any
                ? { mood: "worried", text: "Cảm ơn bạn đã chia sẻ, mình ghi lại cẩn thận." }
                : none
                  ? { mood: "happy", text: "Tốt quá, mình ghi nhận rồi!" }
                  : unknown
                    ? { mood: "think", text: "Chưa rõ cũng không sao, mình sẽ hỏi lại nếu cần." }
                    : null,
            );
          }}
        />
        <div className="border-t border-borderSoft pt-5">
          <FamilyHistoryQuestion
            value={form.family_history}
            onChange={(value) => {
              set("family_history", value);
              answer(value ? { mood: "think", text: "Cảm ơn bạn, thông tin này giúp ước tính sát hơn." } : null);
            }}
          />
        </div>
      </div>
    ),
  },
  {
    id: "habits",
    cast: "goi",
    label: "Thói quen",
    ask: "Mình là Bạn Gợi! Còn thói quen hằng ngày thì sao? Chọn những điều đúng với bạn.",
    summary: (f) => groupSummary(f, HABITS, "Không có điều nào"),
    body: ({ form, set, answer }) => (
      <ChipGroup
        items={HABITS}
        form={form}
        set={set}
        noneLabel="Không có điều nào"
        onChange={(next) => {
          const bad = HABITS.filter((i) => !i.good && next[i.key] === true).length;
          const good = HABITS.filter((i) => i.good && next[i.key] === true).length;
          const unknown = HABITS.every((i) => next[i.key] === null);
          answer(
            unknown
              ? { mood: "think", text: "Chưa rõ cũng không sao, mình sẽ hỏi lại nếu cần." }
              : bad > 0
                ? { mood: "think", text: "Mình ghi lại rồi, ta cùng cải thiện dần nhé." }
                : good >= 2
                  ? { mood: "happy", text: "Tuyệt vời, thói quen tốt đó!" }
                  : { mood: "think", text: "Mình ghi nhận rồi nhé." },
          );
        }}
      />
    ),
  },
  {
    id: "feel",
    cast: "chung",
    label: "Cảm nhận chung",
    ask: "Mình là Cô Chứng. Nhìn chung bạn thấy sức khỏe mình thế nào? Phần còn lại không bắt buộc.",
    summary: (f) => [
      f.general_health == null ? null : `Sức khỏe chung: ${GENERAL_HEALTH[f.general_health - 1]}`,
      f.mental_health_days == null ? null : `tinh thần kém ${f.mental_health_days} ngày`,
      f.physical_health_days == null ? null : `thể chất kém ${f.physical_health_days} ngày`,
    ].filter(Boolean).join(", ") || "Chưa rõ",
    body: ({ form, set, answer }) => (
      <div className="space-y-5">
        <div className="grid grid-cols-5 gap-2">
          {GENERAL_HEALTH.map((label, i) => (
            <button
              key={label}
              type="button"
              aria-pressed={form.general_health === i + 1}
              onClick={() => {
                set("general_health", i + 1);
                answer(i <= 1 ? { mood: "happy", text: "Nghe vui quá!" } : i === 2 ? null : { mood: "worried", text: "Mình hiểu rồi, cảm ơn bạn đã nói thật." });
              }}
              className={clsx(
                "choice flex min-h-20 flex-col items-center justify-center rounded-2xl border-2 px-1 text-center text-xs font-bold sm:text-base",
                form.general_health === i + 1 ? "border-info bg-infoSoft text-info" : "border-borderSoft bg-panel text-ink hover:border-info/50",
              )}
            >
              <span className="text-2xl tabular-nums">{i + 1}</span>
              {label}
            </button>
          ))}
        </div>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <SliderField label="Ngày tinh thần kém (30 ngày qua)" min={0} max={30} value={form.mental_health_days} valueLabel={`${form.mental_health_days}/30`} onChange={(v) => set("mental_health_days", v)} />
          <SliderField label="Ngày thể chất kém (30 ngày qua)" min={0} max={30} value={form.physical_health_days} valueLabel={`${form.physical_health_days}/30`} onChange={(v) => set("physical_health_days", v)} />
        </div>
        <details className="group rounded-2xl border-2 border-borderSoft">
          <summary className="flex min-h-12 cursor-pointer list-none items-center justify-between px-4 text-base font-semibold [&::-webkit-details-marker]:hidden">
            Hoàn cảnh xã hội và tiếp cận y tế (không bắt buộc)
            <span aria-hidden="true" className="text-muted group-open:hidden">+</span>
            <span aria-hidden="true" className="hidden text-muted group-open:inline">−</span>
          </summary>
          <div className="grid gap-4 border-t border-borderSoft p-4">
            <Toggle label="Dễ đến được cơ sở y tế" checked={form.any_healthcare} onChange={(v) => set("any_healthcare", v)} />
            <Toggle label="Từng ngại đi khám vì chi phí" checked={form.no_doc_bc_cost} onChange={(v) => set("no_doc_bc_cost", v)} />
            <SliderField label="Trình độ học vấn" min={1} max={6} value={form.education} valueLabel={`Mức ${form.education}/6`} lowLabel="Thấp" highLabel="Cao" onChange={(v) => set("education", v)} />
            <SliderField label="Mức thu nhập" min={1} max={8} value={form.income} valueLabel={`Mức ${form.income}/8`} lowLabel="Thấp" highLabel="Cao" onChange={(v) => set("income", v)} />
          </div>
        </details>
      </div>
    ),
  },
];

const SUMMARY_INDEX = STEPS.length;

export function Intake({ form, isPending, error, hasResult, onSubmit, onFieldChange, onCancel, initialStep, profileLookup, onLoadProfile }: Props) {
  const initialIndex = initialStep ? STEPS.findIndex((step) => step.id === initialStep) : -1;
  const [index, setIndex] = useState(initialIndex >= 0 ? initialIndex : hasResult ? SUMMARY_INDEX : 0);
  const [reaction, setReaction] = useState<Reaction | null>(null);
  const [fromSummary, setFromSummary] = useState(hasResult && initialIndex >= 0);
  const [showBodyError, setShowBodyError] = useState(false);

  function go(next: number) {
    setReaction(null);
    setIndex(Math.max(0, Math.min(SUMMARY_INDEX, next)));
  }

  async function advance() {
    if (index === 0) {
      if (!(await onLoadProfile())) return;
      if (bodyInputError(form)) {
        setShowBodyError(true);
        return;
      }
    }
    go(fromSummary ? SUMMARY_INDEX : index + 1);
  }

  const onSummary = index === SUMMARY_INDEX;
  const bodyError = bodyInputError(form);
  const symptomError = bodyError ?? symptomInputError(form);
  const step = onSummary ? null : STEPS[index];

  const ctx: Ctx = { form, set: onFieldChange, answer: setReaction };
  const progress = Math.round((Math.min(index, STEPS.length) / STEPS.length) * 100);
  const bmi = step?.id === "body" ? validBmi(form) : null;
  const shown = reaction ?? (bmi == null ? null : bmiReaction(bmi));

  return (
    <div className="mx-auto w-full max-w-2xl px-5 pb-16 pt-8">
      <div className="mb-6" role="progressbar" aria-valuemin={0} aria-valuemax={100} aria-valuenow={progress} aria-label="Tiến độ điền hồ sơ">
        <div className="mb-2 flex items-center justify-between text-sm font-semibold text-muted">
          <span>{onSummary ? "Xem lại hồ sơ" : `Câu ${index + 1} / ${STEPS.length}`}</span>
          <span className="tabular-nums">{progress}%</span>
        </div>
        <div className="h-3 overflow-hidden rounded-full bg-panelMuted">
          <div className="h-full rounded-full bg-info" style={{ transform: `scaleX(${progress / 100})`, transformOrigin: "left", transition: "transform 0.5s cubic-bezier(0.16,1,0.3,1)" }} />
        </div>
      </div>

      {step ? (
        <section
          key={step.id}
          className="step-in"
          aria-live="polite"
          onKeyDown={(e) => {
            if (e.key === "Enter" && e.target instanceof HTMLInputElement && e.target.type === "number") {
              e.preventDefault();
              advance();
            }
          }}
        >
          <Say id={step.cast} text={step.ask} mood={index === 0 && !fromSummary ? "wave" : shown?.mood ?? "neutral"} size={96} />

          {shown ? (
            <div key={shown.text} className="bubble ml-[108px] mt-3 inline-block rounded-2xl rounded-tl-sm bg-infoSoft px-4 py-2 text-base font-semibold" style={{ color: CAST[step.cast].ink }}>
              {shown.text}
            </div>
          ) : null}

          <div className="mt-6 space-y-5 rounded-3xl border-2 border-borderSoft bg-panel p-5 shadow-console md:p-6">
            {step.id === "body" ? <ProfileField value={form.patient_id ?? ""} state={profileLookup} onChange={(value) => onFieldChange("patient_id", value)} onLoad={onLoadProfile} /> : null}
            {/* Không khóa khi đang tra mã: số vừa gõ được giữ lại khi hồ sơ nạp về. */}
            <fieldset className="min-w-0">{step.body(ctx)}</fieldset>
            {step.id === "body" && showBodyError && bodyError ? <p role="alert" className="text-base font-semibold text-danger">{bodyError}</p> : null}
          </div>

          <div className="mt-6 flex items-center justify-between gap-3">
            <button type="button" className="btn-secondary" onClick={() => go(index - 1)} disabled={index === 0}>
              <ArrowLeft aria-hidden="true" className="h-4 w-4" /> Quay lại
            </button>
            <button type="button" className="btn-primary" onClick={advance} disabled={profileLookup.status === "loading"}>
              {fromSummary ? "Xong, về phần xem lại" : "Tiếp theo"} <ArrowRight aria-hidden="true" className="h-4 w-4" />
            </button>
          </div>
        </section>
      ) : (
        <section key="summary" className="step-in">
          <Say id="tiep" mood={isPending ? "think" : "happy"} size={96} text="Xong rồi! Bạn xem lại hồ sơ nhé. Cả đội sẵn sàng xem giúp bạn." />
          <p className="mt-5 break-words text-sm text-muted">{form.patient_id?.trim() ? `Mã hồ sơ: ${form.patient_id.trim()}` : "Một mã hồ sơ mới sẽ được tạo khi phân tích. Lưu lại mã trong phần Lịch sử để dùng cho lần sau."}</p>
          <ul className="mt-6 divide-y divide-borderSoft rounded-3xl border-2 border-borderSoft bg-panel px-5 shadow-console">
            {STEPS.flatMap((s, i) => [
              { s, i, label: s.label, text: s.summary(form) },
              ...(s.secondSummary ? [{ s, i, label: s.secondSummary.label, text: s.secondSummary.text(form) }] : []),
            ]).map(({ s, i, label, text }) => (
              <li key={label} className="flex items-center gap-3 py-3">
                <Avatar id={s.cast} size={32} />
                <div className="min-w-0 flex-1">
                  <div className="text-sm text-muted">{label}</div>
                  <div className="break-words text-base font-semibold">{text}</div>
                </div>
                <button
                  type="button"
                  className="inline-flex min-h-10 items-center gap-1 rounded-lg px-3 text-sm font-semibold text-info hover:bg-infoSoft"
                  aria-label={`Sửa: ${label}`}
                  onClick={() => { setFromSummary(true); go(i); }}
                >
                  <Pencil aria-hidden="true" className="h-3.5 w-3.5" /> Sửa
                </button>
              </li>
            ))}
          </ul>

          {symptomError ? (
            <div role="status" className="mt-5 space-y-3 rounded-xl border border-borderSoft bg-panel p-4 text-sm">
              <p>{symptomError}</p>
              <div className="flex flex-wrap gap-2">
                <button type="button" className="btn-secondary" onClick={() => { setFromSummary(true); go(bodyError || (form.age ?? 0) > 90 ? 0 : 1); }}>Bổ sung thông tin</button>
                {bodyError ? null : <button type="button" className="btn-secondary" onClick={() => onFieldChange("screening_mode", "lifestyle")}>Dùng hồ sơ lối sống</button>}
              </div>
            </div>
          ) : null}

          {error ? (
            <div role="alert" className="mt-5 rounded-xl border border-danger/40 bg-danger/10 p-4 text-sm text-danger">{error.message}</div>
          ) : null}

          <div className="mt-6 flex flex-wrap items-center justify-between gap-3">
            <button type="button" className="btn-secondary" onClick={() => { setFromSummary(false); go(STEPS.length - 1); }}>
              <ArrowLeft aria-hidden="true" className="h-4 w-4" /> Quay lại
            </button>
            <div className="flex flex-wrap items-center gap-3">
              {hasResult ? <button type="button" className="btn-secondary" onClick={onCancel}>Xem lại kết quả</button> : null}
              <button type="button" className="btn-primary" onClick={onSubmit} disabled={isPending || Boolean(symptomError)}>
                {isPending ? <Loader2 aria-hidden="true" className="h-4 w-4 animate-spin" /> : <Sparkles aria-hidden="true" className="h-4 w-4" />}
                Phân tích hồ sơ
              </button>
            </div>
          </div>
        </section>
      )}
    </div>
  );
}
