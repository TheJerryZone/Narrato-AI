import type { Metadata } from "next";
import Link from "next/link";
import { AuthPanel } from "@/components/auth/auth-panel";
import { InvitationResponseForm } from "@/components/auth/invitation-response-form";
import { FormAlert } from "@/components/auth/form-alert";
import { lookupInvitation, getMe } from "@/lib/api/data";
import { ApiError, normalizeApiError } from "@/lib/api/errors";
import { getSessionToken } from "@/lib/auth/session";

export const metadata: Metadata = { title: "Studio invitation" };

function unavailableMessage(error: unknown): string {
  const normalized = normalizeApiError(error);
  if (normalized instanceof ApiError) {
    if (normalized.status === 410) return "This invitation has expired.";
    if (normalized.status === 409) return "This invitation has already been used.";
    if (normalized.status === 404) return "This invitation could not be found.";
  }
  return "This invitation could not be loaded. Try again later.";
}

export default async function AcceptInvitationPage({
  searchParams,
}: {
  searchParams: Promise<{ token?: string }>;
}) {
  const { token } = await searchParams;

  if (!token) {
    return (
      <AuthPanel eyebrow="Invitation" title="Invitation unavailable">
        <FormAlert tone="error">This invitation link is incomplete.</FormAlert>
      </AuthPanel>
    );
  }

  let invitation;
  try {
    invitation = await lookupInvitation(token);
  } catch (error) {
    const message = unavailableMessage(error);
    return (
      <AuthPanel eyebrow="Invitation" title="Invitation unavailable">
        <FormAlert tone="error">{message}</FormAlert>
      </AuthPanel>
    );
  }

  const hasCookie = Boolean(await getSessionToken());
  let signedIn = false;
  let verified = false;
  if (hasCookie) {
    try {
      const me = await getMe();
      signedIn = true;
      verified = me.user.email_verified;
    } catch (error) {
      if (!(error instanceof ApiError) || error.status !== 401) throw error;
    }
  }

  const acceptUrl = `/invitations/accept?token=${encodeURIComponent(token)}`;
  const registerUrl = `/register?${new URLSearchParams({
    invitation_token: token,
  }).toString()}`;

  return (
    <AuthPanel
      eyebrow="Invitation"
      title={`Join ${invitation.organization_name}`}
      description={`${invitation.invited_by_name ?? "A studio member"} invited you to join as ${invitation.role_name}.`}
    >
      <div className="space-y-6">
        <div className="surface rounded-2xl p-5">
          <p className="text-xs text-silver-500">Invitation sent to</p>
          <p className="mt-1 break-all text-sm text-silver-100">{invitation.email}</p>
          <p className="mt-4 text-xs text-silver-500">
            Expires {new Intl.DateTimeFormat("en", { dateStyle: "medium" }).format(
              new Date(invitation.expires_at),
            )}
          </p>
        </div>

        {signedIn ? (
          <>
            {!verified && (
              <FormAlert tone="notice">
                Confirm your email before accepting this invitation.
              </FormAlert>
            )}
            <InvitationResponseForm token={token} />
          </>
        ) : (
          <div className="space-y-4">
            <Link
              href={registerUrl}
              className="gateway-cta inline-flex h-12 w-full items-center justify-center rounded-full text-sm font-semibold text-ink-950"
            >
              Create an account and join
            </Link>
            <p className="text-center text-sm text-silver-500">
              Already have an account?{" "}
              <Link
                href={`/login?${new URLSearchParams({ next: acceptUrl }).toString()}`}
                className="text-silver-50 underline decoration-electric-300/50 underline-offset-4"
              >
                Sign in
              </Link>
            </p>
          </div>
        )}
      </div>
    </AuthPanel>
  );
}
