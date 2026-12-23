import type { ChatReply, KbEntityDetail, KbGraph, PatientInput, PatientProfile, PredictionResult } from "@/types/healthcare";

export async function fetchPatientProfile(patientId: string): Promise<PatientProfile | null> {
  const response = await fetch(`/api/patients/${encodeURIComponent(patientId)}`, { cache: "no-store" });
  const payload = await response.json();
  if (response.status === 404) return null;
  if (!response.ok) throw new Error(errorMessage(payload?.detail, "Chưa đọc được hồ sơ. Vui lòng thử lại."));
  return payload as PatientProfile;
}

/** Lỗi 422 trả về danh sách; các lỗi value_error do API viết bằng tiếng Việt, nêu rõ số đo sai. */
function errorMessage(detail: unknown, fallback: string): string {
  if (typeof detail === "string") return detail;
  const messages = Array.isArray(detail) ? detail.filter((item) => item?.type === "value_error").map((item) => String(item.msg)) : [];
  return messages.length ? messages.join(" ") : fallback;
}

async function callApi<T>(path: string, fallback: string, body?: unknown): Promise<T> {
  const response = await fetch(path, {
    method: body === undefined ? "GET" : "POST",
    headers: body === undefined ? undefined : { "Content-Type": "application/json" },
    body: JSON.stringify(body),
    cache: "no-store",
  });
  const payload = await response.json();
  if (!response.ok) throw new Error(errorMessage(payload?.detail, fallback));
  return payload as T;
}

export function createPrediction(input: PatientInput): Promise<PredictionResult> {
  return callApi("/api/predict", "Không thể phân tích hồ sơ. Vui lòng kiểm tra dữ liệu và thử lại.", input);
}

export function askQuestion(question: string): Promise<ChatReply> {
  return callApi("/api/chat", "Không thể trả lời câu hỏi lúc này. Vui lòng thử lại.", { question });
}

export function fetchKb(): Promise<KbGraph> {
  return callApi("/api/kb", "Không đọc được cơ sở tri thức.");
}

export function fetchKbEntity(id: string): Promise<KbEntityDetail> {
  return callApi(`/api/kb/entities/${encodeURIComponent(id)}`, "Không đọc được chi tiết thực thể.");
}
