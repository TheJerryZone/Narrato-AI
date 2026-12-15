import { getSessionToken } from "@/lib/auth/session";
import { getApiBaseUrl } from "@/lib/env";

export async function GET(
  _request: Request,
  { params }: { params: Promise<{ id: string }> },
) {
  const { id } = await params;
  const token = await getSessionToken();
  const response = await fetch(
    `${getApiBaseUrl()}/api/v1/organizations/${encodeURIComponent(id)}/logo`,
    {
      headers: token ? { Authorization: `Bearer ${token}` } : undefined,
      cache: "no-store",
    },
  );
  const headers = new Headers();
  const contentType = response.headers.get("content-type");
  const cacheControl = response.headers.get("cache-control");
  if (contentType) headers.set("content-type", contentType);
  if (cacheControl) headers.set("cache-control", cacheControl);

  return new Response(response.body, {
    status: response.status,
    headers,
  });
}
