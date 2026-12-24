"use client";

import { useQuery } from "@tanstack/react-query";
import clsx from "clsx";
import { ArrowRight, Loader2 } from "lucide-react";
import { useMemo, useState, type ReactNode } from "react";

import { fetchKb, fetchKbEntity } from "@/lib/api";
import type { KbEntity, KbEvidenceRow, KbGraph, PredictionResult } from "@/types/healthcare";

import { CitationLink } from "./citation";
import { More } from "./controls";
import { Markdown } from "./markdown";

/** Thứ tự cột: can thiệp xử lý yếu tố nguy cơ, yếu tố nguy cơ dẫn tới bệnh, xét nghiệm chẩn đoán bệnh. */
const COLUMNS = [
  { label: "Intervention", title: "Can thiệp" },
  { label: "RiskFactor", title: "Yếu tố nguy cơ" },
  { label: "Condition", title: "Bệnh và tình trạng" },
  { label: "Test", title: "Xét nghiệm" },
];

const RELATIONS: Record<string, { outgoing: string; incoming: string; stroke: string }> = {
  INCREASES_RISK_OF: { outgoing: "làm tăng nguy cơ", incoming: "chịu nguy cơ tăng do", stroke: "stroke-high" },
  REDUCES_RISK_OF: { outgoing: "giúp giảm nguy cơ", incoming: "được giảm nguy cơ nhờ", stroke: "stroke-low" },
  ADDRESSES: { outgoing: "giúp cải thiện", incoming: "được cải thiện nhờ", stroke: "stroke-low" },
  INCLUDES: { outgoing: "gồm có", incoming: "là một phần của", stroke: "stroke-low" },
  DIAGNOSES: { outgoing: "dùng để chẩn đoán", incoming: "được chẩn đoán bằng", stroke: "stroke-primary" },
  SHOULD_TEST_WITH: { outgoing: "nên xét nghiệm bằng", incoming: "là lý do nên làm", stroke: "stroke-primary" },
};

/** Đồ thị tri thức đọc từ Neo4j, tô nổi phần đã dùng cho hồ sơ này. */
export function Knowledge({ result }: { result: PredictionResult }) {
  const kb = useQuery({ queryKey: ["kb"], queryFn: fetchKb });
  const [selected, setSelected] = useState<string | null>(null);
  const passages = useMemo(() => new Set(result.retrieved_context.map(({ evidence_id }) => evidence_id)), [result]);
  const used = useMemo(() => {
    const keys = new Set([...result.retrieved_context.flatMap(({ factors }) => factors), ...result.evidence_trail.map(({ feature }) => feature)]);
    const names = new Set(result.retrieved_context.flatMap(({ supports }) => supports));
    return new Set((kb.data?.entities ?? []).filter(({ key, name }) => (key && keys.has(key)) || names.has(name)).map(({ id }) => id));
  }, [kb.data, result]);

  if (kb.isPending) return <p role="status" className="card flex items-center gap-2 text-muted"><Loader2 aria-hidden="true" className="icon animate-spin" />Đang đọc đồ thị</p>;
  if (kb.isError) return <p role="alert" className="card font-semibold text-high">{kb.error.message}</p>;

  const { entities, relations, evidence_count, source_count } = kb.data;
  const current = entities.find(({ id }) => id === selected) ?? entities.find(({ id, label }) => label === "RiskFactor" && used.has(id)) ?? entities[0];
  if (!current) return <p className="card text-muted">Đồ thị đang trống.</p>;
  const linked = new Set(relations.flatMap(({ from, to }) => (from === current.id ? [to] : to === current.id ? [from] : [])));
  const node = (entity: KbEntity) => (
    <button
      type="button"
      aria-pressed={entity.id === current.id}
      onClick={() => setSelected(entity.id)}
      className={clsx("kb-node", entity.id === current.id ? "kb-node-selected" : used.has(entity.id) ? "kb-node-used" : linked.has(entity.id) && "kb-node-linked")}
    >
      {entity.name}
    </button>
  );

  return (
    <section className="card">
      <div className="mb-4 flex flex-wrap justify-between gap-x-4 gap-y-2 text-sm text-muted">
        {used.size ? <span><span className="chip chip-med">Nền vàng</span> đã dùng cho hồ sơ của bạn</span> : null}
        <span className="tabular-nums">{entities.length} mục · {relations.length} quan hệ · {evidence_count} đoạn trích · {source_count} nguồn</span>
      </div>
      <Graph graph={kb.data} current={current.id} node={node} />
      <div className="space-y-3 lg:hidden">
        {COLUMNS.map(({ label, title }) => (
          <div key={label}>
            <h3 className="mb-2 text-sm font-semibold text-muted">{title}</h3>
            <ul className="grid grid-cols-2 gap-2 md:grid-cols-3">{entities.filter((entity) => entity.label === label).map((entity) => <li key={entity.id}>{node(entity)}</li>)}</ul>
          </div>
        ))}
      </div>
      <div className="divider" />
      <EntityDetail key={current.id} entity={current} passages={passages} onSelect={setSelected} />
    </section>
  );
}

const NODE_W = 186;
const NODE_H = 44;
const ROW = 56;
const TOP = 34;
const COLUMN_X = [0, 205, 411, 616];

type Placed = { entity: KbEntity; x: number; y: number };

