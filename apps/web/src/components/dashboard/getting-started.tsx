import { ArrowRight, Check, Circle, Clock3 } from "lucide-react";
import Link from "next/link";
import { deriveGettingStarted } from "@/lib/getting-started";
import { Surface } from "@/components/ui/surface";

export function GettingStarted({ universeTotal }: { universeTotal: number }) {
  const items = deriveGettingStarted(universeTotal);

  return (
    <Surface title="Getting started">
      <ol className="space-y-4">
        {items.map((item) => (
          <li key={item.label} className="flex items-start gap-3">
            <span className="mt-0.5 text-silver-500" aria-hidden="true">
              {item.status === "complete" ? (
                <Check size={16} className="text-success" />
              ) : item.status === "later" ? (
                <Clock3 size={15} />
              ) : (
                <Circle size={15} />
              )}
            </span>
            <div className="min-w-0 flex-1">
              {item.href ? (
                <Link
                  className="text-sm font-medium text-silver-200 hover:text-electric-300"
                  href={item.href}
                >
                  {item.label}
                  {item.status === "informational" && (
                    <ArrowRight
                      className="ml-1 inline-block text-silver-500"
                      size={13}
                      aria-hidden="true"
                    />
                  )}
                </Link>
              ) : (
                <p className="text-sm text-silver-400">{item.label}</p>
              )}
              {item.phase && (
                <p className="mt-1 text-[11px] text-silver-500">{item.phase}</p>
              )}
            </div>
          </li>
        ))}
      </ol>
    </Surface>
  );
}
