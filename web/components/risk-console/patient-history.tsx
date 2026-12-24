"use client";

import clsx from "clsx";
import { useEffect, useRef, type CSSProperties } from "react";

import { RISK_COLORS, RISK_LABELS } from "@/lib/labels";
import { vn } from "@/lib/measurements";
import type { AssessmentChange, ChangeDirection, PredictionResult, RiskLevel } from "@/types/healthcare";

import { Ask } from "./ask";
import { More } from "./controls";
import { CopyId } from "./results";

const TONE: Record<ChangeDirection, { label: string; chip: string }> = {
  better: { label: "Tốt hơn", chip: "chip-low" },
  worse: { label: "Cần chú ý", chip: "chip-med" },
  neutral: { label: "Thay đổi", chip: "chip-info" },
};

const when = (iso: string) => new Date(iso).toLocaleString("vi-VN", { timeZone: "Asia/Ho_Chi_Minh", day: "numeric", month: "numeric", hour: "2-digit", minute: "2-digit" });
const show = (value: string | number) => (typeof value === "number" ? vn(value, 2) : value);
const percent = (value: number) => `${vn(value * 100)}%`;

type Column = { id: string; label: string; risk: RiskLevel; changes: AssessmentChange[] };
type Row = { field: string; label: string; unit: string | null; values: (string | number)[]; directions: (ChangeDirection | undefined)[] };

/** Dựng lại giá trị của từng mục ở mỗi lần, từ các thay đổi giữa hai lần liền nhau. */
function buildRows(columns: Column[]): Row[] {
  const rows = new Map<string, Row>();
  columns.forEach(({ changes }, index) => {
    for (const change of changes) {
      const row = rows.get(change.field) ?? { field: change.field, label: change.label, unit: change.unit, values: [], directions: [] };
      row.values[index] = change.current;
      row.values[index - 1] ??= change.previous;
      row.directions[index] = change.direction;
      rows.set(change.field, row);
    }
  });
  return [...rows.values()].map((row) => {
    const first = row.values.findIndex((value) => value !== undefined);
    const values: Row["values"] = [];
    columns.forEach((_, index) => values.push(row.values[index] ?? (index < first ? row.values[first] : values[index - 1])));
    return { ...row, values };
  });
}

export function PatientHistory({ result }: { result: PredictionResult }) {
  const memory = result.memory_context;
  const profile = (
    <section className="card">
      <h2 className="title-2">{memory.status === "first_assessment" ? "Lưu lại mã để so sánh lần sau" : "Mã hồ sơ"}</h2>
      <div className="my-3 flex flex-wrap items-center gap-3"><b className="break-all text-[22px] leading-tight tabular-nums">{result.patient_id}</b><CopyId id={result.patient_id} label="Chép mã" /></div>
      <p className="text-muted">Lần sau nhập mã này ở bước đầu tiên. Bạn chỉ cần sửa những gì đã thay đổi.</p>
    </section>
  );

  if (memory.status === "unavailable") {
    return <><Ask cast="nho" title="Lịch sử đánh giá" text="Tôi chưa tải được lịch sử, bạn thử lại sau nhé." mood="worried" />{profile}</>;
  }
  if (memory.status === "first_assessment") {
    return <><Ask cast="nho" title="Lịch sử đánh giá" text="Đây là lần đầu tiên của hồ sơ này." />{profile}</>;
  }

  const count = (direction: ChangeDirection) => memory.changes.filter((change) => change.direction === direction).length;
  const better = count("better");
  const worse = count("worse");
  const past = memory.recent_assessments.slice().reverse();
  const columns: Column[] = [
    ...past.map(({ id, metadata, changes }) => ({ id, label: when(metadata.timestamp), risk: metadata.risk, changes: changes ?? [] })),
    { id: "current", label: "Lần này", risk: result.risk, changes: memory.changes },
  ];

  return (
    <>
      <Ask
        cast="nho"
        title={memory.changes.length ? "Bạn đã thay đổi những gì" : "Chưa có gì thay đổi"}
        text={memory.changes.length
          ? `So với lần trước có ${memory.changes.length} thay đổi${better ? `, ${better} tốt hơn` : ""}${worse ? `, ${worse} cần chú ý` : ""}.`
          : "Các câu trả lời giống hệt lần trước."}
      />
      <div className="stack enter">
        <Trend result={result} past={past} />
        <section className="card" aria-labelledby="diff-title">
          <h2 id="diff-title" className="title-2">So với lần trước</h2>
          {memory.changes.length ? (
            <ul className="mt-1 divide-y divide-line">
              {memory.changes.map(({ field, label, previous, current, unit, direction }) => (
                <li key={field} className="grid grid-cols-[minmax(0,1fr)_auto] items-center gap-x-3 gap-y-0.5 py-3 md:grid-cols-[minmax(0,1fr)_minmax(0,1fr)_110px]">
                  <span className="font-semibold">{label}</span>
                  <span className="tabular-nums max-md:row-start-2"><span className="text-muted">{show(previous)}</span> <span aria-hidden="true">→</span><span className="sr-only">thành</span> <b className="font-semibold">{show(current)}</b>{unit ? <span className="text-sm text-muted"> {unit}</span> : null}</span>
                  <span className={clsx("chip justify-self-end", TONE[direction].chip)}>{TONE[direction].label}</span>
                </li>
              ))}
            </ul>
          ) : <p className="mt-1 text-muted">Không mục nào khác đi.</p>}
          <More className="border-t border-line" summary={`Xem cả ${columns.length} lần`}>
            <HistoryTable columns={columns} />
            {memory.assessment_count > past.length ? <p className="mt-3 text-sm text-muted">Bảng hiện {past.length} lần gần nhất trong {memory.assessment_count} lần đã lưu.</p> : null}
          </More>
        </section>
        <div className="md:hidden">{profile}</div>
      </div>
    </>
  );
}

