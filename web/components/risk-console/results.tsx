"use client";

import { BookOpen, Check, Copy, History, LayoutDashboard, type LucideIcon } from "lucide-react";
import { useState, type ReactNode } from "react";

import type { PatientInput, PredictionResult } from "@/types/healthcare";

import { Details } from "./details";
import { Overview } from "./overview";
import { PatientHistory } from "./patient-history";
import { SidePill } from "./side-pill";

type TabId = "home" | "history" | "details";

type Props = {
  result: PredictionResult;
  input: PatientInput;
  /** Kết quả ngay trước khi người dùng trả lời thêm. */
  updatedFrom: PredictionResult | null;
  pending: boolean;
  error: Error | null;
  confirmed: string[];
  onConfirm: (signature: string) => void;
  onEdit: (step: number) => void;
  onAnswer: (answer: PatientInput) => void;
};

export function Results(props: Props) {
  const { result } = props;
  const [selected, setSelected] = useState<TabId>("home");
  const tabs: Array<{ id: TabId; label: string; Icon: LucideIcon; panel: ReactNode }> = [
    { id: "home", label: "Kết quả", Icon: LayoutDashboard, panel: <Overview key={result.request_id} {...props} /> },
    { id: "history", label: "Lịch sử", Icon: History, panel: <PatientHistory result={result} /> },
    { id: "details", label: "Chi tiết", Icon: BookOpen, panel: <Details result={result} /> },
  ];
  const current = tabs.find(({ id }) => id === selected) ?? tabs[0];

  const buttons = (className?: string) => tabs.map(({ id, label, Icon }) => (
    <button key={id} type="button" aria-current={id === current.id ? "page" : undefined} onClick={() => { setSelected(id); window.scrollTo({ top: 0 }); }} className={className}>
      <Icon aria-hidden="true" className="icon" />{label}
    </button>
  ));

  return (
    <div className="shell results-width">
      <aside className="side">
        <nav aria-label="Các phần của kết quả" className="relative"><SidePill />{buttons("side-item")}</nav>
        <div className="mt-6 border-t border-line px-3 pt-4">
          <p className="text-sm text-muted">Mã hồ sơ</p>
          <div className="flex items-center justify-between"><b className="break-all text-[13px] font-semibold">{result.patient_id}</b><CopyId id={result.patient_id} /></div>
        </div>
      </aside>
      <main key={current.id} aria-busy={props.pending} className="enter min-w-0">{current.panel}</main>
      <nav aria-label="Các phần của kết quả" className="bottom-nav">{buttons()}</nav>
    </div>
  );
}

export function CopyId({ id, label }: { id: string; label?: string }) {
  const [copied, setCopied] = useState(false);
  async function copy() {
    try {
      await navigator.clipboard.writeText(id);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1800);
    } catch {
      /* Clipboard can be blocked; the code stays selectable on screen. */
    }
  }
  return (
    <button type="button" onClick={copy} aria-label={copied ? "Đã chép mã hồ sơ" : "Chép mã hồ sơ"} className={label ? "btn btn-sm" : "btn-icon"}>
      {copied ? <Check aria-hidden="true" className="icon-sm text-low" /> : <Copy aria-hidden="true" className="icon-sm" />}
      {label ? (copied ? "Đã chép" : label) : null}
    </button>
  );
}
