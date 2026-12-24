"use client";

import { QueryClient, QueryClientProvider, useMutation } from "@tanstack/react-query";
import { ArrowLeft, MessageCircle, Pencil, Stethoscope } from "lucide-react";
import { useEffect, useRef, useState } from "react";

import { createPrediction } from "@/lib/api";
import { assessmentInput, mergeSavedProfile } from "@/lib/profile-form";
import type { PatientInput, PatientProfile, PredictionResult } from "@/types/healthcare";

import { ChatDrawer } from "./risk-console/chat";
import { BLANK_INPUT } from "./risk-console/constants";
import { Intake, STEPS } from "./risk-console/intake";
import { ProfileField } from "./risk-console/profile-field";
import { Results } from "./risk-console/results";
import { Working } from "./risk-console/working";

const queryClient = new QueryClient();

/** Đủ để đám đông kịp vào chỗ; API trả sớm hơn thì màn hình chờ không lóe lên rồi tắt. */
const MIN_WORKING_MS = 2600;

export function RiskConsole() {
  return (
    <QueryClientProvider client={queryClient}>
      <RiskConsoleInner />
    </QueryClientProvider>
  );
}

const pause = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));

function RiskConsoleInner() {
  const [form, setForm] = useState<PatientInput>(BLANK_INPUT);
  const [view, setView] = useState<"form" | "result">("form");
  const [step, setStep] = useState(0);
  const [reached, setReached] = useState(0);
  const [chatOpen, setChatOpen] = useState(false);
  const [result, setResult] = useState<PredictionResult | null>(null);
  const [lastInput, setLastInput] = useState<PatientInput | null>(null);
  const [updatedFrom, setUpdatedFrom] = useState<PredictionResult | null>(null);
  const [confirmedMeasurements, setConfirmedMeasurements] = useState<string[]>([]);

  const mutation = useMutation({
    mutationFn: async ({ input, wait }: { input: PatientInput; wait: number }) => (await Promise.all([createPrediction(input), pause(wait)]))[0],
    onSuccess: (prediction, { input }) => {
      const savedInput = { ...input, patient_id: prediction.patient_id };
      setResult(prediction);
      setLastInput(savedInput);
      setForm(savedInput);
      setReached(STEPS.length);
      window.scrollTo({ top: 0 });
      setView("result");
    },
  });

  function goToStep(next: number) {
    setStep(next);
    setReached((current) => Math.max(current, next));
  }

  function editStep(next: number) {
    goToStep(next);
    setView("form");
    mutation.reset();
    window.scrollTo({ top: 0 });
  }

  function change(patch: Partial<PatientInput>) {
    setForm((current) => ({ ...current, ...patch }));
  }

  function selectProfile(id: string, profile?: PatientProfile) {
    // Chỉ giữ số đo vừa nhập khi chưa có mã. Đổi hồ sơ phải tách dữ liệu hai người.
    const base = form.patient_id ? BLANK_INPUT : form;
    const input = profile ? mergeSavedProfile(BLANK_INPUT, base, profile.input) : base;
    setForm({ ...input, patient_id: id || undefined });
    setReached(profile ? STEPS.length : form.patient_id ? 0 : reached);
    setResult(null);
    setLastInput(null);
    setUpdatedFrom(null);
    setConfirmedMeasurements([]);
    mutation.reset();
    window.scrollTo({ top: 0 });
  }

  function submit() {
    setUpdatedFrom(null);
    window.scrollTo({ top: 0 });
    mutation.mutate({ input: assessmentInput(form), wait: MIN_WORKING_MS });
  }

  /** Tính lại ngay trên trang kết quả sau khi người dùng trả lời thêm. */
  function answerQuestion(answers: PatientInput) {
    if (!lastInput || !result || mutation.isPending) return;
    setUpdatedFrom(result);
    mutation.mutate({ input: assessmentInput(answers), wait: 0 });
  }

  const working = mutation.isPending && view === "form";
  const showProfile = !working && view === "form" && step === 0;

  // Nút vừa bấm biến mất khi đổi màn hình: đưa tiêu điểm tới tiêu đề mới để bàn phím và trình đọc màn hình đi tiếp từ đó.
  const screen = working ? "working" : `${view}-${step}`;
  const shownScreen = useRef(screen);
  useEffect(() => {
    if (shownScreen.current === screen) return;
    shownScreen.current = screen;
    const heading = document.querySelector<HTMLElement>("main h1");
    if (!heading) return;
    heading.tabIndex = -1;
    heading.focus({ preventScroll: true });
  }, [screen]);

  return (
    <>
      <header className="sticky top-0 z-10 border-b border-line bg-panel">
        <div className={`page flex h-14 items-center gap-2 md:h-16 md:gap-4 ${view === "result" ? "results-width" : ""}`}>
          <span className="mr-auto flex shrink-0 items-center gap-1.5 font-bold text-primary md:gap-2.5 md:text-lg">
            <Stethoscope aria-hidden="true" className="icon" />
            <span className={showProfile && result ? "max-[480px]:sr-only" : "max-[360px]:sr-only"}>Sức khỏe AI</span>
          </span>
          <span className="hidden text-sm text-muted lg:inline">Nguyên mẫu học tập, không thay tư vấn y tế</span>
          {showProfile ? (
            <ProfileField value={form.patient_id ?? ""} onSelect={selectProfile} />
          ) : null}
          {working || !result ? null : view === "result" ? (
            <button type="button" className="btn btn-sm max-md:!px-2.5 max-md:text-sm" disabled={mutation.isPending} onClick={() => editStep(0)}><Pencil aria-hidden="true" className="icon-sm" />Sửa hồ sơ</button>
          ) : (
            <button type="button" className="btn btn-sm max-md:!px-2.5 max-md:text-sm" onClick={() => { setView("result"); window.scrollTo({ top: 0 }); }}>
              <ArrowLeft aria-hidden="true" className="icon-sm" />
              <span className={showProfile ? "max-[380px]:sr-only" : undefined}>Kết quả</span>
            </button>
          )}
          <button type="button" className="btn btn-sm max-md:!px-2.5 max-md:text-sm" onClick={() => setChatOpen(true)}><MessageCircle aria-hidden="true" className="icon max-md:hidden" />Hỏi đáp</button>
        </div>
      </header>

      {working ? (
        <Working input={mutation.variables.input} />
      ) : view === "form" || !result || !lastInput ? (
        <Intake key={form.patient_id} form={form} step={step} reached={reached} onStep={goToStep} onChange={change} onSubmit={submit} error={mutation.error} />
      ) : (
        <Results
          result={result}
          input={lastInput}
          updatedFrom={updatedFrom !== result ? updatedFrom : null}
          pending={mutation.isPending}
          error={mutation.error}
          confirmed={confirmedMeasurements}
          onConfirm={(signature) => setConfirmedMeasurements((current) => [...current, signature])}
          onEdit={editStep}
          onAnswer={answerQuestion}
        />
      )}
      <ChatDrawer open={chatOpen} onClose={() => setChatOpen(false)} />
    </>
  );
}