function edgePath(a: Placed, b: Placed) {
  const ay = a.y + NODE_H / 2;
  const by = b.y + NODE_H / 2;
  if (a.x === b.x) {
    const x = a.x + NODE_W;
    return `M${x} ${ay}C${x + 16} ${ay},${x + 16} ${by},${x} ${by}`;
  }
  const forward = a.x < b.x;
  const ax = forward ? a.x + NODE_W : a.x;
  const bx = forward ? b.x : b.x + NODE_W;
  const bend = (bx - ax) / 2;
  return `M${ax} ${ay}C${ax + bend} ${ay},${bx - bend} ${by},${bx} ${by}`;
}

function Graph({ graph: { entities, relations }, current, node }: { graph: KbGraph; current: string; node: (entity: KbEntity) => ReactNode }) {
  const columns = COLUMNS.map(({ label }) => entities.filter((entity) => entity.label === label));
  const rows = Math.max(...columns.map(({ length }) => length));
  const placed = new Map<string, Placed>(columns.flatMap((items, column) => items.map((entity, row) => [entity.id, { entity, x: COLUMN_X[column], y: TOP + ((rows - items.length) * ROW) / 2 + row * ROW }] as const)));
  const edges = relations.flatMap((relation) => {
    const a = placed.get(relation.from);
    const b = placed.get(relation.to);
    return a && b ? [{ ...relation, path: edgePath(a, b), active: relation.from === current || relation.to === current }] : [];
  }).sort((a, b) => Number(a.active) - Number(b.active));
  return (
    <svg viewBox={`0 0 ${COLUMN_X[3] + NODE_W} ${TOP + rows * ROW}`} className="hidden w-full overflow-visible lg:block" role="group" aria-label="Đồ thị tri thức">
      {COLUMNS.map(({ label, title }, index) => <text key={label} x={COLUMN_X[index] + NODE_W / 2} y={14} textAnchor="middle" className="fill-muted text-[13px] font-semibold">{title}</text>)}
      <g fill="none">
        {edges.map(({ from, to, type, path, active }) => <path key={`${from}-${type}-${to}`} d={path} strokeWidth={active ? 2 : 1} className={active ? clsx("kb-flow", RELATIONS[type]?.stroke ?? "stroke-muted") : "stroke-line"} />)}
      </g>
      {[...placed.values()].map(({ entity, x, y }) => <foreignObject key={entity.id} x={x} y={y} width={NODE_W} height={NODE_H}>{node(entity)}</foreignObject>)}
    </svg>
  );
}

type Group = Pick<KbEvidenceRow, "relation" | "outgoing" | "other_id" | "other_name"> & { rows: KbEvidenceRow[] };

function EntityDetail({ entity, passages, onSelect }: { entity: KbEntity; passages: Set<string>; onSelect: (id: string) => void }) {
  const detail = useQuery({ queryKey: ["kb-entity", entity.id], queryFn: () => fetchKbEntity(entity.id) });
  const isUsed = ({ evidence_id }: KbEvidenceRow) => passages.has(evidence_id);
  const usedFirst = (a: KbEvidenceRow, b: KbEvidenceRow) => Number(isUsed(b)) - Number(isUsed(a));

  // Sắp đoạn đã dùng lên trước rồi mới gộp, nên quan hệ và đoạn trích đã dùng đều đứng đầu.
  const groups = new Map<string, Group>();
  for (const row of [...(detail.data?.relations ?? [])].sort(usedFirst)) {
    const key = `${row.relation}|${row.outgoing}|${row.other_id}`;
    const group = groups.get(key) ?? { ...row, rows: [] };
    group.rows.push(row);
    groups.set(key, group);
  }

  return (
    <div className="pop" aria-live="polite">
      <h2 className="title-2">{entity.name}</h2>
      {entity.description ? <Markdown className="max-w-[70ch] text-muted">{entity.description}</Markdown> : null}
      {detail.isPending ? <p role="status" className="mt-3 flex items-center gap-2 text-muted"><Loader2 aria-hidden="true" className="icon animate-spin" />Đang đọc</p>
        : detail.isError ? <p role="alert" className="mt-3 font-semibold text-high">{detail.error.message}</p>
        : !groups.size ? <p className="mt-3 text-muted">Chưa có quan hệ nào kèm bằng chứng.</p>
        : (
          <ul className="mt-3 divide-y divide-line border-t border-line">
            {[...groups].map(([key, { relation, outgoing, other_id, other_name, rows }]) => (
              <li key={key}>
                <More summary={
                  <span className="flex min-w-0 flex-1 flex-wrap items-center gap-x-2 gap-y-0.5 py-2 font-normal">
                    <span className="text-muted">{RELATIONS[relation]?.[outgoing ? "outgoing" : "incoming"] ?? relation}</span>
                    <b className="font-semibold">{other_name}</b>
                    <span className="ml-auto flex items-center gap-2 text-sm text-muted">{rows.some(isUsed) ? <span className="chip chip-med">Đã dùng cho bạn</span> : null}<span className="tabular-nums">{rows.length} đoạn trích</span></span>
                  </span>
                }>
                  <ul className="space-y-4">
                    {rows.map((row) => (
                      <li key={row.evidence_id}>
                        {isUsed(row) ? <span className="chip chip-med mb-1">Đã dùng cho bạn</span> : null}
                        <Markdown className="max-w-[70ch] text-[15px]">{row.evidence}</Markdown>
                        <p className="mt-1 text-sm text-muted"><CitationLink citation={{ ...row, text: row.evidence }} /></p>
                      </li>
                    ))}
                  </ul>
                  <button type="button" className="btn-link" onClick={() => onSelect(other_id)}>Xem {other_name} <ArrowRight aria-hidden="true" className="icon-sm" /></button>
                </More>
              </li>
            ))}
          </ul>
        )}
    </div>
  );
}
