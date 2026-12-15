import clsx from "clsx";
import { ChevronDown } from "lucide-react";
import type { SelectHTMLAttributes } from "react";

export function Select({
  className,
  children,
  "aria-invalid": invalid,
  ...props
}: SelectHTMLAttributes<HTMLSelectElement>) {
  return (
    <span className="relative block">
      <select
        className={clsx(
          "min-h-11 w-full appearance-none rounded-xl border border-white/10 bg-ink-900 px-3.5 pr-10 text-sm text-silver-50 outline-none transition focus:border-electric-400/60 focus:ring-2 focus:ring-electric-400/15",
          invalid && "border-danger/60 focus:border-danger",
          className,
        )}
        aria-invalid={invalid}
        {...props}
      >
        {children}
      </select>
      <ChevronDown
        className="pointer-events-none absolute right-3.5 top-1/2 -translate-y-1/2 text-silver-400"
        size={16}
        aria-hidden="true"
      />
    </span>
  );
}
