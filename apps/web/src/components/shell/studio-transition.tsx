"use client";

import { AnimatePresence, motion } from "motion/react";
import { createPortal } from "react-dom";
import { ORGANIZATION_TYPE_LABELS } from "@/lib/organization-options";
import type { AppOrganization } from "@/lib/workspace-context";

export function StudioTransition({ organization }: { organization: AppOrganization | null }) {
  if (typeof document === "undefined") return null;
  return createPortal(
    <AnimatePresence>
      {organization && (
        <motion.div
          role="status"
          aria-live="assertive"
          className="fixed inset-0 z-[80] grid place-items-center bg-ink-950"
          initial={{ clipPath: "inset(50% 0 50% 0)" }}
          animate={{ clipPath: "inset(0% 0 0% 0)" }}
          exit={{ opacity: 0 }}
          transition={{ duration: 0.45, ease: [0.7, 0, 0.2, 1] }}
        >
          <motion.span
            aria-hidden="true"
            className="absolute inset-x-0 top-1/2 h-px bg-gradient-to-r from-transparent via-electric-300 to-transparent"
            initial={{ scaleX: 0, opacity: 1 }}
            animate={{ scaleX: 1, opacity: 0.6 }}
            transition={{ duration: 0.6, ease: "easeOut" }}
          />
          <motion.div
            className="relative text-center"
            initial={{ opacity: 0, y: 12, filter: "blur(8px)" }}
            animate={{ opacity: 1, y: 0, filter: "blur(0px)" }}
            transition={{ delay: 0.2, duration: 0.5 }}
          >
            <p className="font-mono text-[10px] tracking-[0.36em] text-electric-300 uppercase">Entering studio</p>
            <p className="display-heading mt-4 text-5xl text-silver-50 sm:text-6xl">{organization.name}</p>
            <p className="mt-3 text-sm text-silver-500">
              {ORGANIZATION_TYPE_LABELS[organization.organization_type]}
            </p>
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>,
    document.body,
  );
}
