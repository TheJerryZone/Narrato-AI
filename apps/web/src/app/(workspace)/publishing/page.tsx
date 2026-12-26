import { Dashboard, type Tab } from "@/components/publishing/dashboard";
import { getApiClient } from "@/lib/api/client";
import { getUniverses } from "@/lib/api/data";
import { unwrapApiResponse } from "@/lib/api/errors";
import { getWorkspaceContext, hasPermission } from "@/lib/workspace-context";

export const metadata = { title: "Publishing" };

export default async function Publishing({
  searchParams,
}: {
  searchParams: Promise<{ universe?: string; tab?: string }>;
}) {
  const { universe = "", tab = "works" } = await searchParams;
  const c = await getWorkspaceContext();
  if (c.status !== "ready") return null;
  const universes: { id: string; name: string }[] = [];
  for (let offset = 0; ; offset += 50) {
    const page = await getUniverses(c.workspace.id, 50, offset);
    universes.push(...page.items.map(({ id, name }) => ({ id, name })));
    if (!page.items.length || universes.length >= page.total) break;
  }
  const data = unwrapApiResponse(
    await getApiClient().GET("/api/v1/organizations/{organization_id}/publishing", {
      params: { path: { organization_id: c.organization.id } },
    }),
  );
  return (
    <Dashboard
      key={`${universe}-${tab}`}
      organization={{ id: c.organization.id, name: c.organization.name }}
      data={data}
      universes={universes}
      universe={universes.some((u) => u.id === universe) ? universe : ""}
      start={tab as Tab}
      can={{
        create: hasPermission(c, "content.create"),
        approve: hasPermission(c, "content.approve"),
        review: hasPermission(c, "content.review"),
      }}
    />
  );
}
