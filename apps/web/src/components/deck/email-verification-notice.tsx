"use client";

import { MailCheck } from "lucide-react";
import { useActionState } from "react";
import { resendVerificationAction } from "@/app/(workspace)/actions";

export function EmailVerificationNotice({
  email,
  purpose = "invite collaborators and accept invitations",
}: {
  email: string;
  purpose?: string;
}) {
  const [state, action, pending] = useActionState(resendVerificationAction, {});

  return (
    <div role="status" className="flex flex-col gap-3 rounded-2xl border border-amber-400/25 bg-amber-400/[0.06] px-5 py-4 sm:flex-row sm:items-center sm:justify-between">
      <p className="flex items-start gap-3 text-sm text-silver-200">
        <MailCheck size={17} className="mt-0.5 shrink-0 text-amber-300" aria-hidden="true" />
        <span>
          Confirm <strong className="font-medium text-silver-50">{email}</strong> to {purpose}.
          {state.message && <span className="mt-1 block text-xs text-silver-400">{state.message}</span>}
        </span>
      </p>
      <form action={action}>
        <button
          type="submit"
          disabled={pending}
          className="shrink-0 rounded-full border border-amber-300/40 px-4 py-2 text-xs font-medium text-amber-300 transition hover:bg-amber-300/10 disabled:opacity-60"
        >
          {pending ? "Sending…" : "Resend link"}
        </button>
      </form>
    </div>
  );
}
