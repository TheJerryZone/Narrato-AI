"use client";

import { useActionState, useState } from "react";
import { createInvitationAction } from "@/app/(workspace)/organization/team-actions";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { initialAuthFormState } from "@/lib/auth/form-state";
import type { components } from "@narrato/contracts";

type RoleRead = components["schemas"]["RoleRead"];

export function InvitationForm({
  organizationId,
  roles,
}: {
  organizationId: string;
  roles: RoleRead[];
}) {
  const action = createInvitationAction.bind(null, organizationId);
  const [state, formAction, pending] = useActionState(
    action,
    initialAuthFormState,
  );
  const [email, setEmail] = useState("");
  const [role, setRole] = useState(
    roles.find((item) => item.key === "writer")?.key ?? roles[0]?.key ?? "",
  );

  return (
    <form action={formAction} className="space-y-5">
      {state.formError && <Alert variant="error">{state.formError}</Alert>}
      {state.notice && <Alert variant="success">{state.notice}</Alert>}
      <div className="grid gap-4 sm:grid-cols-[minmax(0,1fr)_minmax(180px,0.55fr)]">
        <Field id="invite-email" label="Collaborator email" error={state.fieldErrors.email}>
          {({ id, describedBy, invalid }) => (
            <Input
              id={id}
              name="email"
              type="email"
              autoComplete="email"
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              required
              aria-describedby={describedBy}
              aria-invalid={invalid}
            />
          )}
        </Field>
        <Field id="invite-role" label="Role" error={state.fieldErrors.role}>
          {({ id, describedBy, invalid }) => (
            <Select
              id={id}
              name="role"
              value={role}
              onChange={(event) => setRole(event.target.value)}
              required
              aria-describedby={describedBy}
              aria-invalid={invalid}
            >
              {roles.map((item) => (
                <option key={item.key} value={item.key}>
                  {item.name}
                </option>
              ))}
            </Select>
          )}
        </Field>
      </div>
      <Button type="submit" disabled={pending || !roles.length}>
        {pending ? "Sending invitation…" : "Send invitation"}
      </Button>
    </form>
  );
}
