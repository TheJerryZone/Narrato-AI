import type { Metadata } from "next";
import Link from "next/link";
import { AuthPanel } from "@/components/auth/auth-panel";
import { FormAlert } from "@/components/auth/form-alert";
import { RegisterForm } from "@/components/auth/register-form";
import { lookupInvitation } from "@/lib/api/data";
import { ApiError, normalizeApiError } from "@/lib/api/errors";
import { safeInternalPath } from "@/lib/auth/redirects";

type Search = Promise<{ next?: string; invitation_token?: string; token?: string; as?: string }>;

export async function generateMetadata({
  searchParams,
}: {
  searchParams: Search;
}): Promise<Metadata> {
  const reader = (await searchParams).as === "reader";
  return { title: reader ? "Create a reader account" : "Create a studio account" };
}

function invitationErrorMessage(error: unknown): string {
  const normalized = normalizeApiError(error);
  if (!(normalized instanceof ApiError)) {
    return "The invitation could not be loaded. Try again later.";
  }
  if (normalized.status === 410) {
    return "This invitation has expired. Ask the studio to send a new one.";
  }
  if (normalized.status === 409) {
    return "This invitation has already been used.";
  }
  if (normalized.status === 404) {
    return "This invitation could not be found.";
  }
  return "The invitation could not be loaded. Try again later.";
}

export default async function RegisterPage({
  searchParams,
}: {
  searchParams: Search;
}) {
  const { next, invitation_token, token, as } = await searchParams;
  const safeNext = safeInternalPath(next);
  const invitationToken = invitation_token ?? token;

  let invitation: Awaited<ReturnType<typeof lookupInvitation>> | undefined;
  let invitationError: string | undefined;
  if (invitationToken) {
    try {
      invitation = await lookupInvitation(invitationToken);
    } catch (error) {
      invitationError = invitationErrorMessage(error);
    }
  }

  if (invitationToken && invitation) {
    return (
      <AuthPanel
        eyebrow="Invitation"
        title="Join a studio"
        description="Create your account to accept the invitation."
      >
        <RegisterForm
          invitation={{
            token: invitationToken,
            email: invitation.email,
            organizationName: invitation.organization_name,
            roleName: invitation.role_name,
          }}
          next={safeNext}
        />
      </AuthPanel>
    );
  }

  if (invitationToken) {
    const message = invitationError ?? "This invitation could not be loaded.";
    return (
      <AuthPanel
        eyebrow="Invitation"
        title="Invitation unavailable"
        description={message}
        footer={
          <Link href="/login" className="text-silver-50 underline">
            Sign in
          </Link>
        }
      >
        <FormAlert tone="error">{message}</FormAlert>
      </AuthPanel>
    );
  }

  if (as === "reader") {
    return (
      <AuthPanel
        eyebrow="Read on Narrato"
        title="Create a reader account"
        description="Keep your place, save bookmarks and follow creators. You can open a studio later."
      >
        <RegisterForm reader next={safeNext} />
      </AuthPanel>
    );
  }

  return (
    <AuthPanel
      eyebrow="Found a studio"
      title="Open your studio"
      description="Create your account and the organization your team will work in."
    >
      <RegisterForm next={safeNext} />
    </AuthPanel>
  );
}
