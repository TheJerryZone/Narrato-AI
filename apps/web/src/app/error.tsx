"use client";

import { AlertTriangle } from "lucide-react";
import { ApiError } from "@/lib/api/errors";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";

export default function ApplicationError({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  const apiError = error instanceof ApiError ? error : undefined;
  const message = error.message.toLowerCase();
  const unreachable =
    apiError?.code === "api_unreachable" ||
    message.includes("api could not be reached");
  const authenticationRequired =
    apiError?.code === "authentication_required" ||
    message.includes("authentication is required");

  return (
    <main className="page-shell flex min-h-screen items-center justify-center">
      <div className="surface w-full max-w-xl rounded-[14px] p-6 sm:p-8">
        <div className="mb-5 grid size-11 place-items-center rounded-xl border border-danger/20 bg-danger/[0.08] text-danger">
          <AlertTriangle size={18} aria-hidden="true" />
        </div>
        <h1 className="text-xl font-semibold text-silver-50">
          {unreachable
            ? "Can't reach the Narrato API"
            : authenticationRequired
              ? "Authentication is required"
              : "Something went wrong"}
        </h1>
        <p className="mt-2 text-sm leading-6 text-silver-400">
          {unreachable
            ? "Start the API with make api-dev, then try again."
            : authenticationRequired
              ? "Sign in again to continue."
              : "Narrato could not load this page. Try again, or check the API logs if the issue continues."}
        </p>
        {apiError?.requestId && (
          <Alert variant="info" className="mt-5">
            Request ID: <span className="font-mono">{apiError.requestId}</span>
          </Alert>
        )}
        {authenticationRequired && (
          <Button className="mt-6" href="/api/auth/expire" variant="secondary">
            Sign in
          </Button>
        )}
        <Button
          className={authenticationRequired ? "mt-3" : "mt-6"}
          variant="secondary"
          onClick={reset}
        >
          Try again
        </Button>
      </div>
    </main>
  );
}
