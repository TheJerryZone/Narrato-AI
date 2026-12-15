import Link from "next/link";
import { navigationItems } from "@/config/navigation";

export function SystemsStrip() {
  const systems = navigationItems.filter((item) => item.status === "in_development");
  return (
    <section aria-labelledby="systems-title">
      <div className="flex items-baseline justify-between">
        <h2 id="systems-title" className="font-mono text-[10px] tracking-[0.34em] text-silver-400 uppercase">
          Studio systems · coming online
        </h2>
      </div>
      <ul className="mt-4 grid grid-cols-2 gap-2 sm:grid-cols-4 xl:grid-cols-8">
        {systems.map((item) => {
          const Icon = item.icon;
          return (
            <li key={item.id}>
              <Link
                href={item.href}
                data-environment={item.environment}
                className="group flex h-full flex-col gap-3 rounded-2xl border border-white/[0.06] bg-white/[0.02] p-4 transition hover:border-[color:var(--env)]/40 hover:bg-white/[0.04]"
              >
                <Icon size={17} strokeWidth={1.6} className="text-[color:var(--env)]" aria-hidden="true" />
                <span className="text-[13px] leading-5 text-silver-200 group-hover:text-silver-50">{item.label}</span>
                <span className="mt-auto font-mono text-[9px] tracking-[0.16em] text-silver-500 uppercase">In development</span>
              </Link>
            </li>
          );
        })}
      </ul>
    </section>
  );
}
