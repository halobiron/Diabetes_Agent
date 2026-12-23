import { NextResponse } from "next/server";

const API_BASE_URL = process.env.API_BASE_URL ?? "http://127.0.0.1:8000";

/** Chuyển yêu cầu của trình duyệt tới FastAPI; mã truy cập chỉ nằm ở máy chủ. */
export async function forward(path: string, unavailable: string, body?: unknown) {
  const headers: HeadersInit = {};
  if (process.env.API_TOKEN) headers.Authorization = `Bearer ${process.env.API_TOKEN}`;
  if (body !== undefined) headers["Content-Type"] = "application/json";
  try {
    const response = await fetch(`${API_BASE_URL}${path}`, {
      method: body === undefined ? "GET" : "POST",
      headers,
      body: JSON.stringify(body),
      cache: "no-store",
    });
    return NextResponse.json(await response.json(), { status: response.status });
  } catch {
    return NextResponse.json({ detail: `${unavailable} Vui lòng kiểm tra backend và thử lại.` }, { status: 502 });
  }
}
