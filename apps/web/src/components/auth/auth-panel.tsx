"use client";

import type { ReactNode } from "react";
import { motion } from "motion/react";

export function AuthPanel({
  eyebrow,
  title,
  description,
  children,
  footer,
}: {
  eyebrow: string;
  title: string;
  description?: ReactNode;
  children: ReactNode;
  footer?: ReactNode;
}) {
  return (
    <motion.section
      initial={{ opacity: 0, y: 14, filter: "blur(6px)" }}
      animate={{ opacity: 1, y: 0, filter: "blur(0px)" }}
      transition={{ duration: 0.55, ease: [0.2, 0.7, 0.2, 1] }}
    >
      <p className="font-mono text-[10px] tracking-[0.34em] text-electric-300 uppercase">
        {eyebrow}
      </p>
      <h1 className="display-heading mt-4 text-[42px] leading-[1.05] text-silver-50">
        {title}
      </h1>
      {description && (
        <div className="mt-3 text-sm leading-6 text-silver-400">{description}</div>
      )}
      <div className="mt-9">{children}</div>
      {footer && (
        <div className="mt-8 border-t border-white/[0.06] pt-6 text-sm text-silver-400">
          {footer}
        </div>
      )}
    </motion.section>
  );
}
