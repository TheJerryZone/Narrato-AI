import { ApiError, normalizeApiError } from "@/lib/api/errors";

export function isAuthenticationExpired(error: unknown): boolean {
  const normalized = normalizeApiError(error);
  return (
    normalized instanceof ApiError &&
    normalized.code === "authentication_required"
  );
}

export function sessionExpiryHref(next?: string): string {
  return next
    ? `/api/auth/expire?${new URLSearchParams({ next }).toString()}`
    : "/api/auth/expire";
}
