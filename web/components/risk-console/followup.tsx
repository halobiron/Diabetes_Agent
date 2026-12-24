"use client";

import { Loader2 } from "lucide-react";
import { useState } from "react";

import { GENERAL_HEALTH, HABITS, HISTORY } from "@/lib/choices";
import { bodyInputError, hasCompleteSymptoms } from "@/lib/profile-form";
import { EMPTY_SYMPTOMS, SYMPTOM_QUESTIONS } from "@/lib/symptoms";
import type { PatientInput } from "@/types/healthcare";

import { FamilyQuestion, NumberField, Option, OptionalRange, YesNoUnknown } from "./controls";
import { missingFollowupFields } from "./followup-fields";

const days = (value: number) => `${value}/30 ngày`;

type Props = {
  input: PatientInput;
  pending: boolean;
  error: Error | null;
  onAnswer: (answer: PatientInput) => void;
};

export function Followup({ input, pending, error, onAnswer }: Props) {
  const [open, setOpen] = useState(false);
  const [answers, setAnswers] = useState(input);
  const missing = missingFollowupFields(input);
  const symptoms = SYMPTOM_QUESTIONS.filter(([key]) => input.symptoms?.[key] == null);
  const count = missing.length + symptoms.length;
  if (!count) return null;

  const hasDays = missing.includes("mental_health_days") || missing.includes("physical_health_days");
  const hasAccess = missing.includes("any_healthcare") || missing.includes("no_doc_bc_cost");
  const hasSocio = missing.includes("education") || missing.includes("income");
  const answered = missing.some((field) => answers[field] != null) || symptoms.some(([key]) => answers.symptoms?.[key] != null);
  const useSymptoms = symptoms.length > 0 && hasCompleteSymptoms(answers) && (answers.age ?? 0) <= 90;
  const problem = bodyInputError(answers);
  const change = (patch: Partial<PatientInput>) => setAnswers((current) => ({ ...current, ...patch }));

  return (
    <section className="card" aria-labelledby="followup-title">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex-[1_1_320px]">
          <h2 id="followup-title" className="title-2">Còn {count} mục chưa trả lời</h2>
          <p className="text-sm text-muted">Bạn có thể điền thêm từng mục rồi cập nhật kết quả.</p>
        </div>
        <button type="button" className="btn" aria-expanded={open} onClick={() => setOpen(!open)}>{open ? "Thu gọn" : "Trả lời thêm"}</button>
      </div>

      {open ? (
        <div className="pop">
          <fieldset disabled={pending} className="min-w-0">
            {missing.includes("height_cm") || missing.includes("weight_kg") ? (
              <>
                <div className="divider" />
                <div className="grid gap-4 md:grid-cols-2">
                  {missing.includes("height_cm") ? <NumberField id="followup-height" label="Chiều cao" unit="cm" value={answers.height_cm} min={100} max={250} step={1} start={160} onChange={(height_cm) => change({ height_cm })} /> : null}
                  {missing.includes("weight_kg") ? <NumberField id="followup-weight" label="Cân nặng" unit="kg" value={answers.weight_kg} min={20} max={300} step={0.5} start={60} onChange={(weight_kg) => change({ weight_kg })} /> : null}
                </div>
                {problem ? <p role="alert" className="mt-2 text-high">{problem}</p> : null}
              </>
            ) : null}
            {missing.includes("sex") ? (
              <>
                <div className="divider" />
                <fieldset className="min-w-0">
                  <legend className="title-3 mb-3">Giới tính</legend>
                  <div className="grid grid-cols-2 gap-3">
                    <Option pressed={answers.sex === "female"} onClick={() => change({ sex: answers.sex === "female" ? null : "female" })}>Nữ</Option>
                    <Option pressed={answers.sex === "male"} onClick={() => change({ sex: answers.sex === "male" ? null : "male" })}>Nam</Option>
                  </div>
                </fieldset>
              </>
            ) : null}
            <MissingChoices
              title="Triệu chứng"
              items={symptoms.map(([key, label]) => ({ key, label }))}
              values={{ ...EMPTY_SYMPTOMS, ...answers.symptoms }}
              onChange={(patch) => change({ symptoms: { ...EMPTY_SYMPTOMS, ...answers.symptoms, ...patch } })}
            />
            <MissingChoices title="Tiền sử" items={HISTORY.filter(({ key }) => missing.includes(key))} values={answers} onChange={change} />
            {missing.includes("chol_check") ? (
              <>
                <div className="divider" />
                <fieldset className="min-w-0">
                  <legend className="title-3 mb-3">Bạn đã từng kiểm tra cholesterol chưa?</legend>
                  <YesNoUnknown value={answers.chol_check} onChange={(chol_check) => change({ chol_check })} />
                </fieldset>
              </>
            ) : null}
            {missing.includes("family_history") ? <><div className="divider" /><FamilyQuestion value={answers.family_history} onChange={(family_history) => change({ family_history })} /></> : null}
            <MissingChoices title="Thói quen" items={HABITS.filter(({ key }) => missing.includes(key))} values={answers} onChange={change} />
            {missing.includes("general_health") ? (
              <>
                <div className="divider" />
                <fieldset className="min-w-0">
                  <legend className="title-3 mb-3">Nhìn chung, sức khỏe của bạn</legend>
                  <div className="grid grid-cols-5 gap-1.5 md:gap-3">
                    {GENERAL_HEALTH.map((label, index) => (
                      <Option
                        key={label}
                        pressed={answers.general_health === index + 1}
                        className="max-md:!px-0.5 max-md:text-[13px]"
                        onClick={() => change({ general_health: answers.general_health === index + 1 ? null : index + 1 })}
                      >
                        {label}
                      </Option>
                    ))}
                  </div>
                </fieldset>
              </>
            ) : null}
            {hasDays ? (
              <>
                <div className="divider" />
                <h3 className="title-3">Trong 30 ngày qua, bao nhiêu ngày bạn thấy</h3>
                <div className="mt-1 grid gap-x-8 gap-y-3 md:grid-cols-2">
                  {missing.includes("mental_health_days") ? <OptionalRange id="followup-mental-days" label="Tinh thần không tốt" value={answers.mental_health_days} min={0} max={30} format={days} onChange={(mental_health_days) => change({ mental_health_days })} /> : null}
                  {missing.includes("physical_health_days") ? <OptionalRange id="followup-physical-days" label="Thể chất không tốt" value={answers.physical_health_days} min={0} max={30} format={days} onChange={(physical_health_days) => change({ physical_health_days })} /> : null}
                </div>
              </>
            ) : null}
            {hasAccess ? (
              <>
                <div className="divider" />
                <div className="space-y-5">
                  {missing.includes("any_healthcare") ? (
                    <fieldset className="min-w-0">
                      <legend className="title-3 mb-3">Bạn có dễ đến được cơ sở y tế không?</legend>
                      <YesNoUnknown value={answers.any_healthcare} onChange={(any_healthcare) => change({ any_healthcare })} />
                    </fieldset>
                  ) : null}
                  {missing.includes("no_doc_bc_cost") ? (
                    <fieldset className="min-w-0">
                      <legend className="title-3 mb-3">Bạn từng ngại đi khám vì chi phí không?</legend>
                      <YesNoUnknown value={answers.no_doc_bc_cost} onChange={(no_doc_bc_cost) => change({ no_doc_bc_cost })} />
                    </fieldset>
                  ) : null}
                </div>
              </>
            ) : null}
            {hasSocio ? (
              <>
                <div className="divider" />
                <div className="grid gap-x-8 gap-y-3 md:grid-cols-2">
                  {missing.includes("education") ? <OptionalRange id="followup-education" label="Trình độ học vấn (1 thấp, 6 cao)" value={answers.education} min={1} max={6} format={(value) => `Mức ${value}/6`} onChange={(education) => change({ education })} /> : null}
                  {missing.includes("income") ? <OptionalRange id="followup-income" label="Mức thu nhập (1 thấp, 8 cao)" value={answers.income} min={1} max={8} format={(value) => `Mức ${value}/8`} onChange={(income) => change({ income })} /> : null}
                </div>
              </>
            ) : null}
            {useSymptoms ? <p role="status" className="mt-4 text-sm">Bạn đã trả lời đủ các mục triệu chứng. Kết quả mới sẽ được đánh giá theo triệu chứng.</p> : null}
            <button type="button" className="btn btn-primary mt-6" disabled={!answered || !!problem} onClick={() => onAnswer(useSymptoms ? { ...answers, screening_mode: "symptoms" } : answers)}>
              {pending ? <Loader2 aria-hidden="true" className="icon animate-spin" /> : null}
              {pending ? "Đang tính lại" : "Cập nhật kết quả"}
            </button>
          </fieldset>
        </div>
      ) : null}
      {error ? <p role="alert" className="mt-4 font-semibold text-high">{error.message} Các lựa chọn của bạn vẫn còn, hãy thử lại.</p> : null}
    </section>
  );
}

