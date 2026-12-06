import { NextRequest, NextResponse } from "next/server";

type RouteContext = { params: Promise<{ path: string[] }> };

const DATASET_ID = /^[a-f0-9]{32}$/;
const CONVERSATION_ID = /^[a-f0-9]{32}$/;
const REPORT_ID = /^[a-f0-9]{32}$/;
const MAX_BODY_BYTES = 16 * 1024;

export const dynamic = "force-dynamic";

function allowedPath(method: string, path: string[]): boolean {
  if (method === "GET" && path.length === 1 && path[0] === "datasets") return true;
  if (path[0] !== "datasets" || !DATASET_ID.test(path[1] ?? "")) return false;
  if (method === "GET" && path.length === 3 && path[2] === "conversations") return true;
  if (method === "GET" && path.length === 3 && path[2] === "reports") return true;
  if (method === "POST" && path.length === 3 && path[2] === "reports") return true;
  if (method === "POST" && path.length === 3 && path[2] === "chat") return true;
  if (method === "GET" && path.length === 5 && path[2] === "reports" && path[4] === "download" && REPORT_ID.test(path[3] ?? "")) return true;
  if (method === "DELETE" && path.length === 4 && path[2] === "reports" && REPORT_ID.test(path[3] ?? "")) return true;
  if (
    (method === "GET" || method === "DELETE") &&
    path.length === 4 &&
    path[2] === "chat" &&
    CONVERSATION_ID.test(path[3] ?? "")
  ) return true;
  return false;
}

async function proxy(request: NextRequest, context: RouteContext) {
  const { path } = await context.params;
  const method = request.method;
  if (!allowedPath(method, path)) {
    return NextResponse.json({ message: "This CompanyIQ API operation is not available." }, { status: 404 });
  }

  const backendOrigin = process.env.COMPANYIQ_BACKEND_URL ?? "http://127.0.0.1:8000";
  let target: URL;
  try {
    target = new URL(`/api/v1/${path.map(encodeURIComponent).join("/")}`, backendOrigin);
  } catch {
    return NextResponse.json({ message: "The backend service URL is not configured correctly." }, { status: 503 });
  }
  if (method === "GET" && path[2] === "conversations") {
    const limit = request.nextUrl.searchParams.get("limit");
    if (limit) target.searchParams.set("limit", limit);
  }

  let body: string | undefined;
  if (method === "POST") {
    body = await request.text();
    if (new TextEncoder().encode(body).byteLength > MAX_BODY_BYTES) {
      return NextResponse.json({ message: "The chat request is too large." }, { status: 413 });
    }
  }

  try {
    const upstream = await fetch(target, {
      method,
      headers: method === "POST" ? { "Content-Type": "application/json" } : undefined,
      body,
      cache: "no-store",
      signal: AbortSignal.timeout(35_000),
    });
    if (upstream.status === 204) return new NextResponse(null, { status: 204 });
    const responseBody = await upstream.arrayBuffer();
    return new NextResponse(responseBody, {
      status: upstream.status,
      headers: {
        "Content-Type": upstream.headers.get("content-type") ?? "application/json",
        ...(upstream.headers.get("content-disposition") ? { "Content-Disposition": upstream.headers.get("content-disposition")! } : {}),
        "Cache-Control": "no-store",
      },
    });
  } catch {
    return NextResponse.json(
      { message: "CompanyIQ could not reach the analysis service. Check that the backend is running and retry." },
      { status: 502 },
    );
  }
}

export const GET = proxy;
export const POST = proxy;
export const DELETE = proxy;
