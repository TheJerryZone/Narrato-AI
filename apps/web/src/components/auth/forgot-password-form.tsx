"use client";

import { useActionState } from "react";
import { requestPasswordResetAction } from "@/app/(auth)/actions";
import { AuthField } from "@/components/auth/auth-field";
import { AuthSubmit } from "@/components/auth/auth-submit";
import { FormAlert } from "@/components/auth/form-alert";
import { initialAuthFormState } from "@/lib/auth/form-state";

export function ForgotPasswordForm() {
  const [state, action, pending] = useActionState(
    requestPasswordResetAction,
    initialAuthFormState,
  );

  if (state.notice) {
    return <FormAlert tone="notice">{state.notice}</FormAlert>;
  }

  return (
    <form action={action} className="space-y-7" noValidate>
      {state.formError && (
        <FormAlert tone="error" requestId={state.requestId}>
          {state.formError}
        </FormAlert>
      )}
      <AuthField
        label="Work email"
        name="email"
        type="email"
        autoComplete="email"
        required
        defaultValue={state.values?.email}
        error={state.fieldErrors.email}
      />
      <AuthSubmit pending={pending} pendingLabel="Sending recovery link…">
        Send recovery link
      </AuthSubmit>
    </form>
  );
}
