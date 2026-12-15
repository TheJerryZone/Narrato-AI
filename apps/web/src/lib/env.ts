import "server-only";

export function getApiBaseUrl(): string {
  const apiUrl = process.env.NARRATO_API_URL;

  if (!apiUrl) {
    throw new Error(
      "NARRATO_API_URL is required. Set it in apps/web/.env.local or the web service environment.",
    );
  }

  return apiUrl.replace(/\/+$/, "");
}
