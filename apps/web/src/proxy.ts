import { NextResponse, type NextRequest } from "next/server";
import { SESSION_COOKIE } from "@/lib/auth/constants";
import { proxyRedirect } from "@/lib/auth/proxy-decision";

export function proxy(request: NextRequest) {
  const destination = proxyRedirect(
    request.nextUrl,
    request.cookies.has(SESSION_COOKIE),
  );

  if (destination) {
    return NextResponse.redirect(new URL(destination, request.url));
  }

  const requestHeaders = new Headers(request.headers);
  requestHeaders.set(
    "x-narrato-request-path",
    `${request.nextUrl.pathname}${request.nextUrl.search}`,
  );

  return NextResponse.next({ request: { headers: requestHeaders } });
}

export const config = {
  matcher: ["/((?!_next/static|_next/image|favicon.ico).*)"],
};
