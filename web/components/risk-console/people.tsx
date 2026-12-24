"use client";

import { useEffect, useMemo, useRef, useState } from "react";

import { figureOf } from "@/lib/figure";
import { RISK_COLORS } from "@/lib/labels";
import type { PatientInput, RiskLevel } from "@/types/healthcare";

import { StageBox, useStage } from "./stage-box";

/** 100 người giống bạn: `count` người được tô màu, `saved` người giảm được. Không có 3D thì vẽ phẳng. */
export function People({ input, count, saved = 0, risk }: { input: PatientInput; count: number; saved?: number; risk: RiskLevel }) {
  const stage = useStage();
  const color = RISK_COLORS[risk];
  const scene = useMemo(() => ({ mode: "crowd" as const, F: figureOf(input), n: count, ghost: saved, color }), [input, count, saved, color]);
  if (stage !== null) return <StageBox scene={scene} />;
  return (
    <div role="img" aria-label={`${count} trong 100 người`} className="people" style={{ ["--count" as string]: color }}>
      {Array.from({ length: 100 }, (_, index) => (
        <svg key={index} viewBox="0 0 16 22" className={index < count ? "counted" : index < count + saved ? "saved" : undefined}>
          <circle cx="8" cy="5" r="3.6" />
          <path d="M2 20v-4.5a5 5 0 0 1 5-5h2a5 5 0 0 1 5 5V20a1.3 1.3 0 0 1-1.300 1.300H3.300A1.300 1.300 0 0 1 2 20z" />
        </svg>
      ))}
    </div>
  );
}

/** Số chạy tới giá trị mới cùng lúc với đám đông đổi màu. */
export function CountUp({ value }: { value: number }) {
  const [shown, setShown] = useState(0);
  const from = useRef(0);
  useEffect(() => {
    const start = from.current;
    if (start === value || window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      from.current = value;
      setShown(value);
      return;
    }
    let frame = 0;
    const begun = performance.now() + (start === 0 ? 550 : 0);
    const tick = (now: number) => {
      const progress = Math.max(0, Math.min(1, (now - begun) / 800));
      from.current = Math.round(start + (value - start) * (1 - (1 - progress) ** 3));
      setShown(from.current);
      if (progress < 1) frame = requestAnimationFrame(tick);
    };
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [value]);
  // Sau hiệu ứng chỉ giữ một bản số để khi sao chép không bị lặp (53 thành 5353).
  if (shown === value) return <>{value}</>;
  return <><span aria-hidden="true" className="select-none">{shown}</span><span className="sr-only">{value}</span></>;
}
