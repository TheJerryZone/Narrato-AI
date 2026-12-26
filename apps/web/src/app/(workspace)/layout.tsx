import Link from "next/link";
import type { ReactNode } from "react";
import { headers } from "next/headers";
import { redirect } from "next/navigation";
import { EmptyState } from "@/components/ui/empty-state";
import { AppShell } from "@/components/shell/app-shell";
import { RetryButton } from "@/components/shell/retry-button";
import { ApiError } from "@/lib/api/errors";
import { safeInternalPath } from "@/lib/auth/redirects";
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
    if (error instanceof ApiError && error.code === "authentication_required") {
      const requestHeaders = await headers();
      const next = safeInternalPath(
        requestHeaders.get("x-narrato-request-path"),
      );
      redirect(
        next
          ? `/api/auth/expire?${new URLSearchParams({ next }).toString()}`
          : "/api/auth/expire",
      );
    }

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
      <main className="page-shell flex min-h-screen flex-col items-center justify-center gap-6">
        <EmptyState
          eyebrow="New studio"
          title="You are not part of a studio yet"
          description="Create an organization to start a workspace, or accept an invitation from a collaborator."
          href="/organization/new"
          actionLabel="Create a studio"
        />
        <Link href="/library" className="text-sm underline">
          Go to your library
        </Link>
      </main>
    );
  }

  return <AppShell context={context}>{children}</AppShell>;
}
