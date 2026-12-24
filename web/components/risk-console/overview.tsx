"use client";

import clsx from "clsx";
import { CalendarCheck, TriangleAlert } from "lucide-react";
import { useMemo, useState } from "react";

import { peopleAfter, splitActions } from "@/lib/actions";
import { figureOf } from "@/lib/figure";
import { ESCALATION_LABELS, RISK_COLORS, RISK_LABELS, RISK_TEXT } from "@/lib/labels";
import { vn } from "@/lib/measurements";
import type { Measure, PatientInput, PredictionResult, RiskLevel } from "@/types/healthcare";

import { Actions } from "./actions";
import { Avatar } from "./agents";
import { Followup } from "./followup";
import { Markdown } from "./markdown";
import { MeasurementCheck } from "./measurement-check";
import { CountUp, People } from "./people";
import { StageBox, useStage } from "./stage-box";

type Props = {
  result: PredictionResult;
  input: PatientInput;
  updatedFrom: PredictionResult | null;
  pending: boolean;
  error: Error | null;
  confirmed: string[];
  onConfirm: (signature: string) => void;
  onEdit: (step: number) => void;
  onAnswer: (answer: PatientInput) => void;
};

export function Overview({ result, input, updatedFrom, pending, error, confirmed, onConfirm, onEdit, onAnswer }: Props) {
  const [tried, setTried] = useState<string | null>(null);
  const { safety } = result;
  // Luật về số đo thật (huyết áp quá cao, quá thấp) đứng trước mọi ước tính của mô hình.
  const dangers = safety.rules.filter(({ category }) => category === "measurement" || category === "low_measurement");
  const escalation = ESCALATION_LABELS[safety.escalation];
  const bp = result.measurement_scales.find(({ key }) => key === "bp");

  const { measures, others } = splitActions(result.actions);

  return (
    <div className="stack enter">
      {dangers.length ? (
        <section role="alert" className="grid grid-cols-[auto_minmax(0,1fr)] items-center gap-x-5 gap-y-3 rounded-[14px] border border-[#e9b7b0] bg-high-soft px-[--pad] py-5">
          {bp?.value == null ? <TriangleAlert aria-hidden="true" className="icon text-high" /> : (
            <p className="tabular-nums"><b className="block text-[34px] leading-none text-high">{bp.value}</b><span className="text-sm text-muted">{bp.unit}</span></p>
          )}
          <div>
            <h2 className="title-2 text-high">{escalation}</h2>
            {dangers.map(({ code, message }) => <p key={code}>{message}</p>)}
          </div>
        </section>
      ) : null}

      <Verdict result={result} input={input} tried={measures.find(({ id }) => id === tried) ?? null} updatedFrom={updatedFrom} showNextStep={!dangers.length} />
      <MeasurementCheck result={result} confirmed={confirmed} onConfirm={onConfirm} onEdit={() => onEdit(0)} />
      {result.memory_saved ? null : <p role="alert" className="card font-semibold text-high">Chưa lưu được lượt này; lịch sử sẽ thiếu kết quả mới nhất.</p>}

      <Followup input={input} pending={pending} error={error} onAnswer={onAnswer} />
      {measures.length || others.length ? <Actions measures={measures} others={others} probability={result.probability} tried={tried} onTry={setTried} /> : null}
    </div>
  );
}

