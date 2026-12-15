import type { Metadata } from "next";
import Link from "next/link";
import { ArrowLeft } from "lucide-react";
import { redirect } from "next/navigation";
import { AuthPanel } from "@/components/auth/auth-panel";
import { CreateOrganizationForm } from "@/components/organization/create-organization-form";
import { AppShell } from "@/components/shell/app-shell";
import { ApiError } from "@/lib/api/errors";
import { getSupportedTimezones } from "@/lib/timezone-options";
import {
  getWorkspaceContext,
  type WorkspaceContext,
} from "@/lib/workspace-context";

export const metadata: Metadata = { title: "Create a studio" };
export const dynamic = "force-dynamic";

export default async function NewOrganizationPage() {
  let context: WorkspaceContext | undefined;
  try {
    context = await getWorkspaceContext();
  } catch (error) {
    if (error instanceof ApiError && error.code === "authentication_required") {
      context = undefined;
    } else {
      throw error;
    }
  }
  if (!context) {
    redirect(
      `/api/auth/expire?${new URLSearchParams({ next: "/organization/new" })}`,
    );
  }
  const content = (
    <div className="page-shell">
      {context.status === "ready" && (
        <Link
          href="/deck"
          className="mb-6 inline-flex items-center gap-2 text-xs font-medium text-silver-400 transition hover:text-silver-100"
        >
          <ArrowLeft size={14} aria-hidden="true" />
          Back to Command Deck
        </Link>
      )}
      <div className="surface mx-auto max-w-2xl rounded-[14px] p-6 sm:p-9">
        <AuthPanel
          eyebrow="New studio"
          title="Found another studio"
          description="Create a separate organization for another creative team or business."
        >
          <CreateOrganizationForm timezones={getSupportedTimezones()} />
        </AuthPanel>
      </div>
    </div>
  );

  return context.status === "ready" ? (
    <AppShell context={context}>{content}</AppShell>
  ) : (
    content
  );
}
