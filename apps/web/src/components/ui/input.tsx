import clsx from "clsx";
import type { InputHTMLAttributes } from "react";

export function Input({
  className,
  "aria-invalid": invalid,
  ...props
}: InputHTMLAttributes<HTMLInputElement>) {
  return (
    <input
      className={clsx(
        "min-h-11 w-full rounded-xl border border-white/10 bg-ink-900 px-3.5 text-sm text-silver-50 outline-none transition placeholder:text-silver-500 focus:border-electric-400/60 focus:ring-2 focus:ring-electric-400/15",
        invalid && "border-danger/60 focus:border-danger",
        className,
      )}
      aria-invalid={invalid}
      {...props}
    />
  );
}
