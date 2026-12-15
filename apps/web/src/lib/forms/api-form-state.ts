import { ApiError, normalizeApiError } from "@/lib/api/errors";
import type { AuthFormState } from "@/lib/auth/form-state";

export function formValue(formData: FormData, name: string): string {
  const value = formData.get(name);
  return typeof value === "string" ? value.trim() : "";
}

export function mutationErrorState(
  error: unknown,
  acceptedFields: readonly string[],
): AuthFormState {
  const normalized = normalizeApiError(error);
  if (normalized instanceof ApiError && normalized.status === 422) {
    const fieldErrors: Record<string, string> = {};
    for (const detail of normalized.details ?? []) {
      if (typeof detail.field !== "string") continue;
      const field = detail.field.replace(/^body\./, "").split(".").at(-1);
      if (!field || !acceptedFields.includes(field)) continue;
      fieldErrors[field] =
        typeof detail.message === "string" ? detail.message : "Check this value.";
    }
    if (Object.keys(fieldErrors).length) {
      return { fieldErrors, requestId: normalized.requestId };
    }
  }
  return {
    fieldErrors: {},
    formError: normalized.message,
    requestId: normalized instanceof ApiError ? normalized.requestId : undefined,
  };
}
