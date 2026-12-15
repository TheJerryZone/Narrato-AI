"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { AnimatePresence, motion, useReducedMotion } from "motion/react";
import { BrandMark } from "@/components/shell/brand-mark";
import { GatewayCanvas } from "@/components/gateway/gateway-canvas";

const CAPTIONS: Array<{ prefix: string; label: string; line: string }> = [
  { prefix: "/register", label: "Found a studio", line: "Every universe begins with the people who keep it." },
  { prefix: "/forgot-password", label: "Recovery", line: "Lost keys are reissued. Worlds are never lost." },
  { prefix: "/reset-password", label: "Recovery", line: "Lost keys are reissued. Worlds are never lost." },
  { prefix: "/verify-email", label: "Verification", line: "Confirm your signal before the doors open wider." },
  { prefix: "/invitations", label: "Invitation", line: "A studio has opened its doors to you." },
  { prefix: "/login", label: "Access", line: "Return to the worlds you are building." },
];

export function AuthScene() {
  const pathname = usePathname();
  const reducedMotion = useReducedMotion() ?? false;
  const caption =
    CAPTIONS.find((item) => pathname.startsWith(item.prefix)) ??
    CAPTIONS[CAPTIONS.length - 1];

  return (
    <aside className="relative h-[30svh] min-h-56 overflow-hidden lg:sticky lg:top-0 lg:h-svh">
      <GatewayCanvas
        className="absolute inset-0 size-full"
        introDurationMs={1}
        playIntro={false}
        animate={!reducedMotion}
        aperture={3.2}
      />
      <div
        aria-hidden="true"
        className="pointer-events-none absolute inset-0 bg-gradient-to-b from-transparent via-transparent to-ink-950 lg:bg-gradient-to-r lg:via-transparent lg:to-ink-950"
      />
      <Link
        href="/"
        className="absolute top-5 left-5 z-10 flex items-center gap-3 rounded-full pr-3 sm:top-7 sm:left-8"
        aria-label="Narrato gateway"
      >
        <BrandMark className="size-7" />
        <span className="text-[12px] font-semibold tracking-[0.42em] text-silver-50">
          NARRATO
        </span>
      </Link>
      <div className="absolute bottom-10 left-8 z-10 hidden max-w-md lg:block xl:left-12">
        <AnimatePresence mode="wait">
          <motion.div
            key={caption.label}
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -6 }}
            transition={{ duration: 0.4 }}
          >
            <p className="font-mono text-[10px] tracking-[0.34em] text-electric-300/80 uppercase">
              The Gateway · {caption.label}
            </p>
            <p className="display-heading mt-3 text-3xl leading-tight text-silver-50/90">
              {caption.line}
            </p>
          </motion.div>
        </AnimatePresence>
      </div>
    </aside>
  );
}
