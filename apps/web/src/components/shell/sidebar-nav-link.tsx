import clsx from "clsx";
import { motion } from "motion/react";
import Link from "next/link";
import type { navigationItems } from "@/config/navigation";

export function SidebarNavLink({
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
