"use client";

import clsx from "clsx";
import { X } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useRef, useSyncExternalStore } from "react";
import type { ReadyWorkspaceContext } from "@/lib/workspace-context";
import { organizationRoleLabel } from "@/lib/display-labels";
import {
  isNavigationItemActive,
  navigationGroups,
  navigationItems,
} from "@/config/navigation";
import { BrandMark } from "@/components/shell/brand-mark";
import { SidebarNavLink } from "@/components/shell/sidebar-nav-link";

const DESKTOP_MEDIA_QUERY = "(min-width: 1024px)";

function subscribeToDesktop(onChange: () => void) {
  const mediaQuery = window.matchMedia(DESKTOP_MEDIA_QUERY);
  mediaQuery.addEventListener("change", onChange);
  return () => mediaQuery.removeEventListener("change", onChange);
}

function getDesktopSnapshot() {
  return window.matchMedia(DESKTOP_MEDIA_QUERY).matches;
}

function getDesktopServerSnapshot() {
  return true;
}

export function Sidebar({
  context,
  isOpen,
  onClose,
}: {
  context: ReadyWorkspaceContext;
  isOpen: boolean;
  onClose: () => void;
}) {
  const pathname = usePathname();
  const sidebarRef = useRef<HTMLElement>(null);
  const closeButtonRef = useRef<HTMLButtonElement>(null);
  const previousPath = useRef(pathname);
  const isDesktop = useSyncExternalStore(
    subscribeToDesktop,
    getDesktopSnapshot,
    getDesktopServerSnapshot,
  );

  useEffect(() => {
    if (previousPath.current !== pathname) {
      previousPath.current = pathname;
      if (!isDesktop) onClose();
    }
  }, [isDesktop, onClose, pathname]);

  useEffect(() => {
    if (!isOpen || isDesktop) return;

    const previousFocus = document.activeElement as HTMLElement | null;
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    closeButtonRef.current?.focus();

    function handleKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") {
        onClose();
        return;
      }
      if (event.key !== "Tab") return;
      const focusable = sidebarRef.current?.querySelectorAll<HTMLElement>(
        'a[href], button:not([disabled])',
      );
      if (!focusable?.length) return;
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

    document.addEventListener("keydown", handleKeyDown);
    return () => {
      document.body.style.overflow = previousOverflow;
      document.removeEventListener("keydown", handleKeyDown);
      previousFocus?.focus();
    };
  }, [isDesktop, isOpen, onClose]);

  const settingsItem = navigationItems.find((item) => item.group === "Settings");

  return (
    <>
      {isOpen && !isDesktop && (
        <button
          type="button"
          className="fixed inset-0 z-40 bg-black/65 backdrop-blur-[2px] lg:hidden"
          aria-label="Close navigation"
          onClick={onClose}
        />
      )}
      <aside
        ref={sidebarRef}
        className={clsx(
          "fixed inset-y-0 left-0 z-50 flex w-[288px] flex-col border-r border-white/[0.06] bg-ink-950 px-4 py-5 transition-transform duration-200 lg:w-[264px] lg:translate-x-0",
          isOpen ? "translate-x-0" : "-translate-x-full",
        )}
        role={!isDesktop && isOpen ? "dialog" : "complementary"}
        aria-label="Workspace navigation"
        aria-modal={!isDesktop && isOpen ? true : undefined}
        aria-hidden={!isDesktop && !isOpen}
        inert={!isDesktop && !isOpen}
      >
        <div className="mb-9 flex items-center justify-between">
          <Link
            href="/"
            className="flex h-12 items-center gap-3 px-2"
            aria-label="Narrato home"
            onClick={() => !isDesktop && onClose()}
          >
            <BrandMark />
            <span className="text-[13px] font-semibold tracking-[0.24em] text-silver-50">
              NARRATO
            </span>
          </Link>
          <button
            ref={closeButtonRef}
            type="button"
            className="grid size-9 place-items-center rounded-lg border border-white/[0.08] text-silver-300 transition hover:bg-white/[0.05] hover:text-silver-50 lg:hidden"
            aria-label="Close navigation"
            onClick={onClose}
          >
            <X size={17} aria-hidden="true" />
          </button>
        </div>
        <nav className="flex-1 space-y-7 overflow-y-auto" aria-label="Main">
          {navigationGroups.map((group) => (
            <div key={group}>
              <p className="mb-2 px-3 text-[10px] font-semibold uppercase tracking-[0.17em] text-silver-500">
                {group}
              </p>
              <ul className="space-y-1">
                {navigationItems
                  .filter((item) => item.group === group)
                  .map((item) => (
                    <SidebarNavLink
                      key={item.id}
                      item={item}
                      active={isNavigationItemActive(pathname, item.href)}
                      onNavigate={() => !isDesktop && onClose()}
                    />
                  ))}
              </ul>
            </div>
          ))}
        </nav>
        <div className="mt-4 border-t border-white/[0.06] pt-4">
          {settingsItem && (
            <ul>
              <SidebarNavLink
                item={settingsItem}
                active={isNavigationItemActive(pathname, settingsItem.href)}
                onNavigate={() => !isDesktop && onClose()}
              />
            </ul>
          )}
          <div className="mt-5 rounded-xl border border-white/[0.06] bg-white/[0.025] p-3.5">
            <p className="truncate text-xs font-medium text-silver-200">
              {context.organization.name}
            </p>
            <p className="mt-1 truncate text-xs text-silver-400">
              {context.workspace.name}
            </p>
            <p className="mt-3 text-[10px] tracking-[0.12em] text-silver-500">
              {organizationRoleLabel(context.role)}
            </p>
          </div>
        </div>
      </aside>
    </>
  );
}
