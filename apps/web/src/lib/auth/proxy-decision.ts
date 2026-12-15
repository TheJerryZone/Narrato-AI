const PUBLIC_PATHS = new Set([
  "/",
  "/login",
  "/register",
  "/forgot-password",
  "/reset-password",
  "/verify-email",
  "/invitations/accept",
  "/api/auth/expire",
  "/favicon.ico",
  "/robots.txt",
  "/sitemap.xml",
]);

const STATIC_ASSET = /\.(?:avif|css|gif|ico|jpe?g|js|json|png|svg|webp|woff2?)$/i;

function isPublicPath(pathname: string): boolean {
  return (
    PUBLIC_PATHS.has(pathname) ||
    pathname.startsWith("/_next/") ||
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
