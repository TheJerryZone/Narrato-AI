"use client";

import { BookOpen, Building2, House, LayoutGrid, UserRound } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { isNavigationItemActive } from "@/config/navigation";

const DOCK = [
  { href: "/deck", label: "Deck", icon: House },
  { href: "/universes", label: "Universes", icon: BookOpen },
  { href: "/organization", label: "Studio", icon: Building2 },
  { href: "/settings", label: "Account", icon: UserRound },
];

export function MobileDock({ onOpenDeck }: { onOpenDeck: () => void }) {
  const pathname = usePathname();
  const linkClass =
    "flex h-14 flex-1 flex-col items-center justify-center gap-1 rounded-2xl text-[10px] font-medium text-silver-500 transition aria-[current=page]:text-silver-50";

  return (
    <nav
      aria-label="Primary"
      className="fixed inset-x-3 bottom-[max(12px,env(safe-area-inset-bottom))] z-40 flex items-center gap-1 rounded-[22px] border border-white/10 bg-ink-900/90 p-1.5 shadow-[0_20px_60px_rgba(0,0,0,0.6)] backdrop-blur-xl lg:hidden"
    >
      {DOCK.slice(0, 2).map(({ href, label, icon: Icon }) => (
        <Link key={href} href={href} className={linkClass} aria-current={isNavigationItemActive(pathname, href) ? "page" : undefined}>
          <Icon size={19} strokeWidth={1.7} aria-hidden="true" />
          {label}
        </Link>
      ))}
      <button
        type="button"
        onClick={onOpenDeck}
        className="mx-1 grid size-14 shrink-0 place-items-center rounded-2xl bg-gradient-to-b from-electric-400 to-electric-600 text-white shadow-[0_8px_30px_rgba(59,108,246,0.5)]"
        aria-label="Open control deck"
      >
        <LayoutGrid size={20} aria-hidden="true" className="pointer-events-none" />
      </button>
      {DOCK.slice(2).map(({ href, label, icon: Icon }) => (
        <Link key={href} href={href} className={linkClass} aria-current={isNavigationItemActive(pathname, href) ? "page" : undefined}>
          <Icon size={19} strokeWidth={1.7} aria-hidden="true" />
          {label}
        </Link>
      ))}
    </nav>
  );
}
