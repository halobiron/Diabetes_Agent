"use client";

import clsx from "clsx";
import { Fragment, useState, type ReactNode } from "react";

import { ESCALATION_LABELS, EVIDENCE_LABELS, featureLabel, formatModelName, METHOD_LABELS, RISK_LABELS } from "@/lib/labels";
import { bandOf, vn } from "@/lib/measurements";
import type { AgentMessage, Citation, PredictionResult, SafetyResult } from "@/types/healthcare";

import { Avatar, CAST, COMPONENT_CAST, type CastId } from "./agents";
import { Ask } from "./ask";
import { CitationLink } from "./citation";
import { More } from "./controls";
import { Factors } from "./factors";
import { Knowledge } from "./knowledge";
import { Markdown } from "./markdown";
import { Scale } from "./scale";

const SECTIONS: Array<{ id: string; label: string; cast: CastId; text: string; Panel: (props: { result: PredictionResult }) => ReactNode }> = [
  { id: "measures", label: "Số đo", cast: "luat", text: "Số đo thật luôn được ưu tiên hơn ước tính.", Panel: Measures },
  { id: "evidence", label: "Bằng chứng", cast: "chung", text: "Các đoạn hướng dẫn y khoa sát với hồ sơ của bạn.", Panel: Evidence },
  { id: "graph", label: "Đồ thị", cast: "chung", text: "Chạm một ô để xem nó liên quan tới gì.", Panel: Knowledge },
  { id: "model", label: "Mô hình", cast: "tiep", text: "Cách kết quả được tính ra.", Panel: Model },
];

export function Details({ result }: { result: PredictionResult }) {
  const [selected, setSelected] = useState(SECTIONS[0].id);
  const { id, cast, text, Panel } = SECTIONS.find((section) => section.id === selected) ?? SECTIONS[0];
  return (
    <>
      <Ask cast={cast} title="Chi tiết" text={text} />
      <div role="group" aria-label="Phần chi tiết" className="segmented mb-4">
        {SECTIONS.map((section) => <button key={section.id} type="button" aria-pressed={section.id === id} onClick={() => setSelected(section.id)}>{section.label}</button>)}
      </div>
      <div key={id} className="stack enter"><Panel result={result} /></div>
    </>
  );
}

const ESCALATION_CHIP: Record<SafetyResult["escalation"], string> = { routine_followup: "chip-info", prompt_clinician_followup: "chip-med", urgent_clinician_review: "chip-high" };

function Measures({ result }: { result: PredictionResult }) {
  const { safety, measurement_scales: scales } = result;
  return (
    <>
      <section className="card">
        {scales.map((scale, index) => {
          const outside = scale.value !== null && (scale.value < scale.display_min || scale.value > scale.display_max);
          // Thang đã ghi tên vùng cạnh số đo; chỉ hiện thêm khi API nói điều khác.
          const status = scale.value !== null && bandOf(scale.bands, scale.value)?.label === scale.status ? "" : scale.status;
          return (
            <Fragment key={scale.key}>
              {index ? <div className="divider" /> : null}
              <Scale scale={scale} value={scale.value} />
              {status || outside ? <p className="mt-2 max-w-[70ch] text-sm text-muted">{status}{outside ? " Số đo nằm ngoài khoảng của thang nên dấu đứng ở mép." : ""}</p> : null}
              <More summary="Ghi chú và nguồn">
                <p className="max-w-[70ch] text-sm text-muted">{scale.note}</p>
                <p className="mt-1 flex flex-wrap gap-x-4 text-sm">{scale.sources.map(({ title, url }) => <a key={url} href={url} target="_blank" rel="noreferrer" className="text-primary underline-offset-4 hover:underline">{title}<span className="sr-only"> (mở tab mới)</span></a>)}</p>
              </More>
            </Fragment>
          );
        })}
      </section>
      <section className="card" aria-labelledby="rules-title">
        <h2 id="rules-title" className="title-2">Luật an toàn đã áp dụng</h2>
        {safety.rules.length ? (
          <ul className="mt-1 divide-y divide-line">
            {safety.rules.map(({ code, name, escalation, message, basis }) => (
              <li key={code} className="py-3.5">
                <div className="flex flex-wrap items-center justify-between gap-x-3 gap-y-1">
                  <h3 className="font-semibold">{name}</h3>
                  {escalation ? <span className={clsx("chip", ESCALATION_CHIP[escalation])}>{ESCALATION_LABELS[escalation]}</span> : null}
                </div>
                <p className="mt-1 max-w-[70ch]">{message}</p>
                {basis ? <p className="mt-1 max-w-[70ch] text-sm text-muted">Căn cứ: {basis}</p> : null}
              </li>
            ))}
          </ul>
        ) : <p className="mt-1 text-muted">Không số đo nào cần xử trí gấp.</p>}
        {safety.conflicts.map(({ code, message, resolution }) => (
          <div key={code} className="mt-2 max-w-[70ch] border-t border-line pt-3.5">
            <h3 className="font-semibold">Mô hình và số đo không khớp nhau</h3>
            <p className="mt-1">{message}</p>
            {resolution ? <p className="mt-1 text-sm text-muted">Cách giải quyết: {resolution}</p> : null}
          </div>
        ))}
        {safety.disclaimers.length ? (
          <More className="mt-2 border-t border-line" summary="Giới hạn cần biết">
            <ul className="max-w-[70ch] list-disc space-y-1 pl-5 text-sm text-muted">{safety.disclaimers.map((text) => <li key={text}>{text}</li>)}</ul>
          </More>
        ) : null}
      </section>
    </>
  );
}

