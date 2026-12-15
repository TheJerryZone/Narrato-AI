import "server-only";

import createClient from "openapi-fetch";
import type { paths } from "@narrato/contracts";
import { getApiBaseUrl } from "@/lib/env";

export function getApiClient() {
  return createClient<paths>({
    baseUrl: getApiBaseUrl(),
    fetch: (request) => fetch(request, { cache: "no-store" }),
  });
}
