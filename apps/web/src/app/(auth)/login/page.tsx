import type { Metadata } from "next";
import Link from "next/link";
import { AuthPanel } from "@/components/auth/auth-panel";
import { LoginForm } from "@/components/auth/login-form";
import { safeInternalPath } from "@/lib/auth/redirects";

export const metadata: Metadata = { title: "Sign in" };

const NOTICES: Record<string, string> = {
  reset: "Your password was updated. Sign in with your new password.",
  signed_out: "You have been signed out.",
  expired: "Your session ended. Sign in again to continue.",
};

export default async function LoginPage({
  searchParams,
}: {
  searchParams: Promise<{ next?: string; notice?: string }>;
}) {
  const { next, notice } = await searchParams;
  const safeNext = safeInternalPath(next);

  return (
    <AuthPanel
      eyebrow="Access"
      title="Enter your studio"
      description="Sign in to continue building your universes."
      footer={
        <>
          New to Narrato?{" "}
          <Link
            href={safeNext ? `/register?next=${encodeURIComponent(safeNext)}` : "/register"}
            className="text-silver-50 underline decoration-electric-300/50 underline-offset-4 hover:decoration-electric-300"
          >
            Create a studio account
          </Link>
        </>
      }
    >
      <LoginForm next={safeNext} notice={notice ? NOTICES[notice] : undefined} />
    </AuthPanel>
  );
}
