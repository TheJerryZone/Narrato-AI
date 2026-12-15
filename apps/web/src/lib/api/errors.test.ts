import { describe, expect, it } from "vitest";
import {
  apiErrorFromResponse,
  normalizeApiError,
  unwrapApiResponse,
} from "@/lib/api/errors";

describe("API errors", () => {
  it("preserves the API error envelope, request ID, and retry header", () => {
    const error = apiErrorFromResponse(
      {
        error: {
          code: "rate_limited",
          message: "Try again later.",
          request_id: "request-123",
          details: [{ field: "body.email", message: "Invalid" }],
        },
      },
      new Response(null, {
        status: 429,
        headers: { "Retry-After": "60" },
      }),
    );

    expect(error.status).toBe(429);
    expect(error.code).toBe("rate_limited");
    expect(error.requestId).toBe("request-123");
    expect(error.retryAfter).toBe("60");
    expect(error.details).toEqual([{ field: "body.email", message: "Invalid" }]);
  });

  it("treats an empty successful response and an unreachable API explicitly", () => {
    expect(
      unwrapApiResponse({
        response: new Response(null, { status: 204 }),
      }),
    ).toBeUndefined();
    expect(normalizeApiError(new TypeError("fetch failed"))).toMatchObject({
      code: "api_unreachable",
      status: 0,
    });
  });
});
