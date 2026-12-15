import clsx from "clsx";
import type { HTMLAttributes } from "react";

export function Skeleton({
  className,
  ...props
}: HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      className={clsx(
        "animate-pulse rounded-lg bg-white/[0.06]",
        className,
      )}
      aria-hidden="true"
      {...props}
    />
  );
}
