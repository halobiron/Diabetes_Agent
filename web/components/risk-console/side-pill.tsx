"use client";

import { useLayoutEffect, useRef } from "react";

/** Nền xanh lướt tới mục đang chọn. Đặt cùng cấp với danh sách trong một khối `relative`. */
export function SidePill() {
  const ref = useRef<HTMLSpanElement>(null);
  useLayoutEffect(() => {
    const pill = ref.current;
    const current = pill?.parentElement?.querySelector<HTMLElement>("[aria-current]");
    if (!pill || !current) return;
    const first = !pill.style.height;
    if (first) pill.style.transition = "none";
    pill.style.transform = `translateY(${current.getBoundingClientRect().top - pill.parentElement!.getBoundingClientRect().top}px)`;
    pill.style.height = `${current.offsetHeight}px`;
    if (first) {
      void pill.offsetHeight;
      pill.style.transition = "";
    }
  });
  return <span ref={ref} aria-hidden="true" className="side-pill" />;
}
