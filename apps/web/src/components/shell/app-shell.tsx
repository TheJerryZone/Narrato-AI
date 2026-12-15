"use client";

import type { ReactNode } from "react";
import { useCallback, useEffect, useState } from "react";
import { usePathname } from "next/navigation";
import { ContextBar } from "@/components/shell/context-bar";
import { ControlDeck } from "@/components/shell/control-deck";
import { MobileDock } from "@/components/shell/mobile-dock";
import { SystemsRail } from "@/components/shell/systems-rail";
import { getCurrentEnvironment } from "@/config/navigation";
import type { ReadyWorkspaceContext } from "@/lib/workspace-context";

export function AppShell({
  context,
  children,
}: {
  context: ReadyWorkspaceContext;
  children: ReactNode;
}) {
  const pathname = usePathname();
  const environment = getCurrentEnvironment(pathname);
  const [deckOpen, setDeckOpen] = useState(false);
  const openDeck = useCallback(() => setDeckOpen(true), []);
  const closeDeck = useCallback(() => setDeckOpen(false), []);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        setDeckOpen((open) => !open);
      }
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, []);

  return (
    <div data-environment={environment} className="environment-root relative min-h-svh">
      <div aria-hidden="true" className="environment-ambient pointer-events-none fixed inset-0 -z-10" />
      <SystemsRail />
      <div className="pb-28 lg:pb-0 lg:pl-[84px]">
        <ContextBar context={context} onOpenDeck={openDeck} />
        <main className="relative z-0 isolate">{children}</main>
      </div>
      <MobileDock onOpenDeck={openDeck} />
      <ControlDeck open={deckOpen} onClose={closeDeck} />
    </div>
  );
}
