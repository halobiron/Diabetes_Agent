"use client";

import clsx from "clsx";
import { Check } from "lucide-react";
import { useEffect, useMemo, useState } from "react";

import { figureOf } from "@/lib/figure";
import type { PatientInput } from "@/types/healthcare";

import { Avatar, CAST, type CastId } from "./agents";
import { StageBox, useStage } from "./stage-box";

const WORK: Array<{ id: CastId; text: string }> = [
  { id: "mo", text: "Đọc hồ sơ và chấm điểm nguy cơ" },
  { id: "nho", text: "Xem lại lịch sử của hồ sơ" },
  { id: "chung", text: "Tìm bằng chứng y khoa liên quan" },
  { id: "luat", text: "Kiểm tra số đo với luật an toàn" },
  { id: "goi", text: "Soạn việc bạn nên làm" },
];

/**
 * Màn hình trong lúc chờ API. API trả kết quả một lần nên thứ tự các việc chỉ để giới thiệu;
 * việc cuối ở trạng thái đang làm cho tới khi có kết quả thật.
 */
export function Working({ input }: { input: PatientInput }) {
  const stage = useStage();
  const [current, setCurrent] = useState(0);
  useEffect(() => {
    const timer = window.setInterval(() => setCurrent((value) => Math.min(value + 1, WORK.length - 1)), 520);
    return () => window.clearInterval(timer);
  }, []);
  const symptoms = input.screening_mode === "symptoms";
  const scene = useMemo(() => ({ mode: symptoms ? ("solo" as const) : ("load" as const), F: figureOf(input) }), [input, symptoms]);

  return (
    <main className="page py-4 md:py-8">
      <div className="card mx-auto max-w-[960px]">
        <h1 className="title-1" role="status">{symptoms ? "Đang xem hồ sơ của bạn" : "Đang so bạn với 100 người có câu trả lời giống bạn"}</h1>
        {stage === null ? null : <div className="mt-4 [&>.stage-box]:h-[280px] md:[&>.stage-box]:h-[min(440px,52vh)]"><StageBox scene={scene} /></div>}
        <ul className="mt-5 grid gap-x-3 md:grid-cols-5">
          {WORK.map(({ id, text }, index) => (
            <li key={id} className={clsx("grid grid-cols-[44px_minmax(0,1fr)_20px] items-center gap-3 py-2 text-sm leading-snug transition-opacity duration-300 md:grid-cols-1 md:content-start md:justify-items-center md:gap-1.5 md:text-center", index > current && "opacity-40")}>
              <Avatar id={id} size={44} mood={index < current ? "happy" : index === current ? "think" : "neutral"} working={index === current} />
              <div><div className="text-muted">{CAST[id].name}</div><div className="font-semibold">{text}</div></div>
              <span className="h-5 text-low">{index < current ? <Check aria-hidden="true" className="icon" /> : null}</span>
            </li>
          ))}
        </ul>
      </div>
    </main>
  );
}
