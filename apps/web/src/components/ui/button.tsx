import clsx from "clsx";
import Link from "next/link";
import type {
  ButtonHTMLAttributes,
  ReactNode,
} from "react";

export type ButtonVariant = "primary" | "secondary" | "ghost";
export type ButtonSize = "sm" | "md";

const variants: Record<ButtonVariant, string> = {
  primary:
    "border border-electric-300/20 bg-electric-500 text-white shadow-[inset_0_1px_0_rgb(255_255_255/18%)] hover:bg-electric-400",
  secondary:
    "border border-white/10 bg-white/[0.035] text-silver-200 hover:border-electric-300/25 hover:bg-white/[0.07]",
  ghost: "border border-transparent text-silver-300 hover:bg-white/[0.06] hover:text-silver-50",
};

const sizes: Record<ButtonSize, string> = {
  sm: "min-h-9 gap-2 px-3 text-xs",
  md: "min-h-11 gap-2.5 px-4 text-sm",
};

export interface ButtonProps
  extends Omit<ButtonHTMLAttributes<HTMLButtonElement>, "size"> {
  href?: string;
  variant?: ButtonVariant;
  size?: ButtonSize;
  children: ReactNode;
}

export function Button({
  href,
  variant = "primary",
  size = "md",
  className,
  children,
  ...props
}: ButtonProps) {
  const classes = clsx(
    "inline-flex items-center justify-center rounded-xl font-medium transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-electric-400 disabled:pointer-events-none disabled:opacity-50",
    variants[variant],
    sizes[size],
    className,
  );

  if (href) {
    return (
      <Link className={classes} href={href}>
        {children}
      </Link>
    );
  }

  return (
    <button className={classes} type="button" {...props}>
      {children}
    </button>
  );
}