const W = 804;
const H = 190;

/** Chỉ nối các lần cùng một phiên bản mô hình; điểm của mô hình triệu chứng không phải xác suất. */
function Trend({ result, past }: { result: PredictionResult; past: PredictionResult["memory_context"]["recent_assessments"] }) {
  if (result.model.task === "symptoms") return null;
  const version = result.memory_context.prediction_comparison?.current_model_version;
  const same = past.filter(({ metadata }) => metadata.model_version === version);
  const points = [
    ...same.map(({ id, metadata }) => ({ id, label: when(metadata.timestamp), value: metadata.probability })),
    { id: "current", label: "Lần này", value: result.probability },
  ];
  const skipped = past.length - same.length;
  if (points.length < 2) return <p className="card text-muted">Chưa vẽ được đường ước tính: các lần trước chạy bằng mô hình khác nên không so được phần trăm.</p>;

  const { low_max, high_min } = result.model.risk_bands;
  const marks = [{ value: low_max, label: "Mốc trung bình" }, { value: high_min ?? 0.7, label: "Mốc cao" }];
  const top = Math.min(1, Math.max(...marks.map(({ value }) => value), ...points.map(({ value }) => value)) + 0.1);
  const x = (index: number) => 180 + (index * (W - 240)) / (points.length - 1);
  const y = (value: number) => 24 + (1 - value / top) * (H - 58);
  return (
    <section className="card" aria-labelledby="trend-title">
      <h2 id="trend-title" className="title-2">Ước tính qua các lần</h2>
      <div className="overflow-x-auto" tabIndex={0} role="region" aria-label="Biểu đồ ước tính, cuộn ngang nếu cần">
        <svg viewBox={`0 0 ${W} ${H}`} className="mt-2 block w-full min-w-[560px]" role="img" aria-label={points.map(({ label, value }) => `${label}: ${percent(value)}`).join("; ")}>
          {marks.map(({ value, label }) => (
            <g key={label}>
              <line x1="0" x2={W} y1={y(value)} y2={y(value)} className="stroke-[#c3ccd8]" />
              <text x="0" y={y(value) - 6} fontSize="13" className="fill-muted">{label} {percent(value)}</text>
            </g>
          ))}
          <polyline points={points.map(({ value }, index) => `${x(index)},${y(value)}`).join(" ")} pathLength={1} fill="none" strokeWidth="2" className="line-draw stroke-primary" />
          {points.map(({ id, label, value }, index) => (
            <g key={id}>
              <circle cx={x(index)} cy={y(value)} r="6" strokeWidth="2" className="point-in fill-primary stroke-white" style={{ "--i": index } as CSSProperties} />
              {/* Viền trắng để số vẫn đọc được khi nằm trên đường mốc. */}
              <text x={x(index)} y={y(value) - 13} textAnchor="middle" fontSize="15" fontWeight="600" strokeWidth="5" paintOrder="stroke" className="fill-ink stroke-white">{percent(value)}</text>
              <text x={x(index)} y={H - 6} textAnchor="middle" fontSize="14" className="fill-muted">{label}</text>
            </g>
          ))}
        </svg>
      </div>
      {skipped ? <p className="mt-2 text-sm text-muted">Không vẽ {skipped} lần chạy bằng mô hình khác, vì không so được phần trăm.</p> : null}
    </section>
  );
}

function HistoryTable({ columns }: { columns: Column[] }) {
  const scroller = useRef<HTMLDivElement>(null);
  // Màn hẹp: mở bảng ở phía "Lần này".
  useEffect(() => {
    const box = scroller.current;
    const details = box?.closest("details");
    const toEnd = () => { if (box) box.scrollLeft = box.scrollWidth; };
    details?.addEventListener("toggle", toEnd);
    return () => details?.removeEventListener("toggle", toEnd);
  }, []);

  return (
    <>
      <p className="mb-2 flex flex-wrap items-center gap-2 text-sm text-muted">
        {Object.values(TONE).map(({ label, chip }) => <span key={label} className={clsx("chip", chip)}>{label}</span>)} so với lần liền trước
      </p>
      <div ref={scroller} className="relative overflow-x-auto" tabIndex={0} role="region" aria-label="Bảng các lần đánh giá, cuộn ngang nếu cần">
        <table className="data-table">
          <caption className="sr-only">Mỗi cột là một lần đánh giá, từ cũ đến mới. Chỉ có các mục từng thay đổi.</caption>
          <thead><tr><th scope="col" className="text-muted">Mục</th>{columns.map(({ id, label }) => <th key={id} scope="col" className="tabular-nums">{label}</th>)}</tr></thead>
          <tbody>
            <tr>
              <th scope="row">Mức nguy cơ</th>
              {columns.map(({ id, risk }) => <td key={id}><span className="inline-flex items-center gap-1.5"><i aria-hidden="true" className="h-2.5 w-2.5 rounded-full" style={{ background: RISK_COLORS[risk] }} />{RISK_LABELS[risk]}</span></td>)}
            </tr>
            {buildRows(columns).map(({ field, label, unit, values, directions }) => (
              <tr key={field}>
                <th scope="row">{label}{unit ? <span className="text-sm text-muted"> ({unit})</span> : null}</th>
                {columns.map(({ id }, index) => {
                  const direction = directions[index];
                  return <td key={id} className="tabular-nums">{direction ? <span className={clsx("chip !text-[15px]", TONE[direction].chip)}>{show(values[index])}<span className="sr-only">, {TONE[direction].label}</span></span> : <span className="text-muted">{show(values[index])}</span>}</td>;
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
