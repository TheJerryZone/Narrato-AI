"use client";

import { ArrowLeft, ArrowRight, Check } from "lucide-react";
import Link from "next/link";
import { AnimatePresence, motion } from "motion/react";
import { useActionState, useEffect, useRef, useState } from "react";
import { registerAction } from "@/app/(auth)/actions";
import { AuthField } from "@/components/auth/auth-field";
import { AuthSubmit } from "@/components/auth/auth-submit";
import { FormAlert } from "@/components/auth/form-alert";
import type { AuthFormState } from "@/lib/auth/form-state";
import { initialAuthFormState } from "@/lib/auth/form-state";
import {
  ORGANIZATION_TYPE_LABELS,
  ORGANIZATION_TYPES,
  type OrganizationType,
} from "@/lib/organization-options";

const IDENTITY_FIELDS = ["full_name", "email", "password", "confirm_password"];
const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

interface InvitationContext {
  token: string;
  email: string;
  organizationName: string;
  roleName: string;
}

function validateIdentity(values: Record<string, string>) {
  const errors: Record<string, string> = {};
  if (!values.full_name?.trim()) errors.full_name = "Enter your full name.";
  if (!EMAIL_PATTERN.test(values.email ?? "")) errors.email = "Enter a valid work email.";
  if ((values.password ?? "").length < 12) {
    errors.password = "Use at least 12 characters.";
  } else if (values.password.toLowerCase() === values.email?.toLowerCase()) {
    errors.password = "Your password can't be your email.";
  }
  if (values.confirm_password !== values.password) {
    errors.confirm_password = "Passwords don't match.";
  }
  return errors;
}

