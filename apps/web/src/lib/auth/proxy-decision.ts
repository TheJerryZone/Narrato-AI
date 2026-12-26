const PUBLIC_PATHS = new Set([
  "/",
  "/login",
  "/register",
  "/forgot-password",
  "/reset-password",
  "/verify-email",
  "/invitations/accept",
  "/api/auth/expire",
  "/discover",
  "/favicon.ico",
  "/robots.txt",
  "/sitemap.xml",
]);

// The API decides which works a signed-out reader may open.
const PUBLIC_PREFIXES = ["/_next/", "/read/", "/creators/", "/api/reading/"];

const STATIC_ASSET = /\.(?:avif|css|gif|ico|jpe?g|js|json|png|svg|webp|woff2?)$/i;

function isPublicPath(pathname: string): boolean {
  return (
    PUBLIC_PATHS.has(pathname) ||
    PUBLIC_PREFIXES.some((prefix) => pathname.startsWith(prefix)) ||
    STATIC_ASSET.test(pathname)
  );
}

function isInvitationRegistration(url: URL): boolean {
  return (
    url.pathname === "/register" &&
    Boolean(url.searchParams.get("invitation_token") || url.searchParams.get("token"))
  );
}

export function proxyRedirect(url: URL, hasSessionCookie: boolean): string | null {
  if (
    hasSessionCookie &&
    (url.pathname === "/login" || url.pathname === "/register") &&
    !isInvitationRegistration(url)
  ) {
    return "/deck";
  }

  if (hasSessionCookie || isPublicPath(url.pathname)) return null;

  return `/login?${new URLSearchParams({
    next: `${url.pathname}${url.search}`,
  }).toString()}`;
}
