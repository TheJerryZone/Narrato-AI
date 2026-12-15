import { ArrowLeft } from "lucide-react";
import Link from "next/link";
import { UniverseForm } from "@/components/universes/universe-form";

export default function NewUniversePage() {
  return (
    <div className="page-shell">
      <Link
        href="/universes"
        className="inline-flex items-center gap-2 text-xs font-medium text-silver-400 transition hover:text-silver-100"
      >
        <ArrowLeft size={14} aria-hidden="true" />
        My Universes
      </Link>
      <div className="mb-7 mt-6">
        <p className="text-[11px] font-semibold uppercase tracking-[0.16em] text-electric-300">
          New universe
        </p>
        <h1 className="display-heading mt-2 text-4xl text-silver-50">
          Start with a world
        </h1>
        <p className="mt-2 max-w-2xl text-sm leading-6 text-silver-400">
          Add a few foundations now. You can develop the details with your team over time.
        </p>
      </div>
      <section className="surface max-w-3xl rounded-[14px] p-5 sm:p-8">
        <UniverseForm />
      </section>
    </div>
  );
}