export function RegisterForm({
  invitation,
  next,
  reader = false,
}: {
  invitation?: InvitationContext;
  reader?: boolean;
  next?: string;
}) {
  const [state, action, pending] = useActionState(registerAction, initialAuthFormState);
  const [selectedStep, setSelectedStep] = useState<1 | 2>(1);
  const [dismissedServerErrorsFor, setDismissedServerErrorsFor] =
    useState<AuthFormState | null>(null);
  const [values, setValues] = useState<Record<string, string>>({
    full_name: "",
    email: invitation?.email ?? "",
    password: "",
    confirm_password: "",
    organization_name: "",
  });
  const [organizationType, setOrganizationType] = useState<OrganizationType>("independent_studio");
  const [clientErrors, setClientErrors] = useState<Record<string, string>>({});
  const stepHeading = useRef<HTMLParagraphElement>(null);
  const serverErrorsDismissed = dismissedServerErrorsFor === state;
  const serverIdentityErrors = IDENTITY_FIELDS.some(
    (field) => state.fieldErrors[field],
  );
  const fieldErrors = {
    ...(serverErrorsDismissed ? {} : state.fieldErrors),
    ...clientErrors,
  };
  const single = Boolean(invitation) || reader;
  const totalSteps = single ? 1 : 2;
  const showIdentity =
    selectedStep === 1 || (serverIdentityErrors && !serverErrorsDismissed);
  const activeStep = showIdentity ? 1 : 2;

  useEffect(() => {
    stepHeading.current?.focus();
  }, [activeStep]);

  const update = (name: string) => (event: React.ChangeEvent<HTMLInputElement>) => {
    setValues((current) => ({ ...current, [name]: event.target.value }));
    setClientErrors((current) => {
      const rest = { ...current };
      delete rest[name];
      return rest;
    });
  };

  const goToStudio = () => {
    const errors = validateIdentity(values);
    setClientErrors(errors);
    if (Object.keys(errors).length === 0) {
      setDismissedServerErrorsFor(state);
      setSelectedStep(2);
    }
  };

  return (
    <form
      action={action}
      className="space-y-7"
      noValidate
      onSubmit={(event) => {
        if (single || !showIdentity) {
          const errors = validateIdentity(values);
          if (Object.keys(errors).length) {
            event.preventDefault();
            setClientErrors(errors);
            setSelectedStep(1);
          }
        } else {
          event.preventDefault();
          goToStudio();
        }
      }}
    >
      <div className="flex items-center gap-3" aria-hidden={totalSteps === 1}>
        {totalSteps === 2 &&
          [1, 2].map((index) => (
            <div key={index} className="flex flex-1 items-center gap-3">
              <span
                className={`grid size-6 place-items-center rounded-full border text-[11px] font-semibold transition ${
                  activeStep >= index
                    ? "border-electric-300/60 bg-electric-500/20 text-silver-50"
                    : "border-white/10 text-silver-500"
                }`}
              >
                {activeStep > index ? <Check size={12} /> : index}
              </span>
              <span className={`text-xs ${activeStep === index ? "text-silver-50" : "text-silver-500"}`}>
                {index === 1 ? "Your identity" : "Your studio"}
              </span>
              {index === 1 && <span className="h-px flex-1 bg-white/10" />}
            </div>
          ))}
      </div>
      <p ref={stepHeading} tabIndex={-1} className="sr-only">
        {showIdentity ? "Step 1: your identity" : "Step 2: your studio"}
      </p>

      {state.formError && (
        <FormAlert tone="error" requestId={state.requestId}>
          {state.formError}
        </FormAlert>
      )}
      {invitation && (
        <FormAlert tone="notice">
          You&apos;re joining <strong className="font-semibold">{invitation.organizationName}</strong>{" "}
          as {invitation.roleName}.
        </FormAlert>
      )}

      {reader && <input type="hidden" name="reader" value="true" />}
      {invitation && <input type="hidden" name="invitation_token" value={invitation.token} />}
      {next && <input type="hidden" name="next" value={next} />}
      {!showIdentity &&
        IDENTITY_FIELDS.map((field) => (
          <input key={field} type="hidden" name={field} value={values[field]} />
        ))}

      <AnimatePresence mode="wait" initial={false}>
        {showIdentity ? (
          <motion.div
            key="identity"
            className="space-y-6"
            initial={{ opacity: 0, x: -16 }}
            animate={{ opacity: 1, x: 0 }}
            exit={{ opacity: 0, x: -16 }}
            transition={{ duration: 0.28 }}
          >
            <AuthField label="Full name" name="full_name" autoComplete="name" required value={values.full_name} onChange={update("full_name")} error={fieldErrors.full_name} />
            <AuthField label={reader ? "Email" : "Work email"} name="email" type="email" autoComplete="email" required readOnly={Boolean(invitation)} value={values.email} onChange={update("email")} error={fieldErrors.email} />
            <AuthField label="Password" name="password" type="password" autoComplete="new-password" required revealable hint="At least 12 characters." value={values.password} onChange={update("password")} error={fieldErrors.password} />
            <AuthField label="Confirm password" name="confirm_password" type="password" autoComplete="new-password" required revealable value={values.confirm_password} onChange={update("confirm_password")} error={fieldErrors.confirm_password} />
          </motion.div>
        ) : (
          <motion.div
            key="studio"
            className="space-y-6"
            initial={{ opacity: 0, x: 16 }}
            animate={{ opacity: 1, x: 0 }}
            exit={{ opacity: 0, x: 16 }}
            transition={{ duration: 0.28 }}
          >
            <AuthField label="Organization name" name="organization_name" autoComplete="organization" required value={values.organization_name} onChange={update("organization_name")} error={fieldErrors.organization_name} placeholder="e.g. Meridian Studios" />
            <fieldset>
              <legend className="text-[11px] font-medium tracking-[0.16em] text-silver-500 uppercase">
                Organization type
              </legend>
              <div className="mt-3 grid grid-cols-2 gap-2">
                {ORGANIZATION_TYPES.map((type) => (
                  <label
                    key={type}
                    className="cursor-pointer rounded-xl border border-white/[0.08] px-3 py-2.5 text-[13px] text-silver-400 transition hover:border-white/20 has-[:checked]:border-electric-300/50 has-[:checked]:bg-electric-500/10 has-[:checked]:text-silver-50 has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-electric-400"
                  >
                    <input
                      type="radio"
                      name="organization_type"
                      value={type}
                      className="sr-only"
                      checked={organizationType === type}
                      onChange={() => setOrganizationType(type)}
                    />
                    {ORGANIZATION_TYPE_LABELS[type]}
                  </label>
                ))}
              </div>
              {fieldErrors.organization_type && (
                <p role="alert" className="mt-2 text-xs text-danger">{fieldErrors.organization_type}</p>
              )}
            </fieldset>
          </motion.div>
        )}
      </AnimatePresence>

      {(single || !showIdentity) && (
        <div>
          <label className="flex cursor-pointer items-start gap-3 text-sm leading-6 text-silver-400">
            <input type="checkbox" name="accept_terms" value="true" className="auth-check mt-1" required />
            <span>
              I agree to the Narrato terms of service and acknowledge the privacy policy.
            </span>
          </label>
          {fieldErrors.accept_terms && (
            <p role="alert" className="mt-2 text-xs text-danger">{fieldErrors.accept_terms}</p>
          )}
        </div>
      )}

      <div className="flex items-center gap-3">
        {!single && !showIdentity && (
          <button
            type="button"
            onClick={() => setSelectedStep(1)}
            className="grid size-12 shrink-0 place-items-center rounded-full border border-white/12 text-silver-200 transition hover:border-white/30"
            aria-label="Back to your identity"
          >
            <ArrowLeft size={16} />
          </button>
        )}
        {!single && showIdentity ? (
          <button
            type="submit"
            className="gateway-cta group inline-flex h-12 w-full items-center justify-center gap-3 rounded-full text-sm font-semibold text-ink-950"
          >
            Continue to your studio
            <ArrowRight size={16} aria-hidden="true" className="transition-transform group-hover:translate-x-0.5" />
          </button>
        ) : (
          <AuthSubmit pending={pending} pendingLabel="Founding your studio…">
            {invitation ? "Create account and join" : reader ? "Create account" : "Create studio"}
          </AuthSubmit>
        )}
      </div>
      <p className="text-center text-sm text-silver-500">
        Already have an account?{" "}
        <Link href="/login" className="text-silver-50 underline decoration-electric-300/50 underline-offset-4">
          Sign in
        </Link>
      </p>
    </form>
  );
}
