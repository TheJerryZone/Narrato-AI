import clsx from "clsx";
import type { HTMLAttributes } from "react";

export type BadgeVariant =
  | "neutral"
  | "electric"
  | "violet"
  | "amber"
  | "success";

const variants: Record<BadgeVariant, string> = {
  neutral: "border-white/10 bg-white/[0.04] text-silver-300",
  electric: "border-electric-400/20 bg-electric-500/10 text-electric-300",
  violet: "border-violet-400/20 bg-violet-500/10 text-violet-400",
  amber: "border-amber-400/20 bg-amber-500/10 text-amber-300",
  success: "border-success/20 bg-success/10 text-success",
};

export function Badge({
  variant = "neutral",
  className,
  ...props
}: HTMLAttributes<HTMLSpanElement> & { variant?: BadgeVariant }) {
  return (
    <span
      className={clsx(
        "inline-flex items-center rounded-full border px-2.5 py-1 text-[11px] font-medium leading-none",
        variants[variant],
        className,
      )}
      {...props}
    />
  );
}
