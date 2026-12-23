import { forward } from "@/lib/backend";

export const dynamic = "force-dynamic";

export async function GET(_request: Request, { params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return forward(`/v1/kb/entities/${encodeURIComponent(id)}`, "Không kết nối được dịch vụ tri thức.");
}
