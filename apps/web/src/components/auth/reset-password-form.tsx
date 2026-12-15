"use client";

import { useActionState } from "react";
import { resetPasswordAction } from "@/app/(auth)/actions";
import { AuthField } from "@/components/auth/auth-field";
import { AuthSubmit } from "@/components/auth/auth-submit";
import { FormAlert } from "@/components/auth/form-alert";
import { initialAuthFormState } from "@/lib/auth/form-state";

export function ResetPasswordForm({ token }: { token: string }) {
  const [state, action, pending] = useActionState(resetPasswordAction, initialAuthFormState);

  return (
    <form action={action} className="space-y-7" noValidate>
      {state.formError && (
        <FormAlert tone="error" requestId={state.requestId}>
          {state.formError}
        </FormAlert>
      )}
      <input type="hidden" name="token" value={token} />
      <AuthField label="New password" name="password" type="password" autoComplete="new-password" required revealable hint="At least 12 characters." error={state.fieldErrors.password} />
      <AuthField label="Confirm new password" name="confirm_password" type="password" autoComplete="new-password" required revealable error={state.fieldErrors.confirm_password} />
      <AuthSubmit pending={pending} pendingLabel="Updating password…">
        Set new password
      </AuthSubmit>
    </form>
  );
}
