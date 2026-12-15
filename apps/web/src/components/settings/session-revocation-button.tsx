"use client";

import { useRouter } from "next/navigation";
import { useState, useTransition } from "react";
import { revokeSessionAction } from "@/app/(workspace)/settings/actions";

export function SessionRevocationButton({
  sessionId,
  current,
}: {
  sessionId: string;
  current: boolean;
}) {
  const router = useRouter();
  const [message, setMessage] = useState("");
  const [pending, startTransition] = useTransition();

  const revoke = () => {
    setMessage("");
    startTransition(async () => {
      const result = await revokeSessionAction(sessionId);
      if (!result.ok) {
        setMessage(result.message ?? "This session could not be revoked.");
        return;
      }
      router.refresh();
    });
  };

  return (
    <div className="flex flex-col items-start gap-2">
      <button
        type="button"
        onClick={revoke}
        disabled={pending}
        className="rounded-lg border border-white/10 px-3 py-2 text-xs text-silver-300 transition hover:border-danger/30 hover:text-danger disabled:opacity-60"
      >
        {pending ? "Revoking…" : current ? "Sign out this device" : "Revoke session"}
      </button>
      {message && (
        <p role="alert" className="max-w-56 text-xs text-danger">
          {message}
        </p>
      )}
    </div>
  );
}
