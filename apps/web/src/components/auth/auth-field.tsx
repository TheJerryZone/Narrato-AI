"use client";

import { Eye, EyeOff } from "lucide-react";
import type { InputHTMLAttributes, ReactNode } from "react";
import { useId, useState } from "react";

interface AuthFieldProps extends InputHTMLAttributes<HTMLInputElement> {
  label: string;
  name: string;
  error?: string;
  hint?: ReactNode;
  revealable?: boolean;
}

export function AuthField({
  label,
  name,
  error,
  hint,
  revealable = false,
  type = "text",
  ...inputProps
}: AuthFieldProps) {
  const id = useId();
  const [revealed, setRevealed] = useState(false);
  const describedBy = [error ? `${id}-error` : null, hint ? `${id}-hint` : null]
    .filter(Boolean)
    .join(" ");

  return (
    <div className="group">
      <label
        htmlFor={id}
        className="text-[11px] font-medium tracking-[0.16em] text-silver-500 uppercase transition-colors group-focus-within:text-electric-300"
      >
        {label}
      </label>
      <div className="auth-input relative mt-2" data-invalid={error ? "" : undefined}>
        <input
          id={id}
          name={name}
          type={revealable && revealed ? "text" : type}
          aria-invalid={error ? true : undefined}
          aria-describedby={describedBy || undefined}
          className="h-12 w-full bg-transparent pr-10 text-[15px] text-silver-50 outline-none placeholder:text-silver-500/60"
          {...inputProps}
        />
        {revealable && (
          <button
            type="button"
            onClick={() => setRevealed((value) => !value)}
            className="absolute top-1/2 right-0 grid size-9 -translate-y-1/2 place-items-center rounded-lg text-silver-500 transition hover:text-silver-50"
            aria-label={revealed ? "Hide password" : "Show password"}
            aria-pressed={revealed}
          >
            {revealed ? <EyeOff size={16} /> : <Eye size={16} />}
          </button>
        )}
      </div>
      {hint && !error && (
        <p id={`${id}-hint`} className="mt-2 text-xs text-silver-500">
          {hint}
        </p>
      )}
      {error && (
        <p id={`${id}-error`} role="alert" className="mt-2 text-xs text-danger">
          {error}
        </p>
      )}
    </div>
  );
}
