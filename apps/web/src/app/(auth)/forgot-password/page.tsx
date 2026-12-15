import type { Metadata } from "next";
import Link from "next/link";
import { AuthPanel } from "@/components/auth/auth-panel";
import { ForgotPasswordForm } from "@/components/auth/forgot-password-form";

export const metadata: Metadata = { title: "Recover access" };

export default function ForgotPasswordPage() {
  return (
    <AuthPanel
      eyebrow="Recovery"
      title="Recover access"
      description="Enter your work email. If an account exists, we'll send a link to choose a new password."
      footer={
        <Link href="/login" className="text-silver-50 underline decoration-electric-300/50 underline-offset-4">
          Back to sign in
        </Link>
      }
    >
      <ForgotPasswordForm />
    </AuthPanel>
  );
}