function MissingChoices<K extends string>({ title, items, values, onChange }: {
  title: string;
  items: { key: K; label: string }[];
  values: Record<K, boolean | null>;
  onChange: (patch: Partial<Record<K, boolean | null>>) => void;
}) {
  if (!items.length) return null;
  const blanks = items.filter(({ key }) => values[key] == null);
  return (
    <>
      <div className="divider" />
      <h3 className="title-3">{title}</h3>
      <div className="mt-2 divide-y divide-line">
        {items.map(({ key, label }) => (
          <div key={key} role="group" aria-label={label} className="flex items-center gap-2 py-2">
            <span className="mr-auto text-[15px]">{label}</span>
            {[true, false].map((value) => (
              <Option
                key={String(value)}
                className="!min-h-11 w-16 shrink-0 text-sm md:w-24"
                pressed={values[key] === value}
                onClick={() => onChange({ [key]: values[key] === value ? null : value } as Partial<Record<K, boolean | null>>)}
              >
                {value ? "Có" : "Không"}
              </Option>
            ))}
          </div>
        ))}
      </div>
      {blanks.length > 1 ? (
        <button type="button" className="btn-link" onClick={() => onChange(Object.fromEntries(blanks.map(({ key }) => [key, false])) as Partial<Record<K, boolean>>)}>
          Chọn “Không” cho {blanks.length} mục còn trống trong nhóm
        </button>
      ) : null}
    </>
  );
}
