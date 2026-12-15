import { describe, expect, it } from "vitest";
import { ApiError } from "@/lib/api/errors";
import { mapApiErrorToFormState } from "@/lib/api/form-errors";

describe("mapApiErrorToFormState", () => {
  it("maps validation details to matching fields", () => {
    const error = new ApiError(
      422,
      "validation_error",
      "Request validation failed",
      "request-123",
      [
        {
          field: "body.name",
          message: "Field required",
          type: "missing",
        },
      ],
    );

    expect(mapApiErrorToFormState(error)).toEqual({
      fieldErrors: { name: "Enter a universe name." },
      requestId: "request-123",
    });
  });

  it("maps duplicate names to the name field", () => {
    const error = new ApiError(
      409,
      "universe_name_taken",
      "Name already exists",
      "request-456",
    );

    expect(mapApiErrorToFormState(error)).toEqual({
      fieldErrors: {
        name: "A universe with this name already exists in your workspace.",
      },
      requestId: "request-456",
    });
  });

  it("returns unknown failures as a form-level error with request id", () => {
    const error = new ApiError(
      500,
      "internal_error",
      "The request failed",
      "request-789",
    );

    expect(mapApiErrorToFormState(error)).toEqual({
      fieldErrors: {},
      formError: "The request failed",
      requestId: "request-789",
    });
  });
});
