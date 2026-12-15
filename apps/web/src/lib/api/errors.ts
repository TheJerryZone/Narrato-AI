import type { components } from "@narrato/contracts";

type ErrorDetail = components["schemas"]["ErrorDetail"];
type ApiErrorPayload = components["schemas"]["ErrorResponse"];

export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    message: string,
    readonly requestId?: string,
    readonly details: ErrorDetail["details"] = null,
    readonly retryAfter?: string | null,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

interface OpenApiResult<T> {
  data?: T;
  error?: unknown;
  response: Response;
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null;
}

function getErrorPayload(value: unknown): ApiErrorPayload["error"] | undefined {
  if (!isRecord(value) || !isRecord(value.error)) return undefined;
  const error = value.error;
  if (
    typeof error.code !== "string" ||
    typeof error.message !== "string" ||
    typeof error.request_id !== "string"
  ) {
    return undefined;
  }
  return error as ApiErrorPayload["error"];
}

export function apiErrorFromResponse(
  payload: unknown,
  response: Response,
): ApiError {
  const error = getErrorPayload(payload);
  return new ApiError(
    response.status,
    error?.code ?? "request_failed",
    error?.message ?? "The Narrato API request failed.",
    error?.request_id ?? response.headers.get("X-Request-ID") ?? undefined,
    error?.details,
    response.headers.get("Retry-After"),
  );
}

export function unwrapApiResponse<T>(result: OpenApiResult<T>): T {
  if (
    result.response.status === 204 &&
    result.error === undefined &&
    result.data === undefined
  ) {
    return undefined as T;
  }
  if (!result.response.ok || result.error !== undefined || result.data === undefined) {
    throw apiErrorFromResponse(result.error, result.response);
  }
  return result.data;
}

export function normalizeApiError(error: unknown): Error {
  if (error instanceof ApiError) return error;
  if (error instanceof TypeError) {
    return new ApiError(
      0,
      "api_unreachable",
      "The Narrato API could not be reached.",
    );
  }
  if (error instanceof Error) return error;
  return new Error("An unexpected error occurred.");
}

export async function apiRequest<T>(
  request: Promise<OpenApiResult<T>>,
): Promise<T> {
  try {
    return unwrapApiResponse(await request);
  } catch (error) {
    throw normalizeApiError(error);
  }
}
