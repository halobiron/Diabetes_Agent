import { forward } from "@/lib/backend";

export const dynamic = "force-dynamic";

export function GET() {
  return forward("/v1/health", "Không kết nối được dịch vụ phân tích.");
}
