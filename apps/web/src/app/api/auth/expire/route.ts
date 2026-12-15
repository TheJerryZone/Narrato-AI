import { NextResponse, type NextRequest } from "next/server";
import { SESSION_COOKIE } from "@/lib/auth/constants";
import { clearSessionCookie } from "@/lib/auth/session";
import { safeInternalPath } from "@/lib/auth/redirects";

export async function GET(request: NextRequest) {
  const next = safeInternalPath(request.nextUrl.searchParams.get("next"));
  const loginUrl = new URL("/login", request.url);
  loginUrl.searchParams.set("notice", "expired");
  if (next) loginUrl.searchParams.set("next", next);

  await clearSessionCookie();
  const response = NextResponse.redirect(loginUrl);
  response.cookies.delete(SESSION_COOKIE);
  return response;
}
