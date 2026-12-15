"use client";

import { Command } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { BrandMark } from "@/components/shell/brand-mark";
import { StudioSwitcher } from "@/components/shell/studio-switcher";
import { UserMenu } from "@/components/shell/user-menu";
import {
  ENVIRONMENT_LABELS,
  getCurrentEnvironment,
  getCurrentNavigationLabel,
} from "@/config/navigation";
import type { ReadyWorkspaceContext } from "@/lib/workspace-context";

export function ContextBar({
  context,
  onOpenDeck,
}: {
  context: ReadyWorkspaceContext;
  onOpenDeck: () => void;
}) {
  const pathname = usePathname();
  const environment = getCurrentEnvironment(pathname);
  const label = getCurrentNavigationLabel(pathname);

  return (
    <header className="sticky top-0 z-30 flex h-[72px] items-center justify-between gap-3 border-b border-white/[0.05] bg-ink-950/70 px-4 backdrop-blur-xl sm:px-6 lg:px-10">
      <div className="flex min-w-0 items-center gap-2 sm:gap-4">
        <Link href="/deck" className="lg:hidden" aria-label="Command Center">
          <BrandMark className="size-7" />
        </Link>
        <StudioSwitcher organizations={context.organizations} current={context.organization} />
        <span aria-hidden="true" className="hidden h-6 w-px bg-white/10 md:block" />
        <div className="hidden min-w-0 md:block">
          <p className="font-mono text-[9px] tracking-[0.3em] text-[color:var(--env)] uppercase transition-colors duration-500">
            {ENVIRONMENT_LABELS[environment]}
          </p>
          <p className="truncate text-sm text-silver-50">{label}</p>
        </div>
      </div>
      <div className="flex items-center gap-2 sm:gap-3">
        {context.authMode === "development" && (
          <span className="hidden rounded-full border border-amber-400/30 px-3 py-1 text-[11px] text-amber-300 sm:inline">
            Development identity
          </span>
        )}
        <button
          type="button"
          onClick={onOpenDeck}
          className="hidden h-10 items-center gap-3 rounded-full border border-white/10 pr-2 pl-4 text-sm text-silver-200 transition hover:border-electric-300/40 hover:text-silver-50 lg:flex"
        >
          Systems
          <kbd className="flex items-center gap-0.5 rounded-full border border-white/10 bg-white/[0.04] px-2 py-0.5 font-mono text-[10px] text-silver-400">
            <Command size={10} aria-hidden="true" />K
          </kbd>
        </button>
        <UserMenu user={context.user} />
      </div>
    </header>
  );
}
