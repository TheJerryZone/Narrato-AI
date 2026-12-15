"use client";

import { Save } from "lucide-react";
import { useActionState, useState } from "react";
import type { ChangeEvent } from "react";
import { updateOrganizationAction } from "@/app/(workspace)/organization/actions";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { initialAuthFormState } from "@/lib/auth/form-state";
import {
  ORGANIZATION_SIZE_LABELS,
  ORGANIZATION_SIZES,
  ORGANIZATION_TYPE_LABELS,
  ORGANIZATION_TYPES,
} from "@/lib/organization-options";
import { PRIMARY_LANGUAGES } from "@/lib/universe-options";
import type { components } from "@narrato/contracts";

type OrganizationRead = components["schemas"]["OrganizationRead"];

export function OrganizationProfileForm({
  organization,
  editable,
  countries,
  timezones,
}: {
  organization: OrganizationRead;
  editable: boolean;
  countries: Array<{ code: string; label: string }>;
  timezones: string[];
}) {
  const action = updateOrganizationAction.bind(null, organization.id);
  const [state, formAction, pending] = useActionState(
    action,
    initialAuthFormState,
  );
  const [values, setValues] = useState({
    name: organization.name,
    organization_type: organization.organization_type,
    description: organization.description ?? "",
    industry: organization.industry ?? "",
    size: organization.size ?? "",
    website: organization.website ?? "",
    country: organization.country ?? "",
    preferred_language: organization.preferred_language,
    timezone: organization.timezone,
  });
  const update = (name: keyof typeof values) =>
    (event: ChangeEvent<HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement>) =>
      setValues((current) => ({ ...current, [name]: event.target.value }));
  const fieldError = (field: string) => state.fieldErrors[field];
  const availableTimezones =
    values.timezone && !timezones.includes(values.timezone)
      ? [values.timezone, ...timezones]
      : timezones;
  const languages = PRIMARY_LANGUAGES.some(
    (language) => language.tag === values.preferred_language,
  )
    ? PRIMARY_LANGUAGES
    : [
        { tag: values.preferred_language, label: values.preferred_language },
        ...PRIMARY_LANGUAGES,
      ];

  return (
    <form action={formAction} className="space-y-6">
      {state.formError && <Alert variant="error">{state.formError}</Alert>}
      {state.notice && <Alert variant="success">{state.notice}</Alert>}
      <fieldset disabled={!editable || pending} className="space-y-6">
        <Field id="name" label="Studio name" error={fieldError("name")}>
          {({ id, describedBy, invalid }) => (
            <Input
              id={id}
              name="name"
              value={values.name}
              onChange={update("name")}
              maxLength={160}
              aria-describedby={describedBy}
              aria-invalid={invalid}
            />
          )}
        </Field>
        <Field
          id="organization_type"
          label="Organization type"
          error={fieldError("organization_type")}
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
        <Field id="description" label="Description" error={fieldError("description")}>
          {({ id, describedBy, invalid }) => (
            <Textarea
              id={id}
              name="description"
              value={values.description}
              onChange={update("description")}
              maxLength={2000}
              aria-describedby={describedBy}
              aria-invalid={invalid}
            />
          )}
        </Field>
        <div className="grid gap-6 md:grid-cols-2">
          <Field id="industry" label="Industry" error={fieldError("industry")}>
            {({ id, describedBy, invalid }) => (
              <Input
                id={id}
                name="industry"
                value={values.industry}
                onChange={update("industry")}
                maxLength={120}
                aria-describedby={describedBy}
                aria-invalid={invalid}
              />
            )}
          </Field>
          <Field id="size" label="Team size" error={fieldError("size")}>
            {({ id, describedBy, invalid }) => (
              <Select
                id={id}
                name="size"
                value={values.size}
                onChange={update("size")}
                aria-describedby={describedBy}
                aria-invalid={invalid}
              >
                <option value="">Not specified</option>
                {ORGANIZATION_SIZES.map((size) => (
                  <option key={size} value={size}>
                    {ORGANIZATION_SIZE_LABELS[size]}
                  </option>
                ))}
              </Select>
            )}
          </Field>
        </div>
        <div className="grid gap-6 md:grid-cols-2">
          <Field id="website" label="Website" error={fieldError("website")}>
            {({ id, describedBy, invalid }) => (
              <Input
                id={id}
                name="website"
                type="url"
                value={values.website}
                onChange={update("website")}
                maxLength={2048}
                placeholder="https://"
                aria-describedby={describedBy}
                aria-invalid={invalid}
              />
            )}
          </Field>
          <Field id="country" label="Country or region" error={fieldError("country")}>
            {({ id, describedBy, invalid }) => (
              <Select
                id={id}
                name="country"
                value={values.country}
                onChange={update("country")}
                aria-describedby={describedBy}
                aria-invalid={invalid}
              >
                <option value="">Not specified</option>
                {countries.map(({ code, label }) => (
                  <option key={code} value={code}>
                    {label}
                  </option>
                ))}
              </Select>
            )}
          </Field>
        </div>
        <div className="grid gap-6 md:grid-cols-2">
          <Field
            id="preferred_language"
            label="Preferred language"
            error={fieldError("preferred_language")}
          >
            {({ id, describedBy, invalid }) => (
              <Select
                id={id}
                name="preferred_language"
                value={values.preferred_language}
                onChange={update("preferred_language")}
                aria-describedby={describedBy}
                aria-invalid={invalid}
              >
                {languages.map(({ tag, label }) => (
                  <option key={tag} value={tag}>
                    {label}
                  </option>
                ))}
              </Select>
            )}
          </Field>
          <Field id="timezone" label="Time zone" error={fieldError("timezone")}>
            {({ id, describedBy, invalid }) => (
              <Select
                id={id}
                name="timezone"
                value={values.timezone}
                onChange={update("timezone")}
                aria-describedby={describedBy}
                aria-invalid={invalid}
              >
                {availableTimezones.map((timezone) => (
                  <option key={timezone} value={timezone}>
                    {timezone}
                  </option>
                ))}
              </Select>
            )}
          </Field>
        </div>
      </fieldset>
      {editable ? (
        <div className="flex justify-end border-t border-white/[0.06] pt-5">
          <Button type="submit" disabled={pending}>
            <Save size={15} aria-hidden="true" />
            {pending ? "Saving…" : "Save studio profile"}
          </Button>
        </div>
      ) : (
        <p className="border-t border-white/[0.06] pt-4 text-xs text-silver-500">
          Your role can view the studio profile but cannot edit it.
        </p>
      )}
    </form>
  );
}
