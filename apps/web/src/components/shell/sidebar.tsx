"use client";

import clsx from "clsx";
import { motion } from "motion/react";
import { usePathname } from "next/navigation";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import type { ReadyWorkspaceContext } from "@/lib/workspace-context";
import {
  isNavigationItemActive,
  navigationGroups,
  navigationItems,
} from "@/config/navigation";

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
  const previousPath = useRef(pathname);
  const [isDesktop, setIsDesktop] = useState(false);

  useEffect(() => {
    const media = window.matchMedia("(min-width: 1024px)");
    const update = () => setIsDesktop(media.matches);
    update();
    media.addEventListener("change", update);
    return () => media.removeEventListener("change", update);
  }, []);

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
    sidebarRef.current?.querySelector<HTMLElement>("a[href]")?.focus();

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
        <Link
          href="/"
          className="mb-9 flex h-12 items-center gap-3 px-2"
          aria-label="Narrato home"
          onClick={() => !isDesktop && onClose()}
        >
          <svg
            className="size-8 text-electric-300"
            viewBox="0 0 40 40"
            fill="none"
            aria-hidden="true"
          >
            <path
              d="M8 25.5C8 16.4 14.7 9 23 9c4.4 0 7.8 2 9.5 5.5M32 14.5C32 23.6 25.3 31 17 31c-4.4 0-7.8-2-9.5-5.5"
              stroke="currentColor"
              strokeWidth="2.4"
              strokeLinecap="round"
            />
            <path
              d="M14 26V15l12 11V15"
              stroke="currentColor"
              strokeWidth="2.4"
              strokeLinecap="round"
              strokeLinejoin="round"
            />
          </svg>
          <span className="text-[13px] font-semibold tracking-[0.24em] text-silver-50">
            NARRATO
          </span>
        </Link>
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
                    <NavigationLink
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
              <NavigationLink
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
            <p className="mt-3 text-[10px] uppercase tracking-[0.12em] text-silver-500">
              {context.role}
            </p>
          </div>
        </div>
      </aside>
    </>
  );
}

function NavigationLink({
  item,
  active,
  onNavigate,
}: {
  item: (typeof navigationItems)[number];
  active: boolean;
  onNavigate: () => void;
}) {
  const Icon = item.icon;

  return (
    <li>
      <Link
        href={item.href}
        className={clsx(
          "relative flex min-h-10 items-center gap-3 overflow-hidden rounded-xl px-3 text-[13px] transition-colors",
          active
            ? "text-silver-50"
            : "text-silver-400 hover:bg-white/[0.04] hover:text-silver-200",
        )}
        aria-current={active ? "page" : undefined}
        title={item.status === "in_development" ? "In development" : undefined}
        onClick={onNavigate}
      >
        {active && (
          <motion.span
            className="absolute inset-0 rounded-xl border border-electric-300/10 bg-electric-500/[0.1]"
            layoutId="nav-highlight"
            transition={{ duration: 0.2, ease: "easeOut" }}
            aria-hidden="true"
          />
        )}
        <Icon className="relative z-10 shrink-0" size={16} aria-hidden="true" />
        <span className="relative z-10 flex-1">{item.label}</span>
        {item.status === "in_development" && (
          <span
            className="relative z-10 text-[10px] text-silver-500"
            aria-label="In development"
            title="In development"
          >
            Soon
          </span>
        )}
      </Link>
    </li>
  );
}
