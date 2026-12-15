import { ApiError } from "@/lib/api/errors";

export type UniverseField =
  | "name"
  | "description"
  | "genre"
  | "universe_type"
  | "primary_language";

export interface UniverseFormValues {
  name: string;
  description: string;
  genre: string;
  universe_type: string;
  primary_language: string;
}

export interface UniverseFormState {
  fieldErrors: Partial<Record<UniverseField, string>>;
  formError?: string;
  requestId?: string;
  values?: UniverseFormValues;
}

const formFields: UniverseField[] = [
  "name",
  "description",
  "genre",
  "universe_type",
  "primary_language",
];

export function mapApiErrorToFormState(error: ApiError): UniverseFormState {
  if (error.status === 409 && error.code === "universe_name_taken") {
    return {
      fieldErrors: {
        name: "A universe with this name already exists in your workspace.",
      },
      requestId: error.requestId,
    };
  }

  if (error.status === 422 && error.details?.length) {
    const fieldErrors: UniverseFormState["fieldErrors"] = {};

    for (const detail of error.details) {
      if (typeof detail.field !== "string") continue;
      const field = detail.field.replace(/^body\./, "").split(".")[0];
      if (!formFields.includes(field as UniverseField)) continue;
      const key = field as UniverseField;
      fieldErrors[key] =
        key === "name"
          ? "Enter a universe name."
          : typeof detail.message === "string"
            ? detail.message
            : "Check this value.";
    }

    if (Object.keys(fieldErrors).length) {
      return { fieldErrors, requestId: error.requestId };
    }
  }

  return {
    fieldErrors: {},
    formError: error.message,
    requestId: error.requestId,
  };
}
