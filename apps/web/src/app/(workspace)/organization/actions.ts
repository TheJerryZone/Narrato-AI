"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";
import {
  createOrganization,
  deleteOrganizationLogo,
  updateOrganization,
  uploadOrganizationLogo,
} from "@/lib/api/data";
import type { AuthFormState } from "@/lib/auth/form-state";
import { formValue, mutationErrorState } from "@/lib/forms/api-form-state";
import type {
  OrganizationSize,
  OrganizationType,
} from "@/lib/organization-options";
import {
  isAuthenticationExpired,
  sessionExpiryHref,
} from "@/lib/auth/session-expiry";

export async function createOrganizationAction(
  _: AuthFormState,
  formData: FormData,
): Promise<AuthFormState> {
  const name = formValue(formData, "name");
  const organizationType = formValue(formData, "organization_type");
  const preferredLanguage = formValue(formData, "preferred_language") || "en";
  const timezone = formValue(formData, "timezone") || "UTC";
  if (name.length < 2) {
    return { fieldErrors: { name: "Enter at least two characters." } };
  }
  if (!organizationType) {
    return { fieldErrors: { organization_type: "Choose an organization type." } };
  }

  try {
    await createOrganization({
      name,
      organization_type: organizationType as OrganizationType,
      preferred_language: preferredLanguage,
      timezone,
    });
  } catch (error) {
    if (isAuthenticationExpired(error)) {
      redirect(sessionExpiryHref("/organization/new"));
    }
    return mutationErrorState(error, ["name", "organization_type"]);
  }
  revalidatePath("/deck");
  redirect("/deck");
}

export async function updateOrganizationAction(
  organizationId: string,
  _: AuthFormState,
  formData: FormData,
): Promise<AuthFormState> {
  const name = formValue(formData, "name");
  const organizationType = formValue(formData, "organization_type");
  if (name.length < 2) {
    return { fieldErrors: { name: "Enter at least two characters." } };
  }
  if (!organizationType) {
    return { fieldErrors: { organization_type: "Choose an organization type." } };
  }

  try {
    await updateOrganization(organizationId, {
      name,
      organization_type: organizationType as OrganizationType,
      description: formValue(formData, "description") || null,
      industry: formValue(formData, "industry") || null,
      size: (formValue(formData, "size") || null) as OrganizationSize | null,
      website: formValue(formData, "website") || null,
      country: formValue(formData, "country") || null,
      preferred_language: formValue(formData, "preferred_language"),
      timezone: formValue(formData, "timezone"),
    });
  } catch (error) {
    if (isAuthenticationExpired(error)) {
      redirect(sessionExpiryHref("/organization"));
    }
    return mutationErrorState(error, [
      "name",
      "organization_type",
      "description",
      "industry",
      "size",
      "website",
      "country",
      "preferred_language",
      "timezone",
    ]);
  }

  revalidatePath("/organization");
  revalidatePath("/deck");
  revalidatePath("/settings");
  return { fieldErrors: {}, notice: "Studio profile saved." };
}

export async function uploadOrganizationLogoAction(
  organizationId: string,
  _: AuthFormState,
  formData: FormData,
): Promise<AuthFormState> {
  const file = formData.get("file");
  if (!(file instanceof File) || file.size === 0) {
    return { fieldErrors: { file: "Choose a PNG, JPEG, or WebP logo." } };
  }
  if (file.size > 1024 * 1024) {
    return { fieldErrors: { file: "Logo files must be 1 MiB or smaller." } };
  }
  if (!["image/png", "image/jpeg", "image/webp"].includes(file.type)) {
    return { fieldErrors: { file: "Choose a PNG, JPEG, or WebP logo." } };
  }

  try {
    await uploadOrganizationLogo(organizationId, file);
  } catch (error) {
    if (isAuthenticationExpired(error)) {
      redirect(sessionExpiryHref("/organization"));
    }
    return mutationErrorState(error, ["file"]);
  }
  revalidatePath("/organization");
  revalidatePath("/deck");
  return { fieldErrors: {}, notice: "Studio logo updated." };
}

export async function removeOrganizationLogoAction(
  organizationId: string,
  previousState: AuthFormState,
  formData: FormData,
): Promise<AuthFormState> {
  void previousState;
  void formData;
  try {
    await deleteOrganizationLogo(organizationId);
  } catch (error) {
    if (isAuthenticationExpired(error)) {
      redirect(sessionExpiryHref("/organization"));
    }
    return mutationErrorState(error, []);
  }
  revalidatePath("/organization");
  revalidatePath("/deck");
  return { fieldErrors: {}, notice: "Studio logo removed." };
}
