import { useEffect, useState } from "react";

import type { Mood, Reaction } from "@/lib/reactions";

import { Avatar, CAST, type CastId } from "./agents";

/** Tiêu đề của mỗi màn hình: nhân vật phụ trách, câu hỏi, và câu đáp khi có câu trả lời mới. */
export function Ask({ cast, title, text, mood = "neutral", reaction = null }: { cast: CastId; title: string; text: string; mood?: Mood; reaction?: Reaction | null }) {
  const said = reaction?.text;
  const [talking, setTalking] = useState(false);
  useEffect(() => {
    setTalking(said !== undefined);
    const timer = window.setTimeout(() => setTalking(false), 1100);
    return () => window.clearTimeout(timer);
  }, [said]);

  return (
    <div className="mb-4 grid grid-cols-[48px_minmax(0,1fr)] items-center gap-3 md:mb-6 md:gap-4">
      <Avatar id={cast} size={48} mood={talking ? "talk" : reaction?.mood ?? mood} />
      <div>
        <h1 className="title-1">{title}</h1>
        <p aria-live="polite" className="text-muted max-md:min-h-[3.2em]">
          <span key={said} className={said ? "pop block font-semibold" : "block"} style={said ? { color: CAST[cast].ink } : undefined}>
            {CAST[cast].name}: {said ?? text}
          </span>
        </p>
      </div>
    </div>
  );
}
