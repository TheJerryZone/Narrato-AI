"use client";

import { useActionState, useState } from "react";
import type { ChangeEvent } from "react";
import { createOrganizationAction } from "@/app/(workspace)/organization/actions";
import { AuthSubmit } from "@/components/auth/auth-submit";
import { FormAlert } from "@/components/auth/form-alert";
import { Field } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { initialAuthFormState } from "@/lib/auth/form-state";
import {
  ORGANIZATION_TYPE_LABELS,
  ORGANIZATION_TYPES,
} from "@/lib/organization-options";
import { PRIMARY_LANGUAGES } from "@/lib/universe-options";

export function CreateOrganizationForm({ timezones }: { timezones: string[] }) {
  const [state, action, pending] = useActionState(
    createOrganizationAction,
    initialAuthFormState,
  );
  const [values, setValues] = useState({
    name: "",
    organization_type: "independent_studio",
    preferred_language: "en",
    timezone: "UTC",
  });
  const update = (name: keyof typeof values) =>
    (event: ChangeEvent<HTMLInputElement | HTMLSelectElement>) =>
      setValues((current) => ({ ...current, [name]: event.target.value }));

  return (
    <form action={action} className="space-y-6">
      {state.formError && <FormAlert tone="error">{state.formError}</FormAlert>}
      <Field
        id="name"
        label="Studio name"
        hint="Choose the name your collaborators will see."
        error={state.fieldErrors.name}
      >
        {({ id, describedBy, invalid }) => (
          <Input
            id={id}
            name="name"
            autoComplete="organization"
            value={values.name}
            onChange={update("name")}
            maxLength={160}
            required
            aria-describedby={describedBy}
            aria-invalid={invalid}
          />
        )}
      </Field>
      <Field
        id="organization_type"
        label="Organization type"
        error={state.fieldErrors.organization_type}
      >
        {({ id, describedBy, invalid }) => (
          <Select
            id={id}
            name="organization_type"
            value={values.organization_type}
            onChange={update("organization_type")}
            aria-describedby={describedBy}
            aria-invalid={invalid}
          >
            {ORGANIZATION_TYPES.map((type) => (
              <option key={type} value={type}>
                {ORGANIZATION_TYPE_LABELS[type]}
              </option>
            ))}
          </Select>
        )}
      </Field>
      <div className="grid gap-6 md:grid-cols-2">
        <Field id="preferred_language" label="Preferred language">
          {({ id }) => (
            <Select
              id={id}
              name="preferred_language"
              value={values.preferred_language}
              onChange={update("preferred_language")}
            >
              {PRIMARY_LANGUAGES.map(({ tag, label }) => (
                <option key={tag} value={tag}>
                  {label}
                </option>
              ))}
            </Select>
          )}
        </Field>
        <Field id="timezone" label="Time zone">
          {({ id }) => (
            <Select
              id={id}
              name="timezone"
              value={values.timezone}
              onChange={update("timezone")}
            >
              {timezones.map((timezone) => (
                <option key={timezone} value={timezone}>
                  {timezone}
                </option>
              ))}
            </Select>
          )}
        </Field>
      </div>
      <AuthSubmit pending={pending} pendingLabel="Creating your studio…">
        Create studio
      </AuthSubmit>
    </form>
  );
}
