"use client";

import { ArrowRight } from "lucide-react";
import type { ReactNode } from "react";

export function AuthSubmit({
  pending,
  children,
  pendingLabel,
  name,
  value,
}: {
  pending: boolean;
  children: ReactNode;
  pendingLabel: string;
  name?: string;
  value?: string;
}) {
  return (
    <button
      type="submit"
      name={name}
      value={value}
      disabled={pending}
      aria-busy={pending}
      className="gateway-cta group relative inline-flex h-12 w-full items-center justify-center gap-3 overflow-hidden rounded-full text-sm font-semibold text-ink-950 disabled:cursor-wait disabled:opacity-80"
    >
      {pending && <span aria-hidden="true" className="signal-sweep absolute inset-0" />}
      <span className="relative">{pending ? pendingLabel : children}</span>
      {!pending && (
        <ArrowRight
          size={16}
          aria-hidden="true"
          className="relative transition-transform group-hover:translate-x-0.5"
        />
      )}
    </button>
  );
}
