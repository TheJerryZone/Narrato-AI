import { NextRequest, NextResponse } from "next/server";
import { getApiRequestHeaders } from "@/lib/api/client";
import { getApiBaseUrl } from "@/lib/env";

const READER_COOKIE = "narrato_reader";
const MAX_BODY = 16 * 1024;

const refuse = (status: number, code: string, message: string) =>
  NextResponse.json({ error: { code, message } }, { status });

async function proxy(
  request: NextRequest,
  context: { params: Promise<{ path: string[] }> },
): Promise<Response> {
  const { path } = await context.params;
  if (path.some((s) => !s || s === "." || s === ".." || s.includes("\\")))
    return refuse(404, "not_found", "Unknown API path");
  const target = `${getApiBaseUrl()}/api/v1/reading/${path
    .map(encodeURIComponent)
    .join("/")}${request.nextUrl.search}`;

  const headers = await getApiRequestHeaders();
  for (const name of ["content-type", "range", "if-none-match"]) {
    const value = request.headers.get(name);
    if (value) headers.set(name, value);
  }
  // Signed-out readers get a random id, set only once they start reading.
  const known = request.cookies.get(READER_COOKIE)?.value;
  const device =
    known ?? (path.at(-1) === "progress" ? crypto.randomUUID() : undefined);
  if (device) headers.set("X-Narrato-Reader", device.slice(0, 80));

  let body: string | undefined;
  if (!["GET", "HEAD"].includes(request.method)) {
    if (Number(request.headers.get("content-length") ?? 0) > MAX_BODY)
      return refuse(413, "payload_too_large", "Request body exceeds size limit");
    body = (await request.text()) || undefined;
    if (body && body.length > MAX_BODY)
      return refuse(413, "payload_too_large", "Request body exceeds size limit");
  }

  let upstream: Response;
  try {
    upstream = await fetch(target, {
      method: request.method,
      headers,
      body,
      cache: "no-store",
      signal: request.signal,
    });
  } catch {
    return refuse(503, "api_unavailable", "Narrato is unavailable right now");
  }
  const out = new Headers({ vary: "Cookie" });
  for (const name of [
    "content-type", "content-length", "content-range", "accept-ranges",
    "cache-control", "etag", "x-content-type-options",
  ]) {
    const value = upstream.headers.get(name);
    if (value) out.set(name, value);
  }
  if (!out.has("cache-control")) out.set("cache-control", "private, no-store");
  if (device && !known)
    out.append(
      "set-cookie",
      `${READER_COOKIE}=${device}; Path=/; Max-Age=31536000; HttpOnly; SameSite=Lax${
        request.nextUrl.protocol === "https:" ? "; Secure" : ""
      }`,
    );
  return new Response(upstream.body, { status: upstream.status, headers: out });
}

export const GET = proxy;
export const POST = proxy;
export const PUT = proxy;
export const DELETE = proxy;