function Evidence({ result }: { result: PredictionResult }) {
  const evidence = result.retrieved_context;
  if (!evidence.length) {
    const unavailable = result.degraded.some(({ component }) => component === "retriever");
    return <p role="status" className="card text-muted">{unavailable ? "Chưa tải được bằng chứng y khoa cho lần đánh giá này." : "Chưa tìm được đoạn hướng dẫn nào đủ sát với hồ sơ này."} Bạn có thể xem phần Đồ thị hoặc đặt câu hỏi ở Hỏi đáp.</p>;
  }
  const relatedTo = (id: string) => result.evidence_trail.filter((item) => item.evidence.some(({ evidence_id }) => evidence_id === id)).map(({ feature }) => featureLabel(feature));
  return (
    <section className="card">
      <ol className="divide-y divide-line">
        {evidence.map((citation, index) => <li key={citation.evidence_id} className="py-4 first:pt-0 last:pb-0"><Passage n={index + 1} citation={citation} related={relatedTo(citation.evidence_id)} /></li>)}
      </ol>
      {result.trace.evidence_status === "limited" ? <p className="mt-4 border-t border-line pt-4 text-sm text-muted">Bằng chứng còn hạn chế, cần hỏi thêm bác sĩ.</p> : null}
    </section>
  );
}

function Passage({ n, citation, related }: { n: number; citation: Citation; related: string[] }) {
  const [open, setOpen] = useState(false);
  return (
    <div className="grid grid-cols-[24px_minmax(0,1fr)] gap-x-3">
      <b className="tabular-nums text-primary">{n}</b>
      <div>
        <Markdown className={clsx("max-w-[70ch]", !open && "line-clamp-3")}>{citation.text}</Markdown>
        <div className="mt-1.5 flex flex-wrap items-center justify-between gap-x-4 text-sm">
          <span className="text-muted"><CitationLink citation={citation} /></span>
          <button type="button" className="btn-link !text-sm" aria-expanded={open} aria-label={`${open ? "Thu gọn" : "Đọc hết"} đoạn ${n}`} onClick={() => setOpen(!open)}>{open ? "Thu gọn" : "Đọc hết"}</button>
        </div>
        {related.length ? <p className="text-sm text-muted">Liên quan tới: {related.join(", ")}</p> : null}
      </div>
    </div>
  );
}

const PERFORMATIVES: Record<AgentMessage["performative"], string> = { challenge: "phản biện", accept: "chấp nhận", propose: "đề xuất", inform: "thông báo" };
const ACTIONS: Record<string, string> = { retrieve_more_evidence: "tìm thêm bằng chứng, rồi tính lại luật và khuyến nghị" };
const REASONS: Record<NonNullable<SafetyResult["confidence_reasons"]>[number]["code"], string> = {
  defaulted_inputs: "Các mục chưa có câu trả lời",
  bp_outside_check_range: "Huyết áp ngoài khoảng kiểm tra đầu vào",
  bmi_outside_check_range: "BMI ngoài khoảng kiểm tra đầu vào",
};
const nameOf = (component: string) => (COMPONENT_CAST[component] ? CAST[COMPONENT_CAST[component].cast].name : component);

