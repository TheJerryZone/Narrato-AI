"use client";

import Link from "next/link";
import { useActionState } from "react";
import { loginAction } from "@/app/(auth)/actions";
import { AuthField } from "@/components/auth/auth-field";
import { AuthSubmit } from "@/components/auth/auth-submit";
import { FormAlert } from "@/components/auth/form-alert";
import { initialAuthFormState } from "@/lib/auth/form-state";

export function LoginForm({ next, notice }: { next?: string; notice?: string }) {
  const [state, action, pending] = useActionState(loginAction, initialAuthFormState);

  return (
    <form action={action} className="space-y-7" noValidate>
      {notice && !state.formError && <FormAlert tone="notice">{notice}</FormAlert>}
      {state.formError && (
        <FormAlert tone="error" requestId={state.requestId}>
          {state.formError}
        </FormAlert>
      )}
      {next && <input type="hidden" name="next" value={next} />}
      <AuthField
        label="Work email"
        name="email"
        type="email"
        autoComplete="email"
        required
        defaultValue={state.values?.email}
        error={state.fieldErrors.email}
      />
      <div>
        <AuthField
          label="Password"
          name="password"
          type="password"
          autoComplete="current-password"
          required
          revealable
          error={state.fieldErrors.password}
        />
        <div className="mt-4 flex items-center justify-between">
          <label className="flex cursor-pointer items-center gap-2.5 text-sm text-silver-400">
            <input type="checkbox" name="remember" value="true" className="auth-check" />
            Keep me signed in for 30 days
          </label>
          <Link
            href="/forgot-password"
            className="text-sm text-electric-300 transition hover:text-silver-50"
          >
            Forgot password?
          </Link>
        </div>
      </div>
      <AuthSubmit pending={pending} pendingLabel="Opening the gateway…">
        Enter Narrato
      </AuthSubmit>
    </form>
  );
}
