import type { Metadata } from "next";
import Link from "next/link";
import { AuthPanel } from "@/components/auth/auth-panel";
import { FormAlert } from "@/components/auth/form-alert";
import { ResetPasswordForm } from "@/components/auth/reset-password-form";

export const metadata: Metadata = { title: "Choose a new password" };

export default async function ResetPasswordPage({
  searchParams,
}: {
  searchParams: Promise<{ token?: string }>;
}) {
  const { token } = await searchParams;

  return (
    <AuthPanel
      eyebrow="Recovery"
      title="Choose a new password"
      description="Signing in again will be required on every device."
      footer={
        <Link href="/login" className="text-silver-50 underline decoration-electric-300/50 underline-offset-4">
          Back to sign in
        </Link>
      }
    >
      {token ? (
        <ResetPasswordForm token={token} />
      ) : (
        <FormAlert tone="error">
          This recovery link is incomplete. Request a new one from{" "}
          <Link href="/forgot-password" className="underline">Recover access</Link>.
        </FormAlert>
      )}
    </AuthPanel>
  );
}
