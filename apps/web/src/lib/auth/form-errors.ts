import { ApiError } from "@/lib/api/errors";
import type { AuthFormState } from "@/lib/auth/form-state";

const AUTH_FIELDS = new Set([
  "full_name",
  "email",
  "password",
  "confirm_password",
  "organization_name",
  "organization_type",
  "accept_terms",
]);

function authField(field: string): string | undefined {
  const normalized = field.replace(/^body\./, "");
  const name = normalized.startsWith("organization.")
    ? `organization_${normalized.split(".")[1]}`
    : normalized.split(".")[0];
  return AUTH_FIELDS.has(name) ? name : undefined;
}

export function mapApiErrorToAuthFormState(
  error: ApiError,
  values?: Record<string, string>,
): AuthFormState {
  const fieldErrors: Record<string, string> = {};

  for (const detail of error.details ?? []) {
    if (typeof detail.field !== "string") continue;
    const field = authField(detail.field);
    if (!field) continue;
    fieldErrors[field] =
      field === "full_name" && detail.message === "Field required"
        ? "Enter your full name."
        : field === "email" && detail.message === "Field required"
          ? "Enter your work email."
          : field === "password" && detail.message === "Field required"
            ? "Enter a password."
            : field === "organization_name" &&
                detail.message === "Field required"
              ? "Enter an organization name."
              : field === "accept_terms"
                ? "Accept the terms to create an account."
                : typeof detail.message === "string"
                  ? detail.message
                  : "Check this value.";
  }

  return {
    fieldErrors,
    ...(!Object.keys(fieldErrors).length
      ? { formError: error.message, requestId: error.requestId }
      : { requestId: error.requestId }),
    ...(values ? { values } : {}),
  };
}
