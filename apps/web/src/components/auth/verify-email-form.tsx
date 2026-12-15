"use client";

import Link from "next/link";
import { useActionState } from "react";
import { verifyEmailAction } from "@/app/(auth)/actions";
import { AuthSubmit } from "@/components/auth/auth-submit";
import { FormAlert } from "@/components/auth/form-alert";
import { initialAuthFormState } from "@/lib/auth/form-state";

export function VerifyEmailForm({ token }: { token: string }) {
  const [state, action, pending] = useActionState(verifyEmailAction, initialAuthFormState);

  if (state.notice) {
    return (
      <div className="space-y-6">
        <FormAlert tone="notice">{state.notice}</FormAlert>
        <Link
          href="/deck"
          className="gateway-cta inline-flex h-12 w-full items-center justify-center rounded-full text-sm font-semibold text-ink-950"
        >
          Continue to the Command Deck
        </Link>
      </div>
    );
  }

  return (
    <form action={action} className="space-y-6">
      {state.formError && (
        <FormAlert tone="error" requestId={state.requestId}>
          {state.formError}
        </FormAlert>
      )}
      <input type="hidden" name="token" value={token} />
      <AuthSubmit pending={pending} pendingLabel="Confirming…">
        Confirm my email
      </AuthSubmit>
    </form>
  );
}
