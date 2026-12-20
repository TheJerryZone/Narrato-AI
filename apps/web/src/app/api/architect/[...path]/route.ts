import { NextRequest, NextResponse } from "next/server";
import { getApiRequestHeaders } from "@/lib/api/client";
import { getApiBaseUrl } from "@/lib/env";

const ALLOWED_PREFIXES = new Set([
  "universes",
  "workspaces",
  "ai",
  "relationship-types",
]);

function buildTargetUrl(segments: string[], search: string): string | null {
  if (segments.length === 0 || !ALLOWED_PREFIXES.has(segments[0])) {
    return null;
  }
  for (const segment of segments) {
    if (!segment || segment === "." || segment === ".." || segment.includes("\\")) {
      return null;
    }
  }
  const encodedPath = segments.map((s) => encodeURIComponent(s)).join("/");
  return `${getApiBaseUrl()}/api/v1/${encodedPath}${search}`;
}

async function proxy(
  request: NextRequest,
  context: { params: Promise<{ path: string[] }> },
): Promise<NextResponse> {
  const { path } = await context.params;
  const targetUrl = buildTargetUrl(path, request.nextUrl.search);
  if (!targetUrl) {
    return NextResponse.json(
      { error: { code: "not_found", message: "Unknown API path" } },
      { status: 404 },
    );
  }

  const headers = await getApiRequestHeaders();
  const contentType = request.headers.get("content-type");
  if (contentType) {
    headers.set("content-type", contentType);
  }

  const hasBody = !["GET", "HEAD"].includes(request.method);
  const body = hasBody ? await request.arrayBuffer() : undefined;

  let upstream: Response;
  try {
    upstream = await fetch(targetUrl, {
      method: request.method,
      headers,
      body: body && body.byteLength > 0 ? body : undefined,
      cache: "no-store",
    });
  } catch {
    return NextResponse.json(
      { error: { code: "api_unavailable", message: "API service unavailable" } },
      { status: 503 },
    );
  }

  const responseHeaders = new Headers();
  for (const headerName of [
    "content-type",
    "content-disposition",
    "x-content-type-options",
    "x-request-id",
    "retry-after",
  ]) {
    const value = upstream.headers.get(headerName);
    if (value) responseHeaders.set(headerName, value);
  }
  responseHeaders.set("cache-control", "private, no-store");
  responseHeaders.set("vary", "Cookie");

  if (upstream.status === 204) {
    return new NextResponse(null, { status: 204, headers: responseHeaders });
  }

  const payload = await upstream.arrayBuffer();
  return new NextResponse(payload, {
    status: upstream.status,
    headers: responseHeaders,
  });
}

export const GET = proxy;
export const POST = proxy;
export const PUT = proxy;
export const PATCH = proxy;
export const DELETE = proxy;
