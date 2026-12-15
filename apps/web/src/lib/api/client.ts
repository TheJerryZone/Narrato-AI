import "server-only";

import createClient from "openapi-fetch";
import { headers } from "next/headers";
import type { paths } from "@narrato/contracts";
import { getSessionToken } from "@/lib/auth/session";
import { getApiBaseUrl } from "@/lib/env";

export async function getApiRequestHeaders(
  existing?: HeadersInit,
): Promise<Headers> {
  const [token, incomingHeaders] = await Promise.all([
    getSessionToken(),
    headers(),
  ]);
  const requestHeaders = new Headers(existing);
  const forwardedFor = incomingHeaders.get("x-forwarded-for");
  const clientIp =
    forwardedFor?.split(",", 1)[0]?.trim() ||
    incomingHeaders.get("x-real-ip")?.trim();
  const userAgent = incomingHeaders.get("user-agent");

  if (token) requestHeaders.set("Authorization", `Bearer ${token}`);
  if (clientIp) requestHeaders.set("X-Narrato-Client-IP", clientIp);
  if (userAgent) {
    requestHeaders.set("X-Narrato-Client-User-Agent", userAgent);
  }

  return requestHeaders;
}

export function getApiClient() {
  return createClient<paths>({
    baseUrl: getApiBaseUrl(),
    fetch: async (request) => {
      const headers = await getApiRequestHeaders(request.headers);
      return fetch(new Request(request, { headers, cache: "no-store" }));
    },
  });
}
