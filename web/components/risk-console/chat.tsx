"use client";

import { useMutation } from "@tanstack/react-query";
import { Loader2, Send, X } from "lucide-react";
import { useEffect, useRef, useState, type FormEvent } from "react";

import { askQuestion } from "@/lib/api";
import type { ChatReply } from "@/types/healthcare";

import { Avatar } from "./agents";
import { CitationLink } from "./citation";
import { Markdown } from "./markdown";

const EXAMPLES = [
  "Chẩn đoán đái tháo đường bằng xét nghiệm nào?",
  "Béo phì ảnh hưởng đến nguy cơ tiểu đường thế nào?",
  "Chế độ ăn nào phù hợp cho người tiền đái tháo đường?",
];

/** Khung Hỏi đáp trượt từ bên phải; câu hỏi và câu trả lời còn nguyên khi đóng rồi mở lại. */
export function ChatDrawer({ open, onClose }: { open: boolean; onClose: () => void }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [draft, setDraft] = useState("");
  const mutation = useMutation({ mutationFn: askQuestion });
  const asked = mutation.variables;

  useEffect(() => {
    if (open) dialog.current?.showModal();
    else dialog.current?.close();
  }, [open]);

  function ask(text: string) {
    const question = text.trim();
    if (question.length < 2 || mutation.isPending) return;
    setDraft("");
    mutation.mutate(question);
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    ask(draft);
  }

  return (
    <dialog ref={dialog} className="drawer" aria-labelledby="chat-title" onClose={onClose} onClick={(event) => { if (event.target === event.currentTarget) onClose(); }}>
      <header className="flex items-center gap-3 border-b border-line px-4 py-4 md:px-6">
        <Avatar id="chung" size={44} mood={mutation.isPending ? "think" : mutation.data ? "happy" : "wave"} />
        <div className="min-w-0 flex-1">
          <h2 id="chat-title" className="title-2">Hỏi đáp về đái tháo đường</h2>
          <p className="text-sm text-muted">Trả lời từ tài liệu y khoa, có dẫn nguồn</p>
        </div>
        <button type="button" className="btn-icon" onClick={onClose} aria-label="Đóng"><X aria-hidden="true" className="icon" /></button>
      </header>

      <div className="overflow-y-auto p-4 md:p-6">
        {asked === undefined ? (
          <>
            <p className="text-muted">Bạn có thể thử:</p>
            <ul className="mt-2 grid gap-2">
              {EXAMPLES.map((example) => (
                <li key={example}><button type="button" onClick={() => ask(example)} className="option option-row w-full !border-line text-[15px] !font-normal">{example}</button></li>
              ))}
            </ul>
          </>
        ) : (
          <>
            <p className="mb-4 ml-12 rounded-xl bg-primary-soft px-3.5 py-2.5">{asked}</p>
            {mutation.isPending ? <p role="status" className="text-muted">Cô Chứng đang tìm trong tài liệu…</p> : null}
            {mutation.error ? <p role="alert" className="font-semibold text-high">{mutation.error.message}</p> : null}
            {mutation.data ? <Answer reply={mutation.data} /> : null}
          </>
        )}
      </div>

      <form onSubmit={submit} className="flex gap-2 border-t border-line p-4 md:px-6">
        <label htmlFor="chat-question" className="sr-only">Câu hỏi</label>
        <input id="chat-question" value={draft} maxLength={500} onChange={(event) => setDraft(event.target.value)} placeholder="Nhập câu hỏi của bạn" className="text-field flex-1" />
        <button type="submit" className="btn btn-primary" disabled={mutation.isPending || draft.trim().length < 2} aria-label="Gửi câu hỏi">
          {mutation.isPending ? <Loader2 aria-hidden="true" className="icon animate-spin" /> : <Send aria-hidden="true" className="icon" />}
        </button>
      </form>
    </dialog>
  );
}

function Answer({ reply }: { reply: ChatReply }) {
  const { trace } = reply;
  if (reply.status === "urgent") {
    return (
      <div role="alert" className="rounded-[10px] bg-high-soft p-4">
        <Markdown>{reply.answer}</Markdown>
      </div>
    );
  }
  return (
    <div className="space-y-4" aria-live="polite">
      <Markdown>{reply.answer}</Markdown>

      {reply.citations.length > 0 ? (
        <ol className="divide-y divide-line border-y border-line">
          {reply.citations.map((item, index) => (
            <li key={item.evidence_id} className="py-3">
              <details>
                <summary className="cursor-pointer text-sm font-semibold">
                  [{index + 1}] {item.title} <span className="font-normal text-muted">· điểm {item.final_score.toFixed(2)}</span>
                </summary>
                <Markdown className="mt-2 text-[15px]">{item.text}</Markdown>
                <p className="mt-2 text-sm text-muted">
                  {/* Tên nguồn đã có ở tiêu đề phía trên. */}
                  <CitationLink citation={{ ...item, source_title: item.publisher ? "" : item.source_title }} /> · cách tìm: {item.via === "graph+semantic" ? "ngữ nghĩa + đồ thị" : "ngữ nghĩa"}
                </p>
              </details>
            </li>
          ))}
        </ol>
      ) : null}

      {trace.best_score !== undefined ? <details>
        <summary className="cursor-pointer text-sm font-semibold text-muted hover:text-ink">Cách hệ thống truy xuất (vết RAG)</summary>
        <ol className="mt-2 list-decimal space-y-1 pl-5 text-sm leading-relaxed">
          <li>Nhúng câu hỏi bằng <code>{trace.embedding_model}</code>.</li>
          <li>
            So khớp cosine với {trace.passages_in_index} đoạn trong chỉ mục, tính cả từng cặp câu (điểm cao nhất {trace.best_score.toFixed(2)});
            chỉ giữ đoạn từ {trace.min_relevance}, còn {trace.passages_above_floor ?? 0} đoạn.
          </li>
          <li>
            Đồ thị tri thức ({trace.kb_source}): yếu tố nguy cơ nhận ra trong câu hỏi: {trace.graph_factors.join(", ") || "không có"};
            {" "}{trace.graph_linked ?? 0} đoạn được cộng {trace.graph_boost} điểm.
          </li>
          <li>Đoạn tiếng Việt được cộng {trace.vietnamese_boost} điểm; nguồn tiếng Anh chỉ đứng trước khi khớp câu hỏi rõ hơn.</li>
          <li>
            Xếp theo điểm cuối; {trace.generation && trace.generation !== "extractive"
              ? <>mô hình <code>{trace.generation}</code> viết câu trả lời từ các đoạn này</>
              : "ghép câu trích thành câu trả lời"}, kèm trích dẫn.
          </li>
        </ol>
      </details> : null}
    </div>
  );
}
