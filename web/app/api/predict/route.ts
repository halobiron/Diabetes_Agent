import { forward } from "@/lib/backend";

export const dynamic = "force-dynamic";

export async function POST(request: Request) {
  return forward("/v1/predict", "Không kết nối được dịch vụ phân tích.", await request.json());
}
