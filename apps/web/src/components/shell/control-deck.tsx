"use client";

import { ArrowUpRight, Search, X } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { AnimatePresence, motion } from "motion/react";
import { useEffect, useMemo, useRef, useState } from "react";
import {
  ENVIRONMENT_LABELS,
  GROUP_DESCRIPTIONS,
  isNavigationItemActive,
  navigationGroups,
  navigationItems,
} from "@/config/navigation";

export function ControlDeck({ open, onClose }: { open: boolean; onClose: () => void }) {
  const pathname = usePathname();
  const [query, setQuery] = useState("");
  const searchRef = useRef<HTMLInputElement>(null);
  const dialogRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    const previous = document.activeElement as HTMLElement | null;
    const frame = requestAnimationFrame(() => searchRef.current?.focus());
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
      if (event.key === "Tab" && dialogRef.current) {
        const focusable = dialogRef.current.querySelectorAll<HTMLElement>("a, button, input");
        const first = focusable[0];
        const last = focusable[focusable.length - 1];
        if (event.shiftKey && document.activeElement === first) {
          event.preventDefault();
          last.focus();
        } else if (!event.shiftKey && document.activeElement === last) {
          event.preventDefault();
          first.focus();
        }
      }
    };
    document.addEventListener("keydown", onKey);
    document.body.style.overflow = "hidden";
    return () => {
      cancelAnimationFrame(frame);
      document.removeEventListener("keydown", onKey);
      document.body.style.overflow = "";
      previous?.focus();
    };
  }, [open, onClose]);

  const matches = useMemo(() => {
    const term = query.trim().toLowerCase();
    return navigationItems.filter(
      (item) =>
        !term ||
        item.label.toLowerCase().includes(term) ||
        item.summary.toLowerCase().includes(term),
    );
  }, [query]);

  return (
    <AnimatePresence onExitComplete={() => setQuery("")}>
      {open && (
        <motion.div
          ref={dialogRef}
          role="dialog"
          aria-modal="true"
          aria-label="Universe Control Deck"
          className="fixed inset-0 z-[60] overflow-y-auto bg-ink-950/90 backdrop-blur-2xl"
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          transition={{ duration: 0.25 }}
        >
          <div aria-hidden="true" className="deck-horizon pointer-events-none fixed inset-x-0 top-0 h-[60vh]" />
          <div className="relative mx-auto w-[min(100%-32px,1180px)] pt-6 pb-28 sm:pt-12">
            <div className="flex items-center justify-between gap-4">
              <div>
                <p className="font-mono text-[10px] tracking-[0.34em] text-electric-300 uppercase">
                  Universe Control Deck
                </p>
                <h2 className="display-heading mt-2 text-3xl text-silver-50 sm:text-4xl">Select a system</h2>
              </div>
              <button
                type="button"
                onClick={onClose}
                className="grid size-11 place-items-center rounded-full border border-white/10 text-silver-200 transition hover:border-white/30"
                aria-label="Close control deck"
              >
                <X size={18} />
              </button>
            </div>
            <label className="mt-7 flex h-12 items-center gap-3 rounded-2xl border border-white/10 bg-white/[0.03] px-4 focus-within:border-electric-300/50">
              <Search size={16} className="text-silver-500" aria-hidden="true" />
              <span className="sr-only">Filter systems</span>
              <input
                ref={searchRef}
                value={query}
                onChange={(event) => setQuery(event.target.value)}
                placeholder="Jump to a system…"
                className="h-full flex-1 bg-transparent text-sm text-silver-50 outline-none placeholder:text-silver-500"
              />
              <kbd className="hidden rounded-md border border-white/10 px-1.5 py-0.5 font-mono text-[10px] text-silver-500 sm:block">ESC</kbd>
            </label>
            <div className="mt-10 space-y-10 [perspective:1400px]">
              {[...navigationGroups, "Settings" as const].map((group, groupIndex) => {
                const items = matches.filter((item) => item.group === group);
                if (!items.length) return null;
                return (
                  <section key={group} aria-labelledby={`deck-${group}`}>
                    <div className="flex items-baseline gap-4">
                      <h3 id={`deck-${group}`} className="font-mono text-[11px] tracking-[0.3em] text-silver-50 uppercase">
                        {group}
                      </h3>
                      {group !== "Settings" && (
                        <p className="text-xs text-silver-500">{GROUP_DESCRIPTIONS[group]}</p>
                      )}
                    </div>
                    <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
                      {items.map((item, index) => {
                        const Icon = item.icon;
                        const active = isNavigationItemActive(pathname, item.href);
                        return (
                          <motion.div
                            key={item.id}
                            initial={{ opacity: 0, rotateX: 14, y: 24 }}
                            animate={{ opacity: 1, rotateX: 0, y: 0 }}
                            transition={{ delay: 0.04 * (groupIndex * 3 + index), duration: 0.45, ease: [0.2, 0.7, 0.2, 1] }}
                          >
                            <Link
                              href={item.href}
                              onClick={onClose}
                              aria-current={active ? "page" : undefined}
                              data-environment={item.environment}
                              className="system-tile group relative flex h-full min-h-[132px] flex-col justify-between overflow-hidden rounded-2xl border border-white/[0.07] bg-white/[0.025] p-5 transition duration-300 hover:-translate-y-0.5 hover:border-[color:var(--env)]/40"
                            >
                              <span aria-hidden="true" className="system-tile-glow absolute inset-0 opacity-0 transition-opacity duration-300 group-hover:opacity-100" />
                              <div className="relative flex items-start justify-between">
                                <span className="grid size-10 place-items-center rounded-xl border border-white/10 text-[color:var(--env)]">
                                  <Icon size={18} strokeWidth={1.6} aria-hidden="true" />
                                </span>
                                <span className="font-mono text-[9px] tracking-[0.18em] text-silver-500 uppercase">
                                  {active ? "You are here" : item.status === "in_development" ? "In development" : ENVIRONMENT_LABELS[item.environment]}
                                </span>
                              </div>
                              <div className="relative mt-5">
                                <p className="flex items-center gap-1.5 text-[15px] font-medium text-silver-50">
                                  {item.label}
                                  <ArrowUpRight size={14} className="text-silver-500 transition group-hover:text-[color:var(--env)]" aria-hidden="true" />
                                </p>
                                <p className="mt-1 line-clamp-2 text-xs leading-5 text-silver-400">{item.summary}</p>
                              </div>
                            </Link>
                          </motion.div>
                        );
                      })}
                    </div>
                  </section>
                );
              })}
              {!matches.length && <p className="text-sm text-silver-400">No system matches “{query}”.</p>}
            </div>
          </div>
        </motion.div>
      )}
    </AnimatePresence>
  );
}
