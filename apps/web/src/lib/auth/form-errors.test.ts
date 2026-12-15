import { describe, expect, it } from "vitest";
import { ApiError } from "@/lib/api/errors";
import { mapApiErrorToAuthFormState } from "@/lib/auth/form-errors";

describe("mapApiErrorToAuthFormState", () => {
  it("maps registration validation errors to user-facing fields", () => {
    const error = new ApiError(
      422,
      "validation_error",
      "Request validation failed",
      "request-123",
      [
        { field: "body.full_name", message: "Field required" },
        { field: "body.organization.name", message: "Field required" },
        { field: "body.accept_terms", message: "Field required" },
      ],
    );

    expect(mapApiErrorToAuthFormState(error)).toEqual({
      fieldErrors: {
        full_name: "Enter your full name.",
        organization_name: "Enter an organization name.",
        accept_terms: "Accept the terms to create an account.",
      },
      requestId: "request-123",
    });
  });

  it("returns non-field failures with the request ID", () => {
    const error = new ApiError(
      429,
      "rate_limited",
      "Try again later",
      "request-456",
    );
    expect(mapApiErrorToAuthFormState(error, { email: "writer@example.test" })).toEqual({
      fieldErrors: {},
      formError: "Try again later",
      requestId: "request-456",
      values: { email: "writer@example.test" },
    });
  });
});
