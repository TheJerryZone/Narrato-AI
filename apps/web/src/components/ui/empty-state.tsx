import { ArrowRight, CircleDashed } from "lucide-react";
import type { ReactNode } from "react";
import { Button } from "@/components/ui/button";

export function EmptyState({
  eyebrow,
  title,
  description,
  href,
  actionLabel,
  icon,
}: {
  eyebrow?: string;
  title: string;
  description: string;
  href?: string;
  actionLabel?: string;
  icon?: ReactNode;
}) {
  return (
    <div className="mx-auto flex max-w-lg flex-col items-center text-center">
      <div className="mb-5 grid size-12 place-items-center rounded-2xl border border-electric-300/15 bg-electric-500/10 text-electric-300">
        {icon ?? <CircleDashed size={21} aria-hidden="true" />}
      </div>
      {eyebrow && (
        <p className="mb-2 text-[11px] font-semibold uppercase tracking-[0.18em] text-electric-300">
          {eyebrow}
        </p>
      )}
      <h2 className="text-lg font-semibold text-silver-50">{title}</h2>
      <p className="mt-2 max-w-md text-sm leading-6 text-silver-400">
        {description}
      </p>
      {href && actionLabel && (
        <Button href={href} className="mt-5">
          {actionLabel}
          <ArrowRight size={15} aria-hidden="true" />
        </Button>
      )}
    </div>
  );
}
