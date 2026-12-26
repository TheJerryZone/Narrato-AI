"use server";

import { redirect } from "next/navigation";
import {
  acceptInvitation,
  declineInvitation,
  login,
  register,
  requestPasswordReset,
  resetPassword,
  verifyEmail,
} from "@/lib/api/data";
import { ApiError, normalizeApiError } from "@/lib/api/errors";
import type { components } from "@narrato/contracts";
import { mapApiErrorToAuthFormState } from "@/lib/auth/form-errors";
import type { AuthFormState } from "@/lib/auth/form-state";
import { clearSessionCookie, getSessionToken, setSessionCookie } from "@/lib/auth/session";
import {
  isAuthenticationExpired,
  sessionExpiryHref,
} from "@/lib/auth/session-expiry";
import { safeInternalPath } from "@/lib/auth/redirects";

const PASSWORD_RESET_NOTICE =
  "If an account exists for that email, a recovery link is on its way.";

function value(formData: FormData, name: string): string {
  const field = formData.get(name);
  return typeof field === "string" ? field.trim() : "";
}

function retryMessage(error: ApiError): string {
  const seconds = Number(error.retryAfter);
  const minutes = Number.isFinite(seconds) && seconds > 0
    ? Math.max(1, Math.ceil(seconds / 60))
    : 1;
  return `Too many attempts. Try again in ${minutes} minute${minutes === 1 ? "" : "s"}.`;
}

function formError(error: unknown, values?: Record<string, string>): AuthFormState {
  const normalized = normalizeApiError(error);
  if (normalized instanceof ApiError) {
    return mapApiErrorToAuthFormState(normalized, values);
  }
  return { fieldErrors: {}, formError: "The request could not be completed.", values };
}

export async function loginAction(
  _: AuthFormState,
  formData: FormData,
): Promise<AuthFormState> {
  const email = value(formData, "email").toLowerCase();
  const password = formData.get("password");
  const remember = formData.get("remember") === "true";
  let destination: string;

  try {
    if (typeof password !== "string" || !password) {
      return {
        fieldErrors: { password: "Enter your password." },
        values: { email },
      };
    }
    const session = await login({ email, password, remember });
    await setSessionCookie(
      session.session_token,
      session.session_expires_at,
      session.remember,
    );
    destination = safeInternalPath(value(formData, "next")) ?? "/deck";
  } catch (error) {
    const normalized = normalizeApiError(error);
    if (normalized instanceof ApiError) {
      if (normalized.status === 401) {
        return {
          fieldErrors: {},
          formError: "Email or password is incorrect.",
          values: { email },
        };
      }
      if (normalized.status === 429) {
        return {
          fieldErrors: {},
          formError: retryMessage(normalized),
          values: { email },
          requestId: normalized.requestId,
        };
      }
      return mapApiErrorToAuthFormState(normalized, { email });
    }
    return formError(normalized, { email });
  }

  redirect(destination);
}

export async function registerAction(
  _: AuthFormState,
  formData: FormData,
): Promise<AuthFormState> {
  const fullName = value(formData, "full_name");
  const email = value(formData, "email").toLowerCase();
  const password = formData.get("password");
  const confirmPassword = formData.get("confirm_password");
  const organizationName = value(formData, "organization_name");
  const organizationType = value(formData, "organization_type");
  const invitationToken = value(formData, "invitation_token");
  const reader = !invitationToken && formData.get("reader") === "true";
  const values = { full_name: fullName, email };

  if (typeof password !== "string" || password.length < 12) {
    return {
      fieldErrors: { password: "Use at least 12 characters." },
      values,
    };
  }
  if (typeof confirmPassword !== "string" || confirmPassword !== password) {
    return {
      fieldErrors: { confirm_password: "Passwords don't match." },
      values,
    };
  }
  if (formData.get("accept_terms") !== "true") {
    return {
      fieldErrors: { accept_terms: "Accept the terms to create an account." },
      values,
    };
  }
  if (!invitationToken && !reader && !organizationName) {
    return {
      fieldErrors: { organization_name: "Enter an organization name." },
      values,
    };
  }
  if (!invitationToken && !reader && !organizationType) {
    return {
      fieldErrors: { organization_type: "Choose an organization type." },
      values,
    };
  }

  let destination: string;
  try {
    const session = await register({
      full_name: fullName,
      email,
      password,
      accept_terms: true,
      reader,
      ...(invitationToken
        ? { invitation_token: invitationToken }
        : reader
          ? {}
          : {
            organization: {
              name: organizationName,
              organization_type:
                organizationType as components["schemas"]["OrganizationType"],
            },
          }),
    });
    await setSessionCookie(
      session.session_token,
      session.session_expires_at,
      session.remember,
    );
    destination = safeInternalPath(value(formData, "next")) ?? (reader ? "/library" : "/deck");
  } catch (error) {
    const normalized = normalizeApiError(error);
    if (
      normalized instanceof ApiError &&
      normalized.status === 409 &&
      normalized.code === "email_taken"
    ) {
      return {
        fieldErrors: { email: "An account already exists for this email." },
        values,
      };
    }
    if (normalized instanceof ApiError) {
      return mapApiErrorToAuthFormState(normalized, values);
    }
    return formError(normalized, values);
  }

  redirect(destination);
}

