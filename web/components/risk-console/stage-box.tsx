"use client";

import { useEffect, useRef, useState } from "react";

import type { Scene, Stage } from "@/lib/stage/stage";

let loading: Promise<Stage | null> | undefined;

/** Tải three.js một lần, sau khi trang đã dùng được. null: máy không vẽ được 3D. */
function loadStage() {
  loading ??= import("@/lib/stage/stage").then((module) => module.create()).catch(() => null);
  return loading;
}

/** undefined trong lúc tải. */
export function useStage() {
  const [stage, setStage] = useState<Stage | null>();
  useEffect(() => {
    let mounted = true;
    void loadStage().then((loaded) => { if (mounted) setStage(loaded); });
    return () => { mounted = false; };
  }, []);
  return stage;
}

/** Ô giữ chỗ cho cảnh 3D dùng chung. Mọi thông tin trong cảnh đều có bằng chữ ở bên cạnh. */
export function StageBox({ scene }: { scene: Scene }) {
  const box = useRef<HTMLDivElement>(null);
  const stage = useStage();
  useEffect(() => { stage?.set(scene); }, [stage, scene]);
  useEffect(() => {
    const element = box.current;
    if (!stage || !element) return;
    stage.place(element);
    // Chờ màn hình kế tiếp nhận khung trước, để cảnh bay sang thay vì biến mất.
    return () => queueMicrotask(() => stage.leave(element));
  }, [stage]);
  return <div ref={box} aria-hidden="true" className="stage-box" />;
}