function Model({ result }: { result: PredictionResult }) {
  const { model, safety, trace } = result;
  const auc = model.selected_model ? model.metrics?.[model.selected_model]?.test?.roc_auc : undefined;
  const facts: Array<[string, string | undefined]> = [
    ["Loại", model.task === "symptoms" ? "Mô hình triệu chứng" : formatModelName(model.selected_model)],
    ["Số mẫu dữ liệu", model.rows_total?.toLocaleString("vi-VN")],
    // Chế độ triệu chứng dùng mô hình riêng, không qua bước hiệu chỉnh.
    ...(model.adjustment
      ? [["Hiệu chỉnh theo xét nghiệm", model.adjustment.source], [`ROC AUC trên ${model.adjustment.final_test.source}`, vn(model.adjustment.final_test.roc_auc, 3)]] satisfies Array<[string, string]>
      : [["ROC AUC", auc === undefined ? undefined : vn(auc, 3)], ["Hiệu chuẩn", model.calibration]] satisfies Array<[string, string | undefined]>),
    ["Cách tính ảnh hưởng của từng yếu tố", METHOD_LABELS[result.feature_explanation.method] ?? result.feature_explanation.method],
  ];
  const reasons = safety.confidence_reasons ?? [];
  const slowest = Math.max(...trace.steps.map(({ ms }) => ms), 1);
  const errors = new Map(result.degraded.map(({ component, error }) => [component, error]));
  const messagesAt = (position: number) => trace.dialogue.filter(({ after_step }) => after_step === position).map((message, index) => <Message key={`${position}-${index}`} message={message} />);

  return (
    <>
      <section className="card" aria-labelledby="why-title">
        <h2 id="why-title" className="title-2">Vì sao ra mức này</h2>
        <Factors result={result} />
      </section>
      <section className="card" aria-labelledby="model-title">
        <h2 id="model-title" className="title-2">Mô hình</h2>
        <dl className="mt-1 divide-y divide-line">
          {facts.map(([label, value]) => value === undefined ? null : <div key={label} className="grid grid-cols-2 gap-4 py-2.5"><dt className="text-sm text-muted">{label}</dt><dd className="break-words font-semibold tabular-nums">{value}</dd></div>)}
        </dl>
        {model.task === "symptoms" ? (
          <p className="mt-2 max-w-[70ch] text-sm text-muted">Mô hình được huấn luyện bằng dữ liệu từ một bệnh viện ở Sylhet, Bangladesh. Nhóm phát triển chưa đánh giá mô hình trên dữ liệu người Việt Nam.</p>
        ) : null}
        {reasons.length ? (
          <More className="border-t border-line" summary={`Điểm đầy đủ của thông tin: ${vn(safety.confidence_score * 100)}/100`}>
            <ul className="max-w-[70ch] list-disc space-y-1 pl-5 text-sm">{reasons.map(({ code, penalty }) => <li key={code}>{REASONS[code]}: trừ {vn(penalty * 100, 2)} điểm.</li>)}</ul>
            <p className="mt-2 max-w-[70ch] text-sm text-muted">Đây là quy tắc kiểm tra đầu vào, không phải tỷ lệ dự đoán đúng. Xác nhận số đo không tự tăng điểm hay bỏ cảnh báo.</p>
          </More>
        ) : null}
      </section>
      <section className="card divide-y divide-line !py-3">
        <More summary={`${trace.steps.length} bước xử lý, ${vn(trace.total_ms / 1000)} giây`}>
          <p className="text-sm text-muted">Tìm được {trace.evidence_count} đoạn bằng chứng ({EVIDENCE_LABELS[trace.evidence_status]}).</p>
          {trace.disagreement ? (
            <div className="my-3 rounded-[10px] bg-canvas p-4">
              <p>Mô hình xếp mức <b className="font-semibold">{RISK_LABELS[trace.disagreement.model_risk].toLocaleLowerCase("vi-VN")}</b>, luật an toàn nâng lên mức <b className="font-semibold">{RISK_LABELS[trace.disagreement.effective_risk].toLocaleLowerCase("vi-VN")}</b> theo số đo thật.</p>
              <ul className="mt-1 text-sm text-muted">{trace.disagreement.rules.map(({ code, message }) => <li key={code}>{code}: {message}</li>)}</ul>
            </div>
          ) : null}
          <ol>
            {messagesAt(0)}
            {trace.steps.map(({ component, status, ms, detail }, index) => {
              const member = COMPONENT_CAST[component];
              return (
                <Fragment key={`${component}-${index}`}>
                  <li className="grid grid-cols-[40px_minmax(0,1fr)_auto] gap-3 border-t border-line py-3 first:border-0">
                    <Avatar id={member?.cast ?? "tiep"} size={40} mood={status === "degraded" ? "worried" : "neutral"} />
                    <div className="min-w-0 [overflow-wrap:anywhere]">
                      <p><b className="font-semibold">{nameOf(component)}</b> <span className="text-muted">{member?.label}</span>{status === "degraded" ? <span className="chip chip-med ml-2">Dự phòng</span> : null}</p>
                      <p className="text-sm text-muted">{detail}{errors.has(component) && status === "degraded" ? ` (${errors.get(component)})` : ""}</p>
                      <div aria-hidden="true" className="mt-1.5 h-1.5 rounded-r bg-primary" style={{ width: `${Math.max(0.5, (ms / slowest) * 100)}%` }} />
                    </div>
                    <span className="whitespace-nowrap text-sm tabular-nums text-muted">{vn(ms, 0)} ms</span>
                  </li>
                  {messagesAt(index + 1)}
                </Fragment>
              );
            })}
          </ol>
        </More>
      </section>
    </>
  );
}

/** Trao đổi giữa hai agent, đứng ngay sau bước đã sinh ra nó. */
function Message({ message }: { message: AgentMessage }) {
  return (
    <li className="mb-3 ml-[52px] rounded-[10px] bg-canvas px-4 py-3 text-sm">
      <p><b className="font-semibold">{nameOf(message.sender)}</b> <span className="text-muted">{PERFORMATIVES[message.performative]} với {nameOf(message.receiver)}</span></p>
      <p className="mt-0.5">{message.content}</p>
      {message.rule ? <p className="text-muted">Căn cứ: {message.rule}</p> : null}
      {message.action ? <p className="font-semibold">Đã làm: {ACTIONS[message.action] ?? message.action}</p> : null}
    </li>
  );
}
