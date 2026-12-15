import clsx from "clsx";
import { AlertCircle, CheckCircle2, Info } from "lucide-react";
import type { ReactNode } from "react";

const appearances = {
  error: {
    icon: AlertCircle,
    classes: "border-danger/20 bg-danger/[0.07] text-danger",
  },
  info: {
    icon: Info,
    classes: "border-electric-300/15 bg-electric-500/[0.07] text-electric-300",
  },
  success: {
    icon: CheckCircle2,
    classes: "border-success/20 bg-success/[0.07] text-success",
  },
};

export function Alert({
  variant = "info",
  children,
  className,
}: {
  variant?: keyof typeof appearances;
  children: ReactNode;
  className?: string;
}) {
  const appearance = appearances[variant];
  const Icon = appearance.icon;

  return (
    <div
      className={clsx(
        "flex gap-3 rounded-xl border px-4 py-3 text-sm leading-6",
        appearance.classes,
        className,
      )}
      role={variant === "error" ? "alert" : "status"}
    >
      <Icon className="mt-0.5 shrink-0" size={16} aria-hidden="true" />
      <div>{children}</div>
    </div>
  );
}
