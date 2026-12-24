"use client";

import clsx from "clsx";
import { ArrowLeft, ArrowRight, Check, Plus, TriangleAlert } from "lucide-react";
import { useMemo, useState } from "react";

import { GENERAL_HEALTH, HABITS, HISTORY, type GroupItem } from "@/lib/choices";
import { figureOf, measurementLabels } from "@/lib/figure";
import { bandOf, BMI_BANDS, BP_SCALE, vn } from "@/lib/measurements";
import { bodyInputError, formProblem, validBmi } from "@/lib/profile-form";
import { reactTo, type Reaction } from "@/lib/reactions";
import { EMPTY_SYMPTOMS, SYMPTOM_QUESTIONS, type SymptomKey } from "@/lib/symptoms";
import type { PatientInput } from "@/types/healthcare";

import type { CastId } from "./agents";
import { Ask } from "./ask";
import { FamilyQuestion, More, NumberField, Option, OptionalRange, TileGroup, YesNoUnknown } from "./controls";
import { Scale } from "./scale";
import { SidePill } from "./side-pill";
import { StageBox, useStage } from "./stage-box";

type Patch = Partial<PatientInput>;
type BodyProps = { form: PatientInput; change: (patch: Patch) => void };

export const STEPS: Array<{ label: string; cast: CastId; title: string; text: string; summary: (form: PatientInput) => string }> = [
  { label: "Số đo", cast: "tiep", title: "Cho mình xin vài số đo cơ bản", text: "Số đo gần nhất của bạn là được.", summary: bodySummary },
  { label: "Triệu chứng", cast: "mo", title: "Gần đây bạn có triệu chứng nào?", text: "Chọn những mục bạn đang có. Nếu còn mục trống, hệ thống sẽ đánh giá theo sức khỏe và lối sống.", summary: symptomSummary },
  {
    label: "Tiền sử",
    cast: "luat",
    title: "Bạn hoặc gia đình từng có bệnh nào?",
    text: "Chạm vào những mục đúng với bạn.",
    summary: (form) => [groupSummary(form, HISTORY), form.family_history ? "gia đình có người mắc tiểu đường" : ""].filter(Boolean).join(", "),
  },
  {
    label: "Thói quen",
    cast: "goi",
    title: "Hằng ngày bạn sống thế nào?",
    text: "Chạm vào những mục đúng với bạn.",
    summary: (form) => [groupSummary(form, HABITS), form.general_health == null ? "" : `sức khỏe ${GENERAL_HEALTH[form.general_health - 1].toLocaleLowerCase("vi-VN")}`].filter(Boolean).join(", "),
  },
];

function bodySummary(form: PatientInput) {
  const size = form.height_cm != null && form.weight_kg != null ? `${vn(form.height_cm)} cm, ${vn(form.weight_kg)} kg` : form.bmi != null ? `BMI ${vn(form.bmi)}` : null;
  return [form.age == null ? null : `${form.age} tuổi`, form.sex == null ? null : form.sex === "male" ? "nam" : "nữ", size, form.bp == null ? null : `huyết áp ${form.bp}`].filter(Boolean).join(", ") || "Chưa nhập";
}

function symptomSummary(form: PatientInput) {
  const answers = SYMPTOM_QUESTIONS.map(([key]) => form.symptoms?.[key]);
  const count = answers.filter((answer) => answer === true).length;
  if (count) return `${count} triệu chứng`;
  if (answers.every((answer) => answer === false)) return "Không có";
  return form.screening_mode === "lifestyle" ? "Chưa rõ" : "Chưa trả lời";
}

function groupSummary(form: PatientInput, items: GroupItem[]) {
  if (items.every(({ key }) => form[key] === null)) return "Chưa rõ";
  return items.filter(({ key }) => form[key]).map(({ label }) => label).join(", ") || "Không có điều nào";
}

type Props = {
  form: PatientInput;
  step: number;
  /** Số bước đã đi qua; 4 khi hồ sơ đã đủ để phân tích lại ngay. */
  reached: number;
  onStep: (step: number) => void;
  onChange: (patch: Patch) => void;
  onSubmit: () => void;
  error: Error | null;
};

