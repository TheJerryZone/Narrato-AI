import { NextRequest, NextResponse } from "next/server";
import { getApiRequestHeaders } from "@/lib/api/client";
import { SESSION_COOKIE } from "@/lib/auth/constants";
import { getApiBaseUrl } from "@/lib/env";

const MAX_PROXY_BODY_BYTES = 11 * 1024 * 1024;
const MAX_UPLOAD_BODY_BYTES = 61 * 1024 * 1024;

const ALLOWED_PREFIXES = new Set([
  "universes",
  "workspaces",
  "ai",
  "relationship-types",
]);

async function readBoundedBody(
  request: NextRequest,
  maxBytes: number,
): Promise<Uint8Array | "too_large"> {
  const declared = request.headers.get("content-length");
  if (declared !== null) {
    const parsed = Number(declared);
    if (Number.isFinite(parsed) && parsed > maxBytes) {
      return "too_large";
    }
  }
  if (!request.body) return new Uint8Array(0);
  const reader = request.body.getReader();
  const chunks: Uint8Array[] = [];
  let total = 0;
  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      if (value) {
        total += value.byteLength;
        if (total > maxBytes) {
          await reader.cancel();
          return "too_large";
        }
        chunks.push(value);
      }
    }
  } finally {
    reader.releaseLock();
  }
  const merged = new Uint8Array(total);
  let offset = 0;
  for (const chunk of chunks) {
    merged.set(chunk, offset);
    offset += chunk.byteLength;
  }
  return merged;
}

function buildTargetUrl(segments: string[], search: string): string | null {
  const publishing = segments[0] === "organizations" && segments[2] === "publishing";
  if (!publishing && !ALLOWED_PREFIXES.has(segments[0] ?? "")) {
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

  if (
    process.env.AUTH_MODE !== "development" &&
    !request.cookies.has(SESSION_COOKIE)
  ) {
    return NextResponse.json(
      { error: { code: "authentication_required", message: "Authentication is required" } },
      { status: 401 },
    );
  }

  const headers = await getApiRequestHeaders();
  const contentType = request.headers.get("content-type");
  if (contentType) {
    headers.set("content-type", contentType);
  }

  const hasBody = !["GET", "HEAD"].includes(request.method);
  let body: Uint8Array | undefined;
  if (hasBody) {
    const upload = path.length === 3 && path[2] === "assets";
    if (upload) {
      // Confirm the session and universe before buffering a large file.
      const allowed = await fetch(buildTargetUrl(path.slice(0, 2), "")!, {
        headers,
        cache: "no-store",
      }).catch(() => null);
      if (!allowed?.ok) {
        return NextResponse.json(
          { error: { code: "upload_refused", message: "This upload is not allowed" } },
          { status: allowed?.status ?? 503 },
        );
      }
    }
    const readResult = await readBoundedBody(
      request,
      upload ? MAX_UPLOAD_BODY_BYTES : MAX_PROXY_BODY_BYTES,
    );
    if (readResult === "too_large") {
      return NextResponse.json(
        { error: { code: "payload_too_large", message: "Request body exceeds size limit" } },
        { status: 413 },
      );
    }
    body = readResult;
  }

  let upstream: Response;
  try {
    upstream = await fetch(targetUrl, {
      method: request.method,
      headers,
      body: body && body.byteLength > 0 ? Buffer.from(body) : undefined,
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
