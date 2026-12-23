import { forward } from "@/lib/backend";

export const dynamic = "force-dynamic";

export async function POST(request: Request) {
  return forward("/v1/chat", "Không kết nối được dịch vụ hỏi đáp.", await request.json());
}
