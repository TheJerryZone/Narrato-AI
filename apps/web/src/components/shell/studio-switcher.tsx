"use client";

import { Check, ChevronsUpDown, Plus } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { AnimatePresence, motion } from "motion/react";
import { useEffect, useRef, useState, useTransition } from "react";
import { switchOrganizationAction } from "@/app/(workspace)/actions";
import { StudioMark } from "@/components/shell/studio-mark";
import { StudioTransition } from "@/components/shell/studio-transition";
import { organizationRoleLabel } from "@/lib/display-labels";
import { ORGANIZATION_TYPE_LABELS } from "@/lib/organization-options";
import type { AppOrganization } from "@/lib/workspace-context";

export function StudioSwitcher({
  organizations,
  current,
}: {
  organizations: AppOrganization[];
  current: AppOrganization;
}) {
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const [target, setTarget] = useState<AppOrganization | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [, startTransition] = useTransition();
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

  const select = (organization: AppOrganization) => {
    setOpen(false);
    if (organization.id === current.id) return;
    setError(null);
    setTarget(organization);
    startTransition(async () => {
      const result = await switchOrganizationAction(organization.id);
      if (!result.ok) {
        setError(result.error ?? "Couldn't switch studios.");
        setTarget(null);
        return;
      }
      router.push("/deck");
      router.refresh();
      setTimeout(() => setTarget(null), 450);
    });
  };

  return (
    <div ref={rootRef} className="relative">
      <button
        type="button"
        onClick={() => setOpen((value) => !value)}
        aria-haspopup="listbox"
        aria-expanded={open}
        className="flex max-w-[260px] items-center gap-3 rounded-xl py-1.5 pr-2 pl-1.5 text-left transition hover:bg-white/[0.04]"
      >
        <StudioMark organizationId={current.id} name={current.name} hasLogo={current.has_logo} />
        <span className="hidden min-w-0 sm:block">
          <span className="block truncate text-sm font-medium text-silver-50">{current.name}</span>
          <span className="block truncate text-[11px] text-silver-500">
            {organizationRoleLabel(current.role, current.role_name)}
          </span>
        </span>
        <ChevronsUpDown size={14} className="shrink-0 text-silver-500" aria-hidden="true" />
      </button>
      {error && (
        <p role="alert" className="absolute top-full left-0 mt-2 w-64 rounded-lg border border-danger/25 bg-ink-900 px-3 py-2 text-xs text-silver-50">
          {error}
        </p>
      )}
      <AnimatePresence>
        {open && (
          <motion.div
            initial={{ opacity: 0, y: -6, scale: 0.98 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: -6, scale: 0.98 }}
            transition={{ duration: 0.18 }}
            className="absolute top-full left-0 z-50 mt-2 w-[300px] origin-top-left rounded-2xl border border-white/10 bg-ink-900/95 p-2 shadow-[0_30px_80px_rgba(0,0,0,0.6)] backdrop-blur-xl"
          >
            <p className="px-3 pt-2 pb-2 font-mono text-[9px] tracking-[0.3em] text-silver-500 uppercase">Your studios</p>
            <ul role="listbox" aria-label="Switch studio">
              {organizations.map((organization) => (
                <li key={organization.id}>
                  <button
                    type="button"
                    role="option"
                    aria-selected={organization.id === current.id}
                    onClick={() => select(organization)}
                    className="flex w-full items-center gap-3 rounded-xl px-2.5 py-2 text-left transition hover:bg-white/[0.05]"
                  >
                    <StudioMark organizationId={organization.id} name={organization.name} hasLogo={organization.has_logo} size="sm" />
                    <span className="min-w-0 flex-1">
                      <span className="block truncate text-sm text-silver-50">{organization.name}</span>
                      <span className="block truncate text-[11px] text-silver-500">
                        {ORGANIZATION_TYPE_LABELS[organization.organization_type]} · {organizationRoleLabel(organization.role, organization.role_name)}
                      </span>
                    </span>
                    {organization.id === current.id && <Check size={15} className="text-electric-300" aria-hidden="true" />}
                  </button>
                </li>
              ))}
            </ul>
            <div className="mt-1 border-t border-white/[0.06] pt-1">
              <Link
                href="/organization/new"
                onClick={() => setOpen(false)}
                className="flex items-center gap-3 rounded-xl px-2.5 py-2.5 text-sm text-silver-200 transition hover:bg-white/[0.05]"
              >
                <span className="grid size-7 place-items-center rounded-lg border border-dashed border-white/20">
                  <Plus size={14} aria-hidden="true" />
                </span>
                Found a new studio
              </Link>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
      <StudioTransition organization={target} />
    </div>
  );
}
