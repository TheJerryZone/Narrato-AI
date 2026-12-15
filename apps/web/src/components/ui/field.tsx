import type { ReactNode } from "react";

export interface FieldControlProps {
  id: string;
  describedBy?: string;
  invalid: boolean;
}

interface FieldProps {
  id: string;
  label: string;
  hint?: string;
  error?: string;
  children: (props: FieldControlProps) => ReactNode;
}

export function Field({ id, label, hint, error, children }: FieldProps) {
  const describedBy = [
    hint ? `${id}-hint` : undefined,
    error ? `${id}-error` : undefined,
  ]
    .filter(Boolean)
    .join(" ");

  return (
    <div className="space-y-2.5">
      <label
        htmlFor={id}
        className="block text-sm font-medium text-silver-200"
      >
        {label}
      </label>
      {children({ id, describedBy: describedBy || undefined, invalid: Boolean(error) })}
      {hint && (
        <p id={`${id}-hint`} className="text-xs leading-5 text-silver-400">
          {hint}
        </p>
      )}
      {error && (
        <p id={`${id}-error`} className="text-xs leading-5 text-danger">
          {error}
        </p>
      )}
    </div>
  );
}
