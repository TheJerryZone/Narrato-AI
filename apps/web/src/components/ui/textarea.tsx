import clsx from "clsx";
import type { TextareaHTMLAttributes } from "react";

export function Textarea({
  className,
  "aria-invalid": invalid,
  ...props
}: TextareaHTMLAttributes<HTMLTextAreaElement>) {
  return (
    <textarea
      className={clsx(
        "min-h-32 w-full resize-y rounded-xl border border-white/10 bg-ink-900 px-3.5 py-3 text-sm leading-6 text-silver-50 outline-none transition placeholder:text-silver-500 focus:border-electric-400/60 focus:ring-2 focus:ring-electric-400/15",
        invalid && "border-danger/60 focus:border-danger",
        className,
      )}
      aria-invalid={invalid}
      {...props}
    />
  );
}
