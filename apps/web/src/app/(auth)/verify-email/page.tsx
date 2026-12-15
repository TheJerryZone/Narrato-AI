import type { Metadata } from "next";
import Link from "next/link";
import { AuthPanel } from "@/components/auth/auth-panel";
import { FormAlert } from "@/components/auth/form-alert";
import { VerifyEmailForm } from "@/components/auth/verify-email-form";

export const metadata: Metadata = { title: "Confirm your email" };

export default async function VerifyEmailPage({
  searchParams,
}: {
  searchParams: Promise<{ token?: string }>;
}) {
  const { token } = await searchParams;

  return (
    <AuthPanel
      eyebrow="Verification"
      title="Confirm your email"
      description="Confirming your address lets you invite collaborators and accept studio invitations."
    >
      {token ? (
        <VerifyEmailForm token={token} />
      ) : (
        <FormAlert tone="error">
          This verification link is incomplete. Open the latest link from your inbox, or resend it from{" "}
          <Link href="/settings" className="underline">Account settings</Link>.
        </FormAlert>
      )}
    </AuthPanel>
  );
}
