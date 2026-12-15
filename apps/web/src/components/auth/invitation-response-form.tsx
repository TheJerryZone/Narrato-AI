"use client";

import { useActionState } from "react";
import { respondToInvitationAction } from "@/app/(auth)/actions";
import { FormAlert } from "@/components/auth/form-alert";
import { AuthSubmit } from "@/components/auth/auth-submit";
import { initialAuthFormState } from "@/lib/auth/form-state";

export function InvitationResponseForm({ token }: { token: string }) {
  const [state, action, pending] = useActionState(
    respondToInvitationAction,
    initialAuthFormState,
  );

  return (
    <form action={action} className="space-y-5">
      {state.formError && (
        <FormAlert tone="error" requestId={state.requestId}>
          {state.formError}
        </FormAlert>
      )}
      <input type="hidden" name="token" value={token} />
      <div className="flex flex-col gap-3 sm:flex-row">
        <AuthSubmit
          pending={pending}
          pendingLabel="Joining…"
          name="intent"
          value="accept"
        >
          Accept invitation
        </AuthSubmit>
        <button
          type="submit"
          name="intent"
          value="decline"
          disabled={pending}
          className="inline-flex min-h-11 flex-1 items-center justify-center rounded-xl border border-white/10 bg-white/[0.035] px-4 text-sm font-medium text-silver-200 transition-colors hover:border-electric-300/25 hover:bg-white/[0.07] disabled:pointer-events-none disabled:opacity-50"
        >
          Decline
        </button>
      </div>
    </form>
  );
}
