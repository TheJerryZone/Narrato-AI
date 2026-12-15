import clsx from "clsx";
import type { HTMLAttributes, ReactNode } from "react";

interface SurfaceProps extends Omit<HTMLAttributes<HTMLElement>, "title"> {
  as?: "article" | "div" | "section";
  title?: ReactNode;
  action?: ReactNode;
  children: ReactNode;
}

export function Surface({
  as: Element = "section",
  title,
  action,
  className,
  children,
  ...props
}: SurfaceProps) {
  return (
    <Element
      className={clsx("surface rounded-[14px] p-5 sm:p-6", className)}
      {...props}
    >
      {(title || action) && (
        <header className="mb-5 flex items-center justify-between gap-4">
          {title && (
            <h2 className="text-sm font-semibold tracking-wide text-silver-50">
              {title}
            </h2>
          )}
          {action}
        </header>
      )}
      {children}
    </Element>
  );
}
