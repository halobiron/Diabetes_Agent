import clsx from "clsx";
import { Accessibility, Apple, Brain, Check, ChevronDown, Cigarette, Droplet, Footprints, HeartPulse, Minus, Plus, Salad, Wine, X, type LucideIcon } from "lucide-react";
import type { ReactNode } from "react";

import type { GroupItem, GroupKey } from "@/lib/choices";
import type { PatientInput } from "@/types/healthcare";

const ICONS: Record<GroupKey, LucideIcon> = {
  high_chol: Droplet,
  stroke: Brain,
  heart_disease_or_attack: HeartPulse,
  diff_walk: Accessibility,
  phys_activity: Footprints,
  fruits: Apple,
  veggies: Salad,
  smoker: Cigarette,
  heavy_alcohol_consump: Wine,
};

export function Option({ pressed, onClick, children, className }: { pressed: boolean; onClick: () => void; children: ReactNode; className?: string }) {
  return (
    <button type="button" aria-pressed={pressed} onClick={onClick} className={clsx("option", className)}>
      {children}
    </button>
  );
}

/** Có, Không, Chưa rõ. */
export function YesNoUnknown({ value, onChange }: { value: boolean | null; onChange: (value: boolean | null) => void }) {
  return (
    <div className="grid grid-cols-3 gap-3">
      <Option pressed={value === true} onClick={() => onChange(true)}>Có</Option>
      <Option pressed={value === false} onClick={() => onChange(false)}>Không</Option>
      <Option pressed={value === null} onClick={() => onChange(null)} className="option-unknown">Chưa rõ</Option>
    </div>
  );
}

export function FamilyQuestion({ value, onChange }: { value: boolean | null; onChange: (value: boolean | null) => void }) {
  return (
    <fieldset className="min-w-0">
      <legend className="title-3">Bố, mẹ, anh chị em ruột có ai mắc tiểu đường không?</legend>
      <p className="mb-3 text-sm text-muted">Tính cả người đã mất. Không tính ông bà, cô chú, họ hàng.</p>
      <YesNoUnknown value={value} onChange={onChange} />
    </fieldset>
  );
}

/** Chỉ ghi "Không" cho các ô còn trống khi người dùng xác nhận cả nhóm. */
export function TileGroup({ items, values, onChange }: { items: GroupItem[]; values: PatientInput; onChange: (patch: Partial<PatientInput>) => void }) {
  const complete = items.every(({ key }) => values[key] != null);
  const chosen = items.some(({ key }) => values[key] === true);
  const all = (value: (key: GroupKey) => boolean | null) => {
    onChange(Object.fromEntries(items.map(({ key }) => [key, value(key)])));
  };
  return (
    <div>
      <div className="grid gap-2.5 md:grid-cols-2 md:gap-3">
        {items.map(({ key, label }) => {
          const Icon = ICONS[key];
          return (
            <Option key={key} pressed={values[key] === true} onClick={() => onChange({ [key]: values[key] !== true ? true : complete ? false : null })} className="option-row last:odd:col-span-full">
              <Icon aria-hidden="true" className="icon" />
              <span>{label}</span>
              <span aria-hidden="true" className="tick"><Check className="icon-sm" /></span>
            </Option>
          );
        })}
      </div>
      <div className="mt-3 grid grid-cols-2 gap-3">
        <Option pressed={complete} onClick={() => all((key) => values[key] === true)}>{chosen ? "Không có các mục còn lại" : "Không có điều nào"}</Option>
        <Option pressed={!complete && !chosen} onClick={() => all((key) => values[key] || null)} className="option-unknown">{chosen ? "Các mục còn lại chưa rõ" : "Chưa rõ"}</Option>
      </div>
    </div>
  );
}

/** `start`: giá trị của lần bấm +/− đầu tiên khi ô còn trống. */
export function NumberField({ id, label, unit, value, min, max, step, start, onChange }: { id: string; label: string; unit: string; value: number | null; min: number; max: number; step: number; start: number; onChange: (value: number | null) => void }) {
  const nudge = (by: number) => onChange(value == null ? start : Math.min(max, Math.max(min, Math.round((value + by) * 10) / 10)));
  return (
    <div>
      <label className="label" htmlFor={id}>{label}</label>
      <div className="number-field">
        <button type="button" onClick={() => nudge(-step)} aria-label={`Giảm ${label}`}><Minus aria-hidden="true" className="icon" /></button>
        <div className="flex items-center justify-center gap-1.5">
          <input
            id={id}
            type="number"
            inputMode="decimal"
            min={min}
            max={max}
            step={step}
            placeholder="––"
            value={value ?? ""}
            onChange={(event) => onChange(event.target.value === "" ? null : Number(event.target.value))}
            // Vừa đủ số đang gõ, để số và đơn vị cùng nằm giữa ô.
            style={{ width: `${Math.max(2, String(value ?? "").length) + 0.4}ch` }}
          />
          <span className="pt-0.5 text-[15px] text-muted">{unit}</span>
        </div>
        <button type="button" onClick={() => nudge(step)} aria-label={`Tăng ${label}`}><Plus aria-hidden="true" className="icon" /></button>
      </div>
    </div>
  );
}

/** Thanh trượt cho câu trả lời không bắt buộc: chưa chạm thì là "Chưa rõ", xóa được sau khi chọn. */
export function OptionalRange({ id, label, value, min, max, format, onChange }: { id: string; label: string; value: number | null; min: number; max: number; format: (value: number) => string; onChange: (value: number | null) => void }) {
  return (
    <div>
      <div className="flex min-h-11 items-center justify-between gap-3">
        <label className="text-sm font-semibold" htmlFor={id}>{label}</label>
        {value == null ? (
          <span className="chip">Chưa rõ</span>
        ) : (
          <button type="button" onClick={() => onChange(null)} aria-label={`Xóa câu trả lời: ${label}`} className="-mr-2 inline-flex min-h-11 items-center gap-1 px-2">
            <span className="chip chip-info tabular-nums">{format(value)}</span>
            <X aria-hidden="true" className="icon-sm text-muted" />
          </button>
        )}
      </div>
      <input
        id={id}
        type="range"
        min={min}
        max={max}
        value={value ?? min}
        aria-valuetext={value == null ? "Chưa rõ" : format(value)}
        onChange={(event) => onChange(Number(event.target.value))}
        // Núm đang đứng ở mức thấp nhất nên chạm vào đúng mức đó không sinh sự kiện change.
        onClick={(event) => { if (value == null) onChange(Number(event.currentTarget.value)); }}
      />
      <div className="flex justify-between text-sm tabular-nums text-muted"><span>{min}</span><span>{max}</span></div>
    </div>
  );
}

/** Phần mở rộng gập được. */
export function More({ summary, open, className, children }: { summary: ReactNode; open?: boolean; className?: string; children: ReactNode }) {
  return (
    <details open={open} className={clsx("more", className)}>
      <summary>{summary} <ChevronDown aria-hidden="true" className="icon-sm" /></summary>
      <div className="pb-2 pt-1">{children}</div>
    </details>
  );
}
