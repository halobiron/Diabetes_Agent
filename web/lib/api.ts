import type { ChatReply, KbEntityDetail, KbGraph, PatientInput, PatientProfile, PredictionResult } from "@/types/healthcare";

export async function fetchPatientProfile(patientId: string): Promise<PatientProfile | null> {
  const response = await fetch(`/api/patients/${encodeURIComponent(patientId)}`, { cache: "no-store" });
  const payload = await response.json();
  if (response.status === 404) return null;
  if (!response.ok) throw new Error(typeof payload?.detail === "string" ? payload.detail : "Chưa đọc được hồ sơ. Vui lòng thử lại.");
  return payload as PatientProfile;
}

/** Lỗi 422 trả về danh sách; các lỗi value_error do API viết bằng tiếng Việt, nêu rõ số đo sai. */
function predictionError(detail: unknown): string {
  if (typeof detail === "string") return detail;
  const messages = Array.isArray(detail) ? detail.filter((item) => item?.type === "value_error").map((item) => String(item.msg)) : [];
  return messages.length ? messages.join(" ") : "Không thể phân tích hồ sơ. Vui lòng kiểm tra dữ liệu và thử lại.";
}

export async function createPrediction(input: PatientInput): Promise<PredictionResult> {
  const response = await fetch("/api/predict", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify(input),
  });

  const payload = await response.json();

  if (!response.ok) {
    throw new Error(predictionError(payload?.detail));
  }

  return payload as PredictionResult;
}

export async function askQuestion(question: string): Promise<ChatReply> {
  const response = await fetch("/api/chat", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ question }),
  });

  const payload = await response.json();

  if (!response.ok) {
    const detail = typeof payload?.detail === "string" ? payload.detail : "Không thể trả lời câu hỏi lúc này. Vui lòng thử lại.";
    throw new Error(detail);
  }

  return payload as ChatReply;
}

async function getJson<T>(path: string, fallback: string): Promise<T> {
  const response = await fetch(path, { cache: "no-store" });
  const payload = await response.json();
  if (!response.ok) {
    throw new Error(typeof payload?.detail === "string" ? payload.detail : fallback);
  }
  return payload as T;
}

export function fetchKb(): Promise<KbGraph> {
  return getJson<KbGraph>("/api/kb", "Không đọc được cơ sở tri thức.");
}

export function fetchKbEntity(id: string): Promise<KbEntityDetail> {
  return getJson<KbEntityDetail>(`/api/kb/entities/${encodeURIComponent(id)}`, "Không đọc được chi tiết thực thể.");
}
