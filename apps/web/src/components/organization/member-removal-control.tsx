"use client";

import { useRouter } from "next/navigation";
import { useCallback, useEffect, useRef, useState, useTransition } from "react";
import { removeMemberAction } from "@/app/(workspace)/organization/team-actions";

export function MemberRemovalControl({
  organizationId,
  userId,
  memberName,
  memberEmail,
  self,
  disabledReason,
}: {
  organizationId: string;
  userId: string;
  memberName: string;
  memberEmail: string;
  self: boolean;
  disabledReason?: string;
}) {
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const [error, setError] = useState("");
  const [pending, startTransition] = useTransition();
  const triggerRef = useRef<HTMLButtonElement>(null);
  const cancelRef = useRef<HTMLButtonElement>(null);
  const dialogRef = useRef<HTMLDivElement>(null);

  const close = useCallback(() => {
    if (pending) return;
    setOpen(false);
    requestAnimationFrame(() => triggerRef.current?.focus());
  }, [pending]);

  useEffect(() => {
    if (!open) return;
    cancelRef.current?.focus();
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        event.preventDefault();
        close();
        return;
      }
      if (event.key !== "Tab" || !dialogRef.current) return;
      const focusable =
        dialogRef.current.querySelectorAll<HTMLElement>("button:not(:disabled)");
      const first = focusable[0];
      const last = focusable[focusable.length - 1];
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last?.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first?.focus();
      }
    };
    document.addEventListener("keydown", onKeyDown);
    return () => document.removeEventListener("keydown", onKeyDown);
  }, [close, open]);

  if (disabledReason) {
    return <span className="text-xs text-silver-500">{disabledReason}</span>;
  }

  const remove = () => {
    setError("");
    startTransition(async () => {
      const result = await removeMemberAction(organizationId, userId);
      if (!result.ok) {
        setError(result.message ?? "The member could not be removed.");
        return;
      }
      setOpen(false);
      router.refresh();
    });
  };

  return (
    <>
      <button
        type="button"
        ref={triggerRef}
        onClick={() => setOpen(true)}
        className="rounded-lg border border-danger/20 px-3 py-2 text-xs font-medium text-danger transition hover:bg-danger/[0.08]"
      >
        {self ? "Leave studio" : "Remove"}
      </button>
      {open && (
        <div className="fixed inset-0 z-[80] grid place-items-center bg-ink-950/80 p-4 backdrop-blur-sm">
          <div
            ref={dialogRef}
            role="alertdialog"
            aria-modal="true"
            aria-labelledby="remove-member-title"
            aria-describedby="remove-member-description"
            className="surface w-full max-w-md rounded-2xl p-6"
          >
            <h2 id="remove-member-title" className="text-lg font-semibold text-silver-50">
              {self ? "Leave this studio?" : `Remove ${memberName}?`}
            </h2>
            <p id="remove-member-description" className="mt-2 text-sm leading-6 text-silver-400">
              {self
                ? "You will lose access to this studio and its workspace."
                : `${memberEmail} will lose access to this studio and its workspace.`}
            </p>
            {error && (
              <p role="alert" className="mt-4 text-sm text-danger">
                {error}
              </p>
            )}
            <div className="mt-6 flex justify-end gap-3">
              <button
                type="button"
                ref={cancelRef}
                disabled={pending}
                onClick={close}
                className="rounded-lg border border-white/10 px-4 py-2 text-sm text-silver-300 hover:bg-white/[0.05]"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={pending}
                onClick={remove}
                className="rounded-lg bg-danger px-4 py-2 text-sm font-medium text-white disabled:opacity-60"
              >
                {pending ? "Working…" : self ? "Leave studio" : "Remove member"}
              </button>
            </div>
          </div>
        </div>
      )}
    </>
  );
}
