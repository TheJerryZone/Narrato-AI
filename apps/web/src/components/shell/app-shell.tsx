"use client";

import type { ReactNode } from "react";
import { useCallback, useState } from "react";
import { Sidebar } from "@/components/shell/sidebar";
import { TopBar } from "@/components/shell/top-bar";
import type { ReadyWorkspaceContext } from "@/lib/workspace-context";

export function AppShell({
  context,
  children,
}: {
  context: ReadyWorkspaceContext;
  children: ReactNode;
}) {
  const [menuOpen, setMenuOpen] = useState(false);
  const closeMenu = useCallback(() => setMenuOpen(false), []);
  const toggleMenu = useCallback(() => {
    setMenuOpen((open) => !open);
  }, []);

  return (
    <div className="min-h-screen">
      <Sidebar
        context={context}
        isOpen={menuOpen}
        onClose={closeMenu}
      />
      <div className="lg:pl-[264px]">
        <TopBar
          context={context}
          menuOpen={menuOpen}
          onMenuClick={toggleMenu}
        />
        <main>{children}</main>
      </div>
    </div>
  );
}
