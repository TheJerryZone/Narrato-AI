"use server";

import { redirect } from "next/navigation";
import { logout, resendVerification, setActiveOrganization } from "@/lib/api/data";
import { ApiError, normalizeApiError } from "@/lib/api/errors";
import { clearSessionCookie } from "@/lib/auth/session";
import {
  isAuthenticationExpired,
  sessionExpiryHref,
} from "@/lib/auth/session-expiry";

function retryMessage(error: ApiError): string {
  const seconds = Number(error.retryAfter);
  const minutes =
    Number.isFinite(seconds) && seconds > 0
      ? Math.max(1, Math.ceil(seconds / 60))
      : 1;
  return `Too many attempts. Try again in ${minutes} minute${minutes === 1 ? "" : "s"}.`;
}

export async function switchOrganizationAction(
  organizationId: string,
): Promise<{ ok: boolean; error?: string }> {
  try {
    await setActiveOrganization(organizationId);
    return { ok: true };
  } catch (error) {
    if (isAuthenticationExpired(error)) {
      redirect(sessionExpiryHref("/deck"));
    }
    const normalized = normalizeApiError(error);
    return {
      ok: false,
      error:
        normalized instanceof ApiError && normalized.status === 403
          ? "You no longer have access to that studio."
          : "Couldn't switch studios. Try again.",
    };
  }
}

export async function logoutAction(): Promise<void> {
  try {
    await logout();
  } catch (error) {
    const normalized = normalizeApiError(error);
    if (!(normalized instanceof ApiError) || normalized.status !== 401) {
      console.error("Sign-out request failed", {
        code:
          normalized instanceof ApiError
            ? normalized.code
            : "unexpected_error",
        status: normalized instanceof ApiError ? normalized.status : undefined,
      });
    }
  }
  await clearSessionCookie();
  redirect("/login?notice=signed_out");
}

export async function resendVerificationAction(
  previousState: { message?: string },
  formData: FormData,
): Promise<{ message?: string }> {
  void previousState;
  void formData;
  try {
    await resendVerification();
    return { message: "A confirmation link is on its way." };
  } catch (error) {
    const normalized = normalizeApiError(error);
    if (isAuthenticationExpired(normalized)) {
      redirect(sessionExpiryHref("/deck"));
    }
    if (normalized instanceof ApiError) {
      if (normalized.status === 409) {
        return { message: "Your email is already confirmed." };
      }
      if (normalized.status === 429) {
        return { message: retryMessage(normalized) };
      }
    }
    return { message: "The confirmation link could not be sent. Try again later." };
  }
}
