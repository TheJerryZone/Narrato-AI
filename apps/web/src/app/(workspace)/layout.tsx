import type { ReactNode } from "react";
import { EmptyState } from "@/components/ui/empty-state";
import { AppShell } from "@/components/shell/app-shell";
import { RetryButton } from "@/components/shell/retry-button";
import { ApiError } from "@/lib/api/errors";
import { getWorkspaceContext } from "@/lib/workspace-context";
import type { WorkspaceContext } from "@/lib/workspace-context";

export const dynamic = "force-dynamic";

export default async function WorkspaceLayout({
  children,
}: Readonly<{ children: ReactNode }>) {
  let context: WorkspaceContext;
  try {
    context = await getWorkspaceContext();
  } catch (error) {
    if (!(error instanceof ApiError) || error.code !== "api_unreachable") {
      throw error;
    }
    return (
      <main className="page-shell flex min-h-screen items-center justify-center">
        <div className="flex flex-col items-center">
          <EmptyState
            eyebrow="API unavailable"
            title="Can't reach the Narrato API"
            description="Start the API with make api-dev, then refresh this page."
          />
          <RetryButton />
        </div>
      </main>
    );
  }

  if (context.status === "no_workspace") {
    return (
      <main className="page-shell flex min-h-screen items-center justify-center">
        <EmptyState
          eyebrow="Workspace not configured"
          title="Your workspace is not ready yet"
          description="Run make seed to create the development user, organization, and workspace."
        />
      </main>
    );
  }

  return <AppShell context={context}>{children}</AppShell>;
}
