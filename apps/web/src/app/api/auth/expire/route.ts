import { NextResponse, type NextRequest } from "next/server";
import { getMe } from "@/lib/api/data";
import { ApiError, normalizeApiError } from "@/lib/api/errors";
import { SESSION_COOKIE } from "@/lib/auth/constants";
import { clearSessionCookie, getSessionToken } from "@/lib/auth/session";
import { safeInternalPath } from "@/lib/auth/redirects";

export async function GET(request: NextRequest) {
  const next = safeInternalPath(request.nextUrl.searchParams.get("next"));
  const destination = next ?? "/deck";
  const sessionToken = await getSessionToken();
  let shouldClearSession = !sessionToken;

  if (sessionToken) {
    try {
      await getMe();
      shouldClearSession = false;
    } catch (error) {
      const normalized = normalizeApiError(error);
      shouldClearSession =
        normalized instanceof ApiError && normalized.status === 401;
    }
  }

  if (!shouldClearSession) {
    return NextResponse.redirect(new URL(destination, request.url));
  }

  const loginUrl = new URL("/login", request.url);
  loginUrl.searchParams.set("notice", "expired");
  if (next) loginUrl.searchParams.set("next", next);

  await clearSessionCookie();
  const response = NextResponse.redirect(loginUrl);
  response.cookies.delete(SESSION_COOKIE);
  return response;
}
