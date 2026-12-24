import { ArrowRight, ChevronDown, FolderOpen, Loader2, X } from "lucide-react";
import { flushSync } from "react-dom";
import { useRef, useState, type FormEvent } from "react";

import { fetchPatientProfile } from "@/lib/api";
import type { PatientProfile } from "@/types/healthcare";

const DEMO_ID = "DEMO-CAO";

type Props = {
  value: string;
  onSelect: (id: string, profile?: PatientProfile) => void;
};

export function ProfileField({ value, onSelect }: Props) {
  const dialog = useRef<HTMLDialogElement>(null);
  const input = useRef<HTMLInputElement>(null);
  const session = useRef(0);
  const [draft, setDraft] = useState(value);
  const [error, setError] = useState("");
  const [missing, setMissing] = useState(false);
  const [loading, setLoading] = useState(false);
  const id = draft.trim();
  const title = value ? "Đổi hồ sơ" : "Nạp hồ sơ";

  function edit(text: string) {
    setDraft(text);
    setError("");
    setMissing(false);
  }

  function fillDemo() {
    if (loading) return;
    edit(DEMO_ID);
    input.current?.focus();
  }

  function open() {
    session.current += 1;
    setLoading(false);
    flushSync(() => edit(value));
    dialog.current?.showModal();
    input.current?.select();
  }

  function select(next: string, profile?: PatientProfile) {
    dialog.current?.close();
    onSelect(next, profile);
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (!id || id === value || loading || missing) return;
    if (!/^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$/.test(id)) {
      setError("Bắt đầu bằng chữ không dấu hoặc số. Mã có thể chứa dấu chấm, gạch nối và gạch dưới.");
      input.current?.focus();
      return;
    }
    const current = session.current;
    setLoading(true);
    setError("");
    try {
      const profile = await fetchPatientProfile(id);
      // Người dùng có thể đóng hộp thoại trong lúc chờ.
      if (!dialog.current?.open || session.current !== current) return;
      if (profile) select(profile.patient_id, profile);
      else setMissing(true);
    } catch (cause) {
      if (session.current !== current) return;
      setError(cause instanceof Error ? cause.message : "Không nạp được hồ sơ. Vui lòng thử lại.");
    } finally {
      if (session.current === current) setLoading(false);
    }
  }

  return (
    <>
      <button
        type="button"
        className="btn-link min-w-0 rounded-lg px-1 max-md:text-sm"
        aria-haspopup="dialog"
        aria-label={value ? `Đổi hồ sơ, mã hiện tại ${value}` : title}
        title={value || title}
        onClick={open}
      >
        <FolderOpen aria-hidden="true" className="icon" />
        <span className="max-w-[18ch] truncate" aria-live="polite">{value || title}</span>
        {value ? <ChevronDown aria-hidden="true" className="icon-sm max-[380px]:hidden" /> : null}
      </button>
      <dialog
        ref={dialog}
        aria-labelledby="profile-title"
        className="m-auto w-[calc(100%-2rem)] max-w-[420px] rounded-[14px] bg-panel p-0 text-ink backdrop:bg-ink/35"
        onClick={(event) => { if (event.target === event.currentTarget) dialog.current?.close(); }}
        onKeyDown={(event) => {
          if (event.key !== "F2" || event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return;
          event.preventDefault();
          fillDemo();
        }}
      >
        <form onSubmit={submit} className="p-5 md:p-6">
          <div className="mb-4 flex items-center justify-between">
            <h2 id="profile-title" className="title-2">{title}</h2>
            <button type="button" className="btn-icon -mr-2 -my-2" aria-label="Đóng" onClick={() => dialog.current?.close()}><X aria-hidden="true" className="icon" /></button>
          </div>
          <div className="mb-2 flex flex-wrap items-center justify-between gap-x-2">
            <label htmlFor="patient-id" className="text-[15px] font-semibold">Mã hồ sơ</label>
            <button
              type="button"
              className="btn-link -my-2 text-sm disabled:text-muted"
              aria-keyshortcuts="F2"
              aria-label={`Điền mã ${DEMO_ID}`}
              disabled={loading}
              onClick={fillDemo}
            >
              {DEMO_ID}
              <kbd className="rounded border border-line bg-canvas px-1.5 font-sans text-xs leading-5 text-muted">F2</kbd>
            </button>
          </div>
          <div className="flex gap-2">
            <input
              ref={input}
              id="patient-id"
              className="text-field w-0 flex-1 placeholder:text-muted"
              value={draft}
              onChange={(event) => edit(event.target.value)}
              readOnly={loading}
              maxLength={64}
              autoCapitalize="none"
              autoComplete="off"
              spellCheck={false}
              aria-describedby="patient-id-status"
              aria-invalid={!!error || missing}
              placeholder="Nhập mã hồ sơ"
            />
            <button type="submit" className="btn btn-primary !px-4 max-[360px]:!px-2" disabled={!id || id === value || loading || missing}>
              Nạp {loading ? <Loader2 aria-hidden="true" className="icon-sm animate-spin" /> : <ArrowRight aria-hidden="true" className="icon-sm" />}
            </button>
          </div>
          <div id="patient-id-status" role="status" className="mt-3 text-sm text-muted">
            {loading ? "Đang nạp hồ sơ…" : error ? <span className="text-high">{error}</span> : missing ? (
              <>
                <p>Chưa tìm thấy hồ sơ. Kiểm tra lại mã hoặc dùng mã này cho hồ sơ mới.</p>
                <button type="button" className="btn-link" onClick={() => select(id)}>Dùng mã này</button>
              </>
            ) : value ? "Đổi hồ sơ sẽ thay các thông tin đang nhập." : "Các số đo bạn vừa nhập sẽ được giữ lại."}
          </div>
          {value ? <button type="button" className="btn-link mt-2" disabled={loading} onClick={() => select("")}>Nhập hồ sơ mới</button> : null}
        </form>
      </dialog>
    </>
  );
}
