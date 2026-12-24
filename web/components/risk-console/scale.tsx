import clsx from "clsx";

import { bandOf, vn } from "@/lib/measurements";
import type { MeasurementBand, MeasurementScale } from "@/types/healthcare";

const TONES: Record<MeasurementBand["tone"], string> = { neutral: "#7b8798", success: "#1b7a4b", warning: "#d79a1e", danger: "#b5382a" };

type Props = {
  scale: Pick<MeasurementScale, "title" | "unit" | "display_min" | "display_max" | "bands">;
  value: number | null;
  /** Có thì thanh kéo được. */
  onChange?: (value: number) => void;
  heading?: boolean;
};

/** Vị trí của một số đo trên các vùng tham khảo. */
export function Scale({ scale, value, onChange, heading = true }: Props) {
  const { title, unit, bands, display_min: low, display_max: high } = scale;
  const at = (x: number) => Math.max(0, Math.min(100, ((x - low) / (high - low)) * 100));
  const current = value == null ? undefined : bandOf(bands, value);
  // Hai mốc quá sát nhau thì mốc sau xuống dòng dưới trên màn hẹp.
  const ticks: Array<{ tick: number; low: boolean }> = [];
  for (const { min } of bands) {
    const before = ticks.at(-1);
    if (min !== null) ticks.push({ tick: min, low: before !== undefined && !before.low && at(min) - at(before.tick) < 9 });
  }
  const status = value == null ? (onChange ? "Nhập số hoặc kéo trên thanh" : "Chưa đo") : current?.label;

  return (
    <div>
      <div className="flex flex-wrap items-baseline justify-between gap-x-3 text-sm">
        {heading ? <h3 className="font-semibold">{title}</h3> : <span />}
        <span className="text-muted">
          {value == null ? null : <><b className="font-semibold tabular-nums text-ink">{vn(value)} {unit}</b>{status ? " · " : ""}</>}
          {status}
        </span>
      </div>
      <div className="scale-bar" {...(onChange ? {} : { role: "img", "aria-label": `${title}: ${value == null ? "chưa đo" : `${vn(value)} ${unit}`}. ${status ?? ""}` })}>
        {bands.map((band) => (
          <i key={band.label} title={band.label} className={clsx(band === current && "current")} style={{ width: `${at(band.max ?? high) - at(band.min ?? low)}%`, background: TONES[band.tone] }} />
        ))}
        {onChange ? (
          <input
            type="range"
            min={low}
            max={high}
            value={value ?? low}
            aria-label={`${title}, kéo để chọn`}
            aria-valuetext={value == null ? "Chưa nhập" : `${value} ${unit}`}
            onChange={(event) => onChange(Number(event.target.value))}
            className={clsx("scale-range", value == null && "scale-range-empty")}
          />
        ) : value == null ? null : (
          <b className="scale-mark" style={{ left: `${at(value)}%` }} />
        )}
      </div>
      <div className={clsx("scale-ticks", onChange && "mt-2")}>
        {ticks.map(({ tick, low: lowRow }) => <span key={tick} className={clsx(lowRow && "low-row")} style={{ left: `${at(tick)}%` }}>{vn(tick)}</span>)}
      </div>
    </div>
  );
}
