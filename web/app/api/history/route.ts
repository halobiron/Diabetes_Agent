import { forward } from "@/lib/backend";

export const dynamic = "force-dynamic";

export function GET(request: Request) {
  const { searchParams } = new URL(request.url);
  const query = new URLSearchParams({ limit: searchParams.get("limit") ?? "25" });
  const patientId = searchParams.get("patient_id");
  if (patientId) query.set("patient_id", patientId);
  return forward(`/v1/history?${query}`, "Không kết nối được dịch vụ lưu trữ.");
}
