"use client";

import { Building2, LogOut, ShieldCheck, UsersRound } from "lucide-react";
import Link from "next/link";
import { AnimatePresence, motion } from "motion/react";
import { useEffect, useRef, useState } from "react";
import { logoutAction } from "@/app/(workspace)/actions";
import { initials } from "@/components/shell/initials";
import type { AppUser } from "@/lib/workspace-context";

export function UserMenu({ user }: { user: AppUser }) {
  const [open, setOpen] = useState(false);
  const rootRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    const onPointer = (event: PointerEvent) => {
      if (!rootRef.current?.contains(event.target as Node)) setOpen(false);
    };
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") setOpen(false);
    };
    document.addEventListener("pointerdown", onPointer);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("pointerdown", onPointer);
      document.removeEventListener("keydown", onKey);
    };
  }, [open]);

  const links = [
    { href: "/settings", label: "Account & security", icon: ShieldCheck },
    { href: "/organization", label: "Organization", icon: Building2 },
    { href: "/organization/team", label: "Team", icon: UsersRound },
  ];

  return (
    <div ref={rootRef} className="relative">
      <button
        type="button"
        onClick={() => setOpen((value) => !value)}
        aria-haspopup="menu"
        aria-expanded={open}
        aria-label={`Account menu for ${user.display_name}`}
        className="grid size-10 place-items-center rounded-full border border-electric-300/25 bg-electric-500/10 text-xs font-semibold text-electric-300 transition hover:border-electric-300/50"
      >
        {initials(user.display_name)}
      </button>
      <AnimatePresence>
        {open && (
          <motion.div
            role="menu"
            initial={{ opacity: 0, y: -6, scale: 0.98 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: -6, scale: 0.98 }}
            transition={{ duration: 0.18 }}
            className="absolute top-full right-0 z-50 mt-2 w-64 origin-top-right rounded-2xl border border-white/10 bg-ink-900/95 p-2 shadow-[0_30px_80px_rgba(0,0,0,0.6)] backdrop-blur-xl"
          >
            <div className="px-3 pt-2 pb-3">
              <p className="truncate text-sm font-medium text-silver-50">{user.display_name}</p>
              <p className="truncate text-xs text-silver-500">{user.email}</p>
            </div>
            <div className="border-t border-white/[0.06] pt-1">
              {links.map(({ href, label, icon: Icon }) => (
                <Link
                  key={href}
                  role="menuitem"
                  href={href}
                  onClick={() => setOpen(false)}
                  className="flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm text-silver-200 transition hover:bg-white/[0.05] hover:text-silver-50"
                >
                  <Icon size={15} aria-hidden="true" />
                  {label}
                </Link>
              ))}
            </div>
            <form action={logoutAction} className="mt-1 border-t border-white/[0.06] pt-1">
              <button
                type="submit"
                role="menuitem"
                className="flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-sm text-silver-200 transition hover:bg-white/[0.05] hover:text-silver-50"
              >
                <LogOut size={15} aria-hidden="true" />
                Sign out
              </button>
            </form>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
