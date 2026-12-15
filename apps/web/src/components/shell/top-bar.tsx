"use client";

import { Menu, X } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import type { ReadyWorkspaceContext } from "@/lib/workspace-context";
import { getCurrentNavigationItem } from "@/config/navigation";
import { Badge } from "@/components/ui/badge";

export function TopBar({
  context,
  onMenuClick,
  menuOpen = false,
}: {
  context: ReadyWorkspaceContext;
  onMenuClick: () => void;
  menuOpen?: boolean;
}) {
  const pathname = usePathname();
  const currentItem = getCurrentNavigationItem(pathname);
  const initials = context.user.display_name
    .split(/\s+/)
    .map((part) => part[0])
    .slice(0, 2)
    .join("")
    .toUpperCase();

  return (
    <header className="sticky top-0 z-30 flex h-[72px] items-center justify-between border-b border-white/[0.06] bg-ink-950/80 px-4 backdrop-blur-xl sm:px-6 lg:px-10">
      <div className="flex min-w-0 items-center gap-3">
        <button
          type="button"
          className="grid size-10 place-items-center rounded-xl border border-white/[0.08] text-silver-200 transition hover:bg-white/[0.05] lg:hidden"
          aria-label={menuOpen ? "Close navigation" : "Open navigation"}
          aria-expanded={menuOpen}
          onClick={onMenuClick}
        >
          {menuOpen ? <X size={18} /> : <Menu size={18} />}
        </button>
        <p className="truncate text-sm font-medium text-silver-50">
          {currentItem.label}
        </p>
      </div>
      <div className="flex items-center gap-3">
        {context.authMode === "development" && (
          <Badge variant="amber" className="hidden sm:inline-flex">
            Development identity
          </Badge>
        )}
        <Link
          href="/settings"
          className="grid size-10 place-items-center rounded-full border border-electric-300/20 bg-electric-500/10 text-xs font-semibold text-electric-300 transition hover:border-electric-300/40 hover:bg-electric-500/15"
          aria-label={`Settings for ${context.user.display_name}`}
        >
          {initials}
        </Link>
      </div>
    </header>
  );
}
