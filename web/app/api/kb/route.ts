import { forward } from "@/lib/backend";

export const dynamic = "force-dynamic";

export function GET() {
  return forward("/v1/kb", "Không kết nối được dịch vụ tri thức.");
}