export function Intake({ form, step, reached, onStep, onChange, onSubmit, error }: Props) {
  const stage = useStage();
  const [reaction, setReaction] = useState<Reaction | null>(null);
  const [showProblem, setShowProblem] = useState(false);
  const [direction, setDirection] = useState(0);
  const { cast, title, text } = STEPS[step];
  const last = step === STEPS.length - 1;
  const ready = reached >= STEPS.length;
  const problem = formProblem(form);

  function change(patch: Patch) {
    onChange(patch);
    const next = { ...form, ...patch };
    const said = Object.keys(patch).map((field) => reactTo(field as keyof PatientInput, next)).find(Boolean);
    if (said) setReaction(said);
  }

  function go(next: number, withProblem = false) {
    setDirection(Math.sign(next - step));
    setReaction(null);
    setShowProblem(withProblem);
    onStep(next);
    window.scrollTo({ top: 0 });
  }

  function leaveTo(next: number) {
    if (next > step && problem && problem.step <= step) setShowProblem(true);
    else if (next > 0 && bodyInputError(form)) go(0, true);
    else go(next);
  }

  function submit() {
    if (problem) go(problem.step, true);
    else onSubmit();
  }

  const scene = useMemo(() => ({ mode: "solo" as const, F: figureOf(form), labels: step === 0 ? measurementLabels(form) : [] }), [form, step]);
  const here = showProblem && problem?.step === step ? problem : null;
  const body = [
    <BodyStep key="body" form={form} change={change} />,
    <SymptomStep key="symptoms" form={form} change={change} />,
    <HistoryStep key="history" form={form} change={change} />,
    <HabitStep key="habits" form={form} change={change} />,
  ][step];

  return (
    <div className={clsx("shell", stage !== null && "shell-stage")}>
      <aside className="side">
        <SidePill />
        <ol>
          {STEPS.map((item, index) => (
            <li key={item.label}>
              <button type="button" onClick={() => leaveTo(index)} aria-current={index === step ? "step" : undefined} className="side-item !items-start">
                <span className={clsx("step-dot", index < reached && index !== step && "step-dot-done")}>{index < reached && index !== step ? <Check aria-hidden="true" className="icon-sm" /> : index + 1}</span>
                <span className="min-w-0 pt-px">
                  <span className="block font-semibold">{item.label}</span>
                  {index < reached ? <span className="line-clamp-2 text-[13px] font-normal leading-snug text-muted">{item.summary(form)}</span> : null}
                </span>
              </button>
            </li>
          ))}
        </ol>
      </aside>

      {stage === null ? null : <div className="stage-col"><StageBox scene={scene} /></div>}

      <main className="min-w-0">
        <nav aria-label="Các bước" className="mb-4 grid grid-cols-4 gap-1.5 md:hidden">
          {STEPS.map((item, index) => (
            <button key={item.label} type="button" onClick={() => leaveTo(index)} aria-current={index === step ? "step" : undefined} className={clsx("step-tab", index < reached && "step-tab-done")}><i />{item.label}</button>
          ))}
        </nav>

        <form
          key={step}
          noValidate
          className="enter"
          style={direction ? { ["--from-x" as string]: `${direction * 48}px`, ["--from-y" as string]: "0" } : undefined}
          onSubmit={(event) => { event.preventDefault(); if (last) submit(); else leaveTo(step + 1); }}
        >
          <Ask cast={cast} title={title} text={text} mood={step === 0 && form.age == null ? "wave" : "neutral"} reaction={reaction} />
          <div className="card">
            {body}
            {here ? (
              <div className="mt-4 flex flex-wrap items-center gap-x-4 gap-y-2">
                <p role="alert" className="flex items-center gap-2 font-semibold text-high"><TriangleAlert aria-hidden="true" className="icon" />{here.message}</p>
                {here.ageLimit ? <button type="button" className="btn btn-sm" onClick={() => onChange({ screening_mode: "lifestyle" })}>Đánh giá theo lối sống</button> : null}
              </div>
            ) : null}
          </div>

          {last && problem ? (
            <div className="card mt-4 flex flex-wrap items-center justify-between gap-3">
              <p>{problem.message}</p>
              <button type="button" className="btn btn-sm" onClick={() => go(problem.step, true)}>Trả lời</button>
            </div>
          ) : null}
          {error ? <div role="alert" className="card mt-4 !border-high bg-high-soft font-semibold text-high">{error.message} Thông tin bạn đã nhập vẫn còn.</div> : null}

          <div className="mt-6 flex justify-between gap-3 max-md:*:flex-1">
            <button type="button" className="btn max-md:!px-2" onClick={() => go(step - 1)} disabled={step === 0}><ArrowLeft aria-hidden="true" className="icon max-md:hidden" />Quay lại</button>
            {ready && !last ? <button type="submit" className="btn ml-auto max-md:!px-2">Tiếp theo</button> : null}
            {ready || last ? (
              <button type="button" className="btn btn-primary max-md:!px-2" onClick={submit} disabled={last && problem !== null}>Phân tích</button>
            ) : (
              <button type="submit" className="btn btn-primary">
                Tiếp theo <ArrowRight aria-hidden="true" className="icon" />
              </button>
            )}
          </div>
        </form>
      </main>
    </div>
  );
}

