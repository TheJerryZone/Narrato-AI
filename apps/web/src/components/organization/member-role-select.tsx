"use client";

import { useRouter } from "next/navigation";
import { useState, useTransition } from "react";
import { updateMemberRoleAction } from "@/app/(workspace)/organization/team-actions";
import type { components } from "@narrato/contracts";

type RoleRead = components["schemas"]["RoleRead"];

export function MemberRoleSelect({
  organizationId,
  userId,
  memberName,
  currentRole,
  roles,
}: {
  organizationId: string;
  userId: string;
  memberName: string;
  currentRole: string;
  roles: RoleRead[];
}) {
  const router = useRouter();
  const [role, setRole] = useState(currentRole);
  const [error, setError] = useState("");
  const [pending, startTransition] = useTransition();

  const changeRole = (nextRole: string) => {
    setRole(nextRole);
    setError("");
    startTransition(async () => {
      const result = await updateMemberRoleAction(
        organizationId,
        userId,
        nextRole,
      );
      if (!result.ok) {
        setRole(currentRole);
        setError(result.message ?? "The role could not be updated.");
        return;
      }
      router.refresh();
    });
  };

  return (
    <div className="min-w-36">
      <label className="sr-only" htmlFor={`role-${userId}`}>
        Role for {memberName}
      </label>
      <select
        id={`role-${userId}`}
        value={role}
        disabled={pending}
        onChange={(event) => changeRole(event.target.value)}
        className="h-10 w-full rounded-lg border border-white/10 bg-ink-950 px-3 text-sm text-silver-200 outline-none focus:border-electric-300/50 disabled:opacity-60"
      >
        {roles.map((item) => (
          <option key={item.key} value={item.key}>
            {item.name}
          </option>
        ))}
      </select>
      {error && (
        <p role="alert" className="mt-1 max-w-48 text-xs text-danger">
          {error}
        </p>
      )}
    </div>
  );
}
