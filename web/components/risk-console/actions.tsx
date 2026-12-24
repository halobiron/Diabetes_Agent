import clsx from "clsx";
import { Apple, Check, CigaretteOff, CircleCheck, ExternalLink, Footprints, HeartPulse, Scale, Trophy, type LucideIcon } from "lucide-react";

import { peopleAfter } from "@/lib/actions";
import type { Action, Measure } from "@/types/healthcare";

import { Avatar } from "./agents";
import { Markdown } from "./markdown";

/** Hình minh họa theo mã can thiệp trong cơ sở tri thức; mã mới chưa có hình thì dùng dấu tích. */
const ICONS: Record<string, LucideIcon> = { lifestyle_program: Trophy, smoking_cessation: CigaretteOff, physical_activity_150: Footprints, fruit_veg: Apple, weight_loss: Scale, bp_control: HeartPulse };

type Props = { measures: Measure[]; others: Action[]; probability: number; tried: string | null; onTry: (id: string | null) => void };

/** Danh sách việc duy nhất của kết quả. Việc có mức giảm đã công bố thì chạm được để đổi hình 100 người ở đầu trang. */
export function Actions({ measures, others, probability, tried, onTry }: Props) {
  // Nguy cơ thấp thì 100 người quá ít để thấy khác biệt sau khi làm tròn.
  const base = probability < 0.1 ? 1000 : 100;
  const before = peopleAfter(probability, 0, base);
  return (
    <section className="card" aria-labelledby="actions-title">
      <div className="flex items-center gap-3">
        <Avatar id="goi" size={44} mood={measures.length ? "happy" : "neutral"} />
        <div>
          <h2 id="actions-title" className="title-2">Bạn nên làm gì</h2>
          {measures.length ? <p className="text-sm text-muted">Trong {base.toLocaleString("vi-VN")} người giống bạn, <b className="font-semibold text-ink">{before} người</b> mắc bệnh. Làm từng việc thì còn:</p> : null}
        </div>
      </div>
      {measures.length ? (
        <>
          <ul className="mt-4 grid gap-3 lg:grid-cols-2">
            {measures.map((measure) => <MeasureTile key={measure.id} measure={measure} before={before} after={peopleAfter(probability, measure.effect.percent, base)} on={measure.id === tried} onTry={onTry} />)}
          </ul>
          <p className="mt-3 text-sm text-muted">Mức giảm dựa trên nghiên cứu, chỉ mang tính minh họa và không cộng dồn.</p>
        </>
      ) : null}
      {others.length ? (
        <ul className={clsx("divide-y divide-line", measures.length ? "mt-4 border-t border-line" : "mt-1")}>
          {others.map(({ text }) => (
            <li key={text} className="grid grid-cols-[24px_minmax(0,1fr)] gap-x-3 py-3 text-[15px] leading-relaxed">
              <Check aria-hidden="true" className="icon mt-0.5 text-primary" />
              <Markdown>{text}</Markdown>
            </li>
          ))}
        </ul>
      ) : null}
    </section>
  );
}

function MeasureTile({ measure: { id, text, detail, effect }, before, after, on, onTry }: { measure: Measure; before: number; after: number; on: boolean; onTry: Props["onTry"] }) {
  const Icon = ICONS[id] ?? CircleCheck;
  const { percent, percent_max: upTo, per, study, citation } = effect;
  const source = [study, citation.publisher, citation.year].filter(Boolean).join(", ");
  const lastSpace = source.lastIndexOf(" ") + 1; // biểu tượng đi liền chữ cuối, không rớt xuống dòng riêng
  return (
    <li className={clsx("flex flex-col rounded-xl border transition-colors", on ? "border-primary bg-primary-soft" : "border-line hover:border-primary")}>
      <button type="button" aria-pressed={on} onClick={() => onTry(on ? null : id)} className="grid flex-1 grid-cols-[24px_minmax(0,1fr)] gap-x-3 rounded-xl p-4 pb-1.5 text-left">
        <Icon aria-hidden="true" className="icon mt-0.5 text-primary" />
        <span className="flex h-full flex-col justify-between gap-2">
          <span>
            <span className="block font-semibold leading-snug">{text}</span>
            {detail ? <span className="mt-1 block text-[15px] leading-relaxed text-muted">Gợi ý: {detail}</span> : null}
          </span>
          <span>
            <span className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1">
              <span><b className="whitespace-nowrap text-xl font-bold tabular-nums text-primary">Giảm {percent}{upTo ? `–${upTo}` : ""}%</b>{per ? <span className="text-sm text-muted"> cho {per}</span> : null}</span>
              <span className="whitespace-nowrap tabular-nums">{before} → <b className="text-xl font-bold">{after}</b> người</span>
            </span>
            <TenPeople percent={percent} />
          </span>
        </span>
      </button>
      {citation.url ? (
        <a href={citation.url} target="_blank" rel="noreferrer" className="px-4 pb-3.5 pl-[52px] text-[13px] leading-snug text-muted underline-offset-4 hover:text-primary hover:underline">
          {source.slice(0, lastSpace)}<span className="whitespace-nowrap">{source.slice(lastSpace)}<ExternalLink aria-hidden="true" className="ml-1 inline h-3 w-3" /></span><span className="sr-only"> (mở trang nguồn)</span>
        </a>
      ) : <span className="px-4 pb-3.5 pl-[52px] text-[13px] leading-snug text-muted">{source}</span>}
    </li>
  );
}

const PERSON = "M10 1.4a3.6 3.6 0 1 0 0 7.2 3.6 3.6 0 0 0 0-7.2zM4 20v-4.500a5 5 0 0 1 5-5h2a5 5 0 0 1 5 5V20a1.300 1.300 0 0 1-1.300 1.300H5.300A1.300 1.300 0 0 1 4 20z";

/** Mười người sẽ mắc bệnh, phần tô xanh tránh được. */
function TenPeople({ percent }: { percent: number }) {
  const row = Array.from({ length: 10 }, (_, index) => <path key={index} d={PERSON} transform={`translate(${index * 20})`} />);
  return (
    <svg aria-hidden="true" viewBox="0 0 200 22" className="mt-1.5 h-auto w-full max-w-[260px]">
      <g className="fill-[#ccd4df]">{row}</g>
      <svg width={percent * 2} height="22" overflow="hidden" className="fill-primary">{row}</svg>
    </svg>
  );
}