function BodyStep({ form, change }: BodyProps) {
  const bmi = validBmi(form);
  const band = bmi == null ? undefined : bandOf(BMI_BANDS, bmi);
  // Hồ sơ cũ chỉ có BMI. Ô nhập vẫn còn khi người dùng xóa số để gõ lại (null).
  const savedBmi = (form.height_cm == null || form.weight_kg == null) && form.bmi !== undefined;
  return (
    <>
      <div className="grid gap-x-4 gap-y-5 md:grid-cols-2">
        <NumberField id="age" label="Tuổi" unit="tuổi" value={form.age} min={18} max={120} step={1} start={40} onChange={(age) => change({ age })} />
        <fieldset className="min-w-0">
          <legend className="label">Giới tính</legend>
          <div className="grid grid-cols-2 gap-3">
            <Option pressed={form.sex === "female"} onClick={() => change({ sex: "female" })}>Nữ</Option>
            <Option pressed={form.sex === "male"} onClick={() => change({ sex: "male" })}>Nam</Option>
          </div>
        </fieldset>
        <NumberField id="height" label="Chiều cao" unit="cm" value={form.height_cm} min={100} max={250} step={1} start={160} onChange={(height_cm) => change({ height_cm })} />
        <NumberField id="weight" label="Cân nặng" unit="kg" value={form.weight_kg} min={20} max={300} step={0.5} start={60} onChange={(weight_kg) => change({ weight_kg })} />
        {savedBmi ? (
          <div className="md:col-span-2">
            <NumberField id="bmi" label="BMI đã lưu" unit="kg/m²" value={form.bmi ?? null} min={10} max={80} step={0.1} start={22} onChange={(value) => change({ bmi: value })} />
            <p className="mt-2 text-sm text-muted">Hồ sơ cũ chỉ có BMI. Bạn có thể sửa số này, hoặc nhập chiều cao và cân nặng.</p>
          </div>
        ) : null}
      </div>
      {bmi != null && band ? (
        <p role="status" className="mt-4 flex items-center justify-center gap-3 before:flex-1 before:border-t before:border-line after:flex-1 after:border-t after:border-line">
          <span className="inline-flex items-baseline gap-1.5 text-[15px] font-medium text-muted">
            BMI <b className="text-lg leading-6 tabular-nums text-ink">{vn(bmi)}</b>
          </span>
          <span className={clsx("chip text-sm", { success: "chip-low", warning: "chip-med", danger: "chip-high", neutral: "" }[band.tone])}>{band.label}</span>
        </p>
      ) : null}
      <div className="mt-5">
        <NumberField id="bp" label="Huyết áp tâm thu (số trên)" unit="mmHg" value={form.bp} min={40} max={260} step={5} start={120} onChange={(bp) => change({ bp })} />
        <div className="mt-3.5"><Scale scale={BP_SCALE} value={form.bp} heading={false} onChange={(bp) => change({ bp })} /></div>
      </div>
    </>
  );
}

