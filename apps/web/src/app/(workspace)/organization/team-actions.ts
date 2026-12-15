"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";
import {
  createInvitation,
  getMe,
  removeMember,
  resendInvitation,
  revokeInvitation,
  setActiveOrganization,
  updateMemberRole,
} from "@/lib/api/data";
import { normalizeApiError } from "@/lib/api/errors";
import type { AuthFormState } from "@/lib/auth/form-state";
import { formValue, mutationErrorState } from "@/lib/forms/api-form-state";
import {
  isAuthenticationExpired,
  sessionExpiryHref,
} from "@/lib/auth/session-expiry";

export async function createInvitationAction(
  organizationId: string,
  _: AuthFormState,
  formData: FormData,
): Promise<AuthFormState> {
  const email = formValue(formData, "email").toLowerCase();
  const role = formValue(formData, "role");
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
    return { fieldErrors: { email: "Enter a valid email address." } };
  }
  if (!role) return { fieldErrors: { role: "Choose a role." } };

  try {
    const response = await createInvitation(organizationId, { email, role });
    revalidatePath("/organization/team");
    const notice =
      response.delivery === "sent"
        ? `Invitation sent to ${email}.`
        : response.delivery === "failed"
          ? `Invitation created, but the email to ${email} could not be delivered.`
          : `Invitation created. Email delivery is not configured for ${email}.`;
    return { fieldErrors: {}, notice };
  } catch (error) {
    if (isAuthenticationExpired(error)) {
      redirect(sessionExpiryHref("/organization/team"));
    }
    return mutationErrorState(error, ["email", "role"]);
  }
}

export async function resendOrganizationInvitationAction(
  organizationId: string,
  invitationId: string,
): Promise<{ ok: boolean; message?: string }> {
  try {
    const response = await resendInvitation(organizationId, invitationId);
    revalidatePath("/organization/team");
    return {
      ok: true,
      message:
        response.delivery === "sent"
          ? "Invitation sent again."
          : response.delivery === "failed"
            ? "The invitation was refreshed, but its email could not be delivered."
            : "The invitation was refreshed, but email delivery is not configured.",
    };
  } catch (error) {
    if (isAuthenticationExpired(error)) {
      redirect(sessionExpiryHref("/organization/team"));
    }
    return { ok: false, message: normalizeApiError(error).message };
  }
}

export async function revokeOrganizationInvitationAction(
  organizationId: string,
  invitationId: string,
): Promise<{ ok: boolean; message?: string }> {
  try {
    await revokeInvitation(organizationId, invitationId);
    revalidatePath("/organization/team");
    return { ok: true };
  } catch (error) {
    if (isAuthenticationExpired(error)) {
      redirect(sessionExpiryHref("/organization/team"));
    }
    return { ok: false, message: normalizeApiError(error).message };
  }
}

export async function updateMemberRoleAction(
  organizationId: string,
  userId: string,
  role: string,
): Promise<{ ok: boolean; message?: string }> {
  try {
    await updateMemberRole(organizationId, userId, role);
    revalidatePath("/organization/team");
    revalidatePath("/deck");
    return { ok: true };
  } catch (error) {
    if (isAuthenticationExpired(error)) {
      redirect(sessionExpiryHref("/organization/team"));
    }
    return { ok: false, message: normalizeApiError(error).message };
  }
}

export async function removeMemberAction(
  organizationId: string,
  userId: string,
): Promise<{ ok: boolean; message?: string }> {
  let destination: string | undefined;
  try {
    const me = await getMe();
    const leaving = me.user.id === userId;
    await removeMember(organizationId, userId);
    if (leaving) {
      const updatedMe = await getMe();
      const nextOrganization =
        updatedMe.organizations.find(
          (organization) => organization.id !== organizationId,
        ) ?? updatedMe.organizations[0];
      if (nextOrganization) {
        await setActiveOrganization(nextOrganization.id);
        destination = "/deck";
      } else {
        destination = "/organization/new";
      }
    } else {
      revalidatePath("/organization/team");
      revalidatePath("/deck");
    }
  } catch (error) {
    if (isAuthenticationExpired(error)) {
      redirect(sessionExpiryHref("/organization/team"));
    }
    return { ok: false, message: normalizeApiError(error).message };
  }
  if (destination) redirect(destination);
  return { ok: true };
}