export async function requestPasswordResetAction(
  _: AuthFormState,
  formData: FormData,
): Promise<AuthFormState> {
  try {
    await requestPasswordReset({ email: value(formData, "email").toLowerCase() });
  } catch (error) {
    const normalized = normalizeApiError(error);
    console.error("Password reset request failed", {
      code: normalized instanceof ApiError ? normalized.code : "unexpected_error",
      status: normalized instanceof ApiError ? normalized.status : undefined,
    });
  }
  return { fieldErrors: {}, notice: PASSWORD_RESET_NOTICE };
}

export async function resetPasswordAction(
  _: AuthFormState,
  formData: FormData,
): Promise<AuthFormState> {
  const password = formData.get("password");
  const confirmPassword = formData.get("confirm_password");
  const token = value(formData, "token");

  if (typeof password !== "string" || password.length < 12) {
    return { fieldErrors: { password: "Use at least 12 characters." } };
  }
  if (typeof confirmPassword !== "string" || confirmPassword !== password) {
    return { fieldErrors: { confirm_password: "Passwords don't match." } };
  }

  try {
    await resetPassword({ token, password });
  } catch (error) {
    const normalized = normalizeApiError(error);
    if (
      normalized instanceof ApiError &&
      [400, 404, 410].includes(normalized.status)
    ) {
      return {
        fieldErrors: {},
        formError:
          "This recovery link is invalid or expired. Request a new link from Recover access.",
        requestId: normalized.requestId,
      };
    }
    return formError(normalized);
  }

  await clearSessionCookie();
  redirect("/login?notice=reset");
}

export async function verifyEmailAction(
  _: AuthFormState,
  formData: FormData,
): Promise<AuthFormState> {
  try {
    await verifyEmail({ token: value(formData, "token") });
    return { fieldErrors: {}, notice: "Your email is confirmed." };
  } catch (error) {
    return formError(error);
  }
}

export async function respondToInvitationAction(
  _: AuthFormState,
  formData: FormData,
): Promise<AuthFormState> {
  const token = value(formData, "token");
  const intent = value(formData, "intent");
  let destination: string | undefined;

  try {
    if (intent === "accept") {
      await acceptInvitation(token);
      destination = "/deck";
    }
    if (intent === "decline") {
      await declineInvitation(token);
      destination = (await getSessionToken()) ? "/deck" : "/";
    }
  } catch (error) {
    const normalized = normalizeApiError(error);
    if (normalized instanceof ApiError) {
      if (isAuthenticationExpired(normalized)) {
        redirect(sessionExpiryHref("/invitations/accept"));
      }
      if (normalized.status === 403) {
        return {
          fieldErrors: {},
          formError:
            normalized.code === "email_not_verified"
              ? "Confirm your email before accepting this invitation."
              : "This invitation was sent to a different email address.",
          requestId: normalized.requestId,
        };
      }
      if (normalized.status === 410) {
        return {
          fieldErrors: {},
          formError: "This invitation has expired.",
          requestId: normalized.requestId,
        };
      }
      if (normalized.status === 409) {
        return {
          fieldErrors: {},
          formError: "This invitation has already been used.",
          requestId: normalized.requestId,
        };
      }
    }
    return formError(normalized);
  }

  if (!destination) {
    return { fieldErrors: {}, formError: "Choose whether to accept or decline." };
  }
  redirect(destination);
}
