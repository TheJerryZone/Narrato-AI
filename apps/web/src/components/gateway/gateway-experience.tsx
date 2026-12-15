"use client";

import { ArrowRight } from "lucide-react";
import Link from "next/link";
import { motion, useReducedMotion } from "motion/react";
import { useCallback, useEffect, useState, useSyncExternalStore } from "react";
import { BrandMark } from "@/components/shell/brand-mark";
import { GatewayCanvas } from "@/components/gateway/gateway-canvas";
import { GATEWAY_SEEN_KEY } from "@/lib/auth/constants";

const INTRO_MS = 5200;
const WORDMARK = "NARRATO".split("");

function subscribeNoop() {
  return () => {};
}

function readSeen() {
  try {
    return window.localStorage.getItem(GATEWAY_SEEN_KEY) === "1";
  } catch {
    return true;
  }
}

function markSeen() {
  try {
    window.localStorage.setItem(GATEWAY_SEEN_KEY, "1");
  } catch {}
}

export function GatewayExperience({ hasSession }: { hasSession: boolean }) {
  const reducedMotion = useReducedMotion() ?? false;
  const seen = useSyncExternalStore(subscribeNoop, readSeen, () => true);
  const [skipped, setSkipped] = useState(false);
  const playIntro = !seen && !reducedMotion && !skipped;
  const [introDone, setIntroDone] = useState(false);
  const revealed = !playIntro || introDone;

  const skip = useCallback(() => {
    markSeen();
    setSkipped(true);
  }, []);

  useEffect(() => {
    if (!playIntro) return;
    const timer = window.setTimeout(() => {
      markSeen();
      setIntroDone(true);
    }, INTRO_MS * 0.82);
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") skip();
    };
    window.addEventListener("keydown", onKey);
    return () => {
      window.clearTimeout(timer);
      window.removeEventListener("keydown", onKey);
    };
  }, [playIntro, skip]);

  const delay = (seconds: number) => (playIntro ? seconds : 0);
  const primaryHref = hasSession ? "/deck" : "/login";

  return (
    <div className="relative isolate min-h-svh overflow-hidden bg-ink-950 text-silver-200">
      <GatewayCanvas
        key={playIntro ? "intro" : "settled"}
        className="absolute inset-0 size-full"
        introDurationMs={INTRO_MS}
        playIntro={playIntro}
        animate={!reducedMotion}
      />
      <div
        aria-hidden="true"
        className="pointer-events-none absolute inset-x-0 bottom-0 h-[55%] bg-gradient-to-t from-ink-950 via-ink-950/70 to-transparent"
      />

      <header className="relative z-10 flex items-center justify-between px-5 py-5 sm:px-10 sm:py-7">
        <motion.div
          className="flex items-center gap-3"
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ delay: delay(2.6), duration: 1 }}
        >
          <BrandMark className="size-7" />
          <span className="text-[12px] font-semibold tracking-[0.42em] text-silver-50">
            NARRATO
          </span>
        </motion.div>
        {playIntro && !introDone ? (
          <button
            type="button"
            onClick={skip}
            className="rounded-full border border-white/10 px-4 py-2 text-xs font-medium tracking-[0.14em] text-silver-400 uppercase transition hover:border-white/25 hover:text-silver-50"
          >
            Skip intro
          </button>
        ) : (
          <Link
            href={primaryHref}
            className="rounded-full border border-white/10 px-4 py-2 text-xs font-medium tracking-[0.14em] text-silver-200 uppercase transition hover:border-electric-300/40 hover:text-silver-50"
          >
            {hasSession ? "Command Deck" : "Sign in"}
          </Link>
        )}
      </header>

      <main className="relative z-10 flex min-h-[calc(100svh-96px)] flex-col items-center justify-end px-6 pb-14 text-center sm:pb-20">
        <motion.p
          className="max-w-[18rem] font-mono text-[10px] leading-5 tracking-[0.28em] text-electric-300/80 uppercase sm:max-w-none sm:text-[11px] sm:tracking-[0.38em]"
          initial={{ opacity: 0, y: 8 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: delay(2.9), duration: 0.9 }}
        >
          Story universe &amp; IP development platform
        </motion.p>
        <h1 className="mt-5 flex justify-center gap-[0.12em] pl-[0.12em] text-[15vw] leading-none font-light tracking-[0.12em] text-silver-50 sm:text-[96px] lg:text-[120px]">
          <span className="sr-only">Narrato</span>
          {WORDMARK.map((letter, index) => (
            <motion.span
              key={index}
              aria-hidden="true"
              className="gateway-letter"
              initial={{ opacity: 0, filter: "blur(14px)", y: 10 }}
              animate={{ opacity: 1, filter: "blur(0px)", y: 0 }}
              transition={{
                delay: delay(3.0 + index * 0.11),
                duration: playIntro ? 1.1 : 0,
                ease: [0.2, 0.7, 0.2, 1],
              }}
            >
              {letter}
            </motion.span>
          ))}
        </h1>
        <motion.p
          className="display-heading mt-5 max-w-xl text-xl text-silver-200/90 italic sm:text-2xl"
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ delay: delay(3.9), duration: 1 }}
        >
          Where fictional universes are built, governed and expanded.
        </motion.p>
        <motion.div
          className="mt-10 flex flex-col items-center gap-3 sm:flex-row"
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: revealed ? 1 : 0, y: revealed ? 0 : 10 }}
          transition={{ duration: playIntro ? 0.8 : 0 }}
        >
          <Link
            href={primaryHref}
            className="gateway-cta group inline-flex h-12 items-center gap-3 rounded-full px-7 text-sm font-semibold text-ink-950"
          >
            {hasSession ? "Enter Command Deck" : "Enter Narrato"}
            <ArrowRight
              size={16}
              aria-hidden="true"
              className="transition-transform group-hover:translate-x-0.5"
            />
          </Link>
          {!hasSession && (
            <Link
              href="/register"
              className="inline-flex h-12 items-center rounded-full border border-white/12 px-6 text-sm font-medium text-silver-200 transition hover:border-white/30 hover:text-silver-50"
            >
              Create a studio account
            </Link>
          )}
        </motion.div>
      </main>
    </div>
  );
}
