import clsx from "clsx";
import type { CSSProperties } from "react";

import { featureLabel, formatFeatureValue } from "@/lib/labels";
import type { PredictionResult } from "@/types/healthcare";

import { More } from "./controls";

const NEGLIGIBLE = 0.005;

/** Từng yếu tố làm tăng hay giảm nguy cơ, so với câu trả lời thường gặp trong dữ liệu. */
export function Factors({ result }: { result: PredictionResult }) {
  // Mục chưa trả lời chỉ mang giá trị giữ chỗ, không phải thông tin của người dùng.
  const features = result.feature_explanation.features.filter(({ defaulted }) => !defaulted).sort((a, b) => b.impact - a.impact);
  const strong = features.filter(({ impact }) => Math.abs(impact) >= NEGLIGIBLE);
  const weak = features.filter(({ impact }) => Math.abs(impact) < NEGLIGIBLE);
  const levelOnly = result.model.task === "symptoms";

  if (!features.length) return <p className="mt-1 text-muted">Chưa có phân tích từng yếu tố cho lần này.</p>;
  const min = Math.min(0, ...strong.map(({ impact }) => impact));
  const max = Math.max(0, ...strong.map(({ impact }) => impact));
  // Chừa đủ chỗ cho chữ "Giảm" dù phần giảm rất nhỏ.
  const left = min < 0 ? Math.max(-min, (max - min) * 0.14) : 0;
  const span = max + left || 1;
  const zero = (left / span) * 100;
  return (
    <>
      <p className="text-sm text-muted">So với câu trả lời thường gặp trong dữ liệu.</p>
      <div className="mt-3" style={{ "--zero": `${zero}%` } as CSSProperties}>
        <div aria-hidden="true" className="hidden min-h-8 grid-cols-[200px_minmax(0,1fr)_92px] items-center gap-4 text-[13px] font-semibold text-muted md:grid">
          <span />
          <span className="relative h-5">
            {left ? <span className="absolute whitespace-nowrap pr-2" style={{ right: `${100 - zero}%` }}>Giảm</span> : null}
            <span className={clsx("absolute", left > 0 && "pl-2")} style={{ left: `${zero}%` }}>Tăng</span>
          </span>
          <span className="text-right">{levelOnly ? "" : "Điểm %"}</span>
        </div>
        {strong.map(({ feature, value, impact }, index) => {
          const up = impact > 0;
          return (
            <div key={feature} className="driver-row" style={{ "--i": index } as CSSProperties}>
              <div><div className="text-[15px] font-semibold leading-snug">{featureLabel(feature)}</div><div className="text-sm text-muted">{formatFeatureValue(feature, value)}</div></div>
              <div aria-hidden="true" className="driver-track">
                <i className={clsx("bar-grow absolute top-0 h-4", up ? "rounded-r bg-high" : "rounded-l bg-primary")} style={{ [up ? "left" : "right"]: `${up ? zero : 100 - zero}%`, width: `${(Math.abs(impact) / span) * 100}%`, transformOrigin: up ? "left" : "right" }} />
              </div>
              <div className="text-right font-semibold tabular-nums">
                {levelOnly ? (up ? "Tăng" : "Giảm") : <><span className="sr-only">{up ? "Tăng" : "Giảm"} </span>{up ? "+" : "−"}{(Math.abs(impact) * 100).toFixed(1).replace(".", ",")}</>}
              </div>
            </div>
          );
        })}
      </div>
      {weak.length ? (
        <More className="mt-1 border-t border-line" summary={`${weak.length} yếu tố gần như không ảnh hưởng`}>
          <p className="text-sm text-muted">{weak.map(({ feature, value }) => `${featureLabel(feature)}: ${formatFeatureValue(feature, value)}`).join(" · ")}</p>
        </More>
      ) : null}
    </>
  );
}