function SymptomStep({ form, change }: BodyProps) {
  const answers = { ...EMPTY_SYMPTOMS, ...form.symptoms };
  const keys = SYMPTOM_QUESTIONS.map(([key]) => key);
  const complete = keys.every((key) => answers[key] !== null);
  const chosen = keys.some((key) => answers[key] === true);
  const set = (value: (key: SymptomKey) => boolean | null, mode = form.screening_mode) =>
    change({ symptoms: Object.fromEntries(keys.map((key) => [key, value(key)])) as typeof answers, screening_mode: mode });

  return (
    <>
      <div className="flex flex-wrap gap-2.5">
        {SYMPTOM_QUESTIONS.map(([key, label]) => (
          // Bỏ chọn thì về "Không" nếu đã xác nhận cả danh sách, nếu chưa thì về "Chưa rõ".
          <Option key={key} pressed={answers[key] === true} className="option-pill" onClick={() => set((k) => (k !== key ? answers[k] : answers[k] !== true ? true : complete ? false : null))}>
            {answers[key] === true ? <Check aria-hidden="true" className="icon-sm" /> : <Plus aria-hidden="true" className="icon-sm" />}
            {label}
          </Option>
        ))}
      </div>
      <div className="divider" />
      <h2 className="title-3 mb-3">{chosen ? "Còn các mục bạn không chọn?" : "Không chọn mục nào?"}</h2>
      <div className="grid gap-2.5 md:grid-cols-2 md:gap-3">
        <Option pressed={complete} onClick={() => set((key) => answers[key] === true, "symptoms")}>{chosen ? "Tôi không có các mục đó" : "Tôi không có triệu chứng nào"}</Option>
        {/* Còn mục chưa rõ thì mô hình triệu chứng không chấm được: đánh giá theo sức khỏe và lối sống. */}
        <Option pressed={!complete && form.screening_mode === "lifestyle"} className="option-unknown" onClick={() => set((key) => answers[key] || null, "lifestyle")}>Có mục tôi chưa rõ</Option>
      </div>
    </>
  );
}

function HistoryStep({ form, change }: BodyProps) {
  return (
    <>
      <TileGroup items={HISTORY} values={form} onChange={change} />
      <div className="divider" />
      <h2 className="title-3 mb-3">Bạn đã từng kiểm tra cholesterol chưa?</h2>
      <YesNoUnknown value={form.chol_check} onChange={(chol_check) => change({ chol_check })} />
      <div className="divider" />
      <FamilyQuestion value={form.family_history} onChange={(family_history) => change({ family_history })} />
    </>
  );
}

function HabitStep({ form, change }: BodyProps) {
  const days = (value: number) => `${value}/30 ngày`;
  return (
    <>
      <TileGroup items={HABITS} values={form} onChange={change} />
      <div className="divider" />
      <h2 className="title-3 mb-3">Nhìn chung, sức khỏe của bạn</h2>
      <div className="grid grid-cols-5 gap-1.5 md:gap-3">
        {GENERAL_HEALTH.map((label, index) => (
          <Option key={label} pressed={form.general_health === index + 1} className="max-md:!px-0.5 max-md:text-[13px]" onClick={() => change({ general_health: form.general_health === index + 1 ? null : index + 1 })}>{label}</Option>
        ))}
      </div>
      <More className="mt-3" summary={<span className="text-primary">Thêm chi tiết để ước tính sát hơn</span>}>
        <h3 className="title-3">Trong 30 ngày qua, bao nhiêu ngày bạn thấy</h3>
        <div className="mt-1 grid gap-x-8 gap-y-3 md:grid-cols-2">
          <OptionalRange id="mental-days" label="Tinh thần không tốt" value={form.mental_health_days} min={0} max={30} format={days} onChange={(mental_health_days) => change({ mental_health_days })} />
          <OptionalRange id="physical-days" label="Thể chất không tốt" value={form.physical_health_days} min={0} max={30} format={days} onChange={(physical_health_days) => change({ physical_health_days })} />
        </div>
        <div className="divider" />
        <h3 className="title-3 mb-3">Bạn có dễ đến được cơ sở y tế không?</h3>
        <YesNoUnknown value={form.any_healthcare} onChange={(any_healthcare) => change({ any_healthcare })} />
        <h3 className="title-3 mb-3 mt-5">Bạn từng ngại đi khám vì chi phí không?</h3>
        <YesNoUnknown value={form.no_doc_bc_cost} onChange={(no_doc_bc_cost) => change({ no_doc_bc_cost })} />
        <div className="mt-5 grid gap-x-8 gap-y-3 md:grid-cols-2">
          <OptionalRange id="education" label="Trình độ học vấn (1 thấp, 6 cao)" value={form.education} min={1} max={6} format={(value) => `Mức ${value}/6`} onChange={(education) => change({ education })} />
          <OptionalRange id="income" label="Mức thu nhập (1 thấp, 8 cao)" value={form.income} min={1} max={8} format={(value) => `Mức ${value}/8`} onChange={(income) => change({ income })} />
        </div>
      </More>
    </>
  );
}
