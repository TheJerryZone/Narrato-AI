"use client";

import { useRouter } from "next/navigation";
import { useState, useTransition } from "react";
import {
  resendOrganizationInvitationAction,
  revokeOrganizationInvitationAction,
} from "@/app/(workspace)/organization/team-actions";

export function InvitationActions({
  organizationId,
  invitationId,
  canManage,
}: {
  organizationId: string;
  invitationId: string;
  canManage: boolean;
}) {
  const router = useRouter();
  const [message, setMessage] = useState("");
  const [pending, startTransition] = useTransition();

  const run = (action: "resend" | "revoke") => {
    setMessage("");
    startTransition(async () => {
      const result =
        action === "resend"
          ? await resendOrganizationInvitationAction(
              organizationId,
              invitationId,
            )
          : await revokeOrganizationInvitationAction(
              organizationId,
              invitationId,
            );
      setMessage(
        result.ok
          ? (result.message ?? (action === "revoke" ? "Invitation revoked." : "Invitation sent again."))
          : (result.message ?? "The invitation could not be updated."),
      );
      if (result.ok) router.refresh();
    });
  };

  if (!canManage) return null;

  return (
    <div className="flex flex-wrap items-center gap-2">
      <button
        type="button"
        onClick={() => run("resend")}
        disabled={pending}
        className="rounded-lg border border-white/10 px-3 py-2 text-xs text-silver-300 transition hover:bg-white/[0.05] disabled:opacity-60"
      >
        Resend
      </button>
      <button
        type="button"
        onClick={() => run("revoke")}
        disabled={pending}
        className="rounded-lg border border-danger/20 px-3 py-2 text-xs text-danger transition hover:bg-danger/[0.08] disabled:opacity-60"
      >
        Revoke
      </button>
      {message && (
        <span role="status" className="basis-full text-xs text-silver-400">
          {message}
        </span>
      )}
    </div>
  );
}