function Verdict({ result, input, tried, updatedFrom, showNextStep }: { result: PredictionResult; input: PatientInput; tried: Measure | null; updatedFrom: PredictionResult | null; showNextStep: boolean }) {
  const stage = useStage();
  // 69% mẫu của mô hình triệu chứng là người bệnh nên phần trăm không phải xác suất thật.
  const levelOnly = result.model.task === "symptoms";
  const count = Math.round(result.probability * 100);
  const saved = tried ? count - peopleAfter(result.probability, tried.effect.percent, 100) : 0;
  const figure = useMemo(() => ({ mode: "solo" as const, F: figureOf(input) }), [input]);
  const raised = result.safety.effective_risk !== result.risk;
  // API đặt cảnh báo bắt buộc trước đoạn giải thích. Giao diện đã có chỗ riêng cho cảnh báo.
  const warning = result.actions.find(({ kind }) => kind === "safety")?.text;
  const [first, next] = result.explanation.trim().split(/\r?\n\s*\r?\n/, 2);
  const reason = warning && first === `**${warning}**` ? next : first;

  return (
    <section className="card" aria-labelledby="verdict-title">
      <div className={clsx(levelOnly && stage === null ? "" : "verdict", stage !== null && "has-stage")}>
        <div className="verdict-copy min-w-0">
          <div className="flex items-center gap-3.5">
            <Avatar id="mo" size={44} mood={result.risk === "High" ? "worried" : result.risk === "Low" ? "happy" : "think"} />
            <h1 id="verdict-title">
              <span className="block text-sm text-muted">Nguy cơ tiểu đường {levelOnly ? "theo triệu chứng" : "theo mô hình"}</span>
              <span className="block text-3xl font-bold leading-tight tracking-tight md:text-4xl" style={{ color: RISK_TEXT[result.risk] }}>Mức {RISK_LABELS[result.risk].toLocaleLowerCase("vi-VN")}</span>
            </h1>
          </div>
          {reason ? <Markdown className="mt-3 max-w-[75ch] text-pretty leading-relaxed">{reason}</Markdown> : null}
          {updatedFrom && !levelOnly && updatedFrom.model.task !== "symptoms" ? (
            <p role="status" className="mt-1 text-sm text-muted">Đã tính lại theo câu trả lời mới. Trước đó là {Math.round(updatedFrom.probability * 100)} người.</p>
          ) : null}
          <RiskBand result={result} levelOnly={levelOnly} />
          {raised ? <p className="mt-3.5">Số đo thực tế nâng mức cần xử trí lên <b className="font-semibold">{RISK_LABELS[result.safety.effective_risk].toLocaleLowerCase("vi-VN")}</b>.</p> : null}
          <p className="mt-3.5 text-sm text-muted">Đây là ước tính, không phải chẩn đoán{levelOnly ? " và không loại trừ bệnh" : ""}.</p>
          {showNextStep ? (
            <div className="mt-5 grid grid-cols-[20px_minmax(0,1fr)] gap-x-3 border-t border-line pt-4">
              <CalendarCheck aria-hidden="true" className="icon mt-0.5" />
              <p className="font-semibold">{ESCALATION_LABELS[result.safety.escalation]}</p>
              {result.safety.rules.map(({ code, message }) => <p key={code} className="col-start-2 text-balance text-[15px]">{message}</p>)}
            </div>
          ) : null}
        </div>
        {levelOnly ? (stage === null ? null : <StageBox scene={figure} />) : (
          <figure className="min-w-0">
            <People input={input} count={count - saved} saved={saved} risk={result.risk} />
            <figcaption className="mx-auto mt-3 max-w-[42ch] text-balance text-center text-[15px] leading-normal text-muted">
              Trong 100 người trả lời giống bạn, {count ? "khoảng" : "chưa tới"} <b className="whitespace-nowrap font-semibold tabular-nums text-ink"><CountUp value={Math.max(1, count)} /> người</b> mắc tiểu đường.
            </figcaption>
            {tried ? <p role="status" className="pop mt-2 text-center text-[15px]"><b className="font-semibold text-primary">{saved ? `${saved} người màu xanh` : "Chưa tới 1 người"}</b> tránh được bệnh</p> : null}
          </figure>
        )}
      </div>
    </section>
  );
}

/** Ba mức của mô hình và vị trí của bạn. Nhánh triệu chứng chỉ có mức, không có mốc phần trăm. */
function RiskBand({ result, levelOnly }: { result: PredictionResult; levelOnly: boolean }) {
  const share = result.probability * 100;
  const low = result.model.risk_bands.low_max * 100;
  const high = (result.model.risk_bands.high_min ?? 0.7) * 100;
  const bands: Array<{ risk: RiskLevel; width: number; range: string }> = levelOnly
    ? (["Low", "Medium", "High"] as const).map((risk) => ({ risk, width: 100 / 3, range: "" }))
    : [
        { risk: "Low", width: low, range: "" },
        { risk: "Medium", width: high - low, range: `từ ${vn(low)}%` },
        { risk: "High", width: 100 - high, range: `từ ${vn(high)}%` },
      ];
  return (
    <div className={clsx("relative", levelOnly ? "mt-4" : "mt-11")}>
      {levelOnly ? null : (
        <>
          {/* Dấu đứng đúng vị trí, chữ thì dừng lại trước khi tràn khỏi mép thẻ. */}
          <span aria-hidden="true" className="risk-you" style={{ left: `${share}%` }} />
          <span className="risk-you-label" style={{ left: `clamp(38px, ${share}%, 100% - 38px)` }}>Bạn: {vn(share)}%</span>
        </>
      )}
      <div aria-hidden="true" className="flex h-3 gap-0.5">
        {bands.map(({ risk, width }) => <i key={risk} className="rounded-sm" style={{ width: `${width}%`, background: RISK_COLORS[risk], opacity: risk === result.risk ? 1 : 0.4 }} />)}
      </div>
      <ul className="mt-2 flex gap-0.5 text-[13px] leading-snug text-muted">
        {bands.map(({ risk, width, range }) => (
          <li key={risk} className={clsx("min-w-0", risk === result.risk && "font-semibold text-ink")} style={{ width: `${width}%` }}>{RISK_LABELS[risk]}<span className="block whitespace-nowrap tabular-nums">{range}</span></li>
        ))}
      </ul>
    </div>
  );
}
