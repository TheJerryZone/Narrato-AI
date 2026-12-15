"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { motion } from "motion/react";
import { BrandMark } from "@/components/shell/brand-mark";
import {
  isNavigationItemActive,
  navigationGroups,
  navigationItems,
} from "@/config/navigation";

export function SystemsRail() {
  const pathname = usePathname();

  return (
    <nav
      aria-label="Systems"
      className="systems-rail group/rail fixed inset-y-0 left-0 z-40 hidden w-[84px] flex-col border-r border-white/[0.06] bg-ink-950/85 backdrop-blur-xl transition-[width,box-shadow] duration-300 ease-out hover:w-[268px] hover:shadow-[30px_0_80px_rgba(0,0,0,0.55)] focus-within:w-[268px] lg:flex"
    >
      <Link href="/deck" className="flex h-[72px] shrink-0 items-center gap-3 px-[26px]" aria-label="Command Center">
        <BrandMark className="size-8" />
        <span className="rail-label text-[12px] font-semibold tracking-[0.42em] text-silver-50">
          NARRATO
        </span>
      </Link>
      <div className="flex-1 overflow-y-auto overflow-x-hidden px-[18px] pb-4 [scrollbar-width:none]">
        {[...navigationGroups, "Settings" as const].map((group) => (
          <div key={group} className="mt-4 first:mt-1">
            <p className="rail-label mb-1.5 px-3 font-mono text-[9px] tracking-[0.3em] text-silver-500 uppercase">
              {group}
            </p>
            {group !== "Command" && <span aria-hidden="true" className="rail-divider mx-3 mb-2 block h-px bg-white/[0.06]" />}
            <ul className="space-y-1">
              {navigationItems
                .filter((item) => item.group === group)
                .map((item) => {
                  const active = isNavigationItemActive(pathname, item.href);
                  const Icon = item.icon;
                  return (
                    <li key={item.id}>
                      <Link
                        href={item.href}
                        aria-current={active ? "page" : undefined}
                        data-environment={item.environment}
                        className="relative flex h-12 items-center gap-4 rounded-xl px-[14px] text-silver-400 transition-colors hover:bg-white/[0.04] hover:text-silver-50 aria-[current=page]:text-silver-50"
                      >
                        {active && (
                          <motion.span
                            layoutId="rail-active"
                            className="rail-active absolute inset-0 rounded-xl"
                            transition={{ type: "spring", stiffness: 420, damping: 38 }}
                          />
                        )}
                        <Icon size={19} strokeWidth={1.6} className="relative shrink-0" aria-hidden="true" />
                        <span className="rail-label relative flex min-w-0 flex-1 items-center justify-between gap-2 text-sm">
                          <span className="truncate">{item.label}</span>
                          {item.status === "in_development" && (
                            <span className="shrink-0 font-mono text-[9px] tracking-[0.14em] text-silver-500 uppercase" aria-label="In development">
                              Soon
                            </span>
                          )}
                        </span>
                      </Link>
                    </li>
                  );
                })}
            </ul>
          </div>
        ))}
      </div>
    </nav>
  );
}
