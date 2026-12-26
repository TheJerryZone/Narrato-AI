import { redirect } from "next/navigation";
import { Library } from "@/components/reading/library";
import { getApiClient } from "@/lib/api/client";
import { unwrapApiResponse } from "@/lib/api/errors";

export const metadata = { title: "Library" };

export default async function LibraryPage() {
  const found = await getApiClient().GET("/api/v1/reading/library");
  if (found.response.status === 401) redirect("/api/auth/expire?next=/library");
  return (
    <main className="rd-body">
      <Library data={unwrapApiResponse(found)} />
    </main>
  );
}
