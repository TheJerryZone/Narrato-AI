import { Activity } from "lucide-react";
import type { ActivityItem } from "@narrato/contracts";
import { EmptyState } from "@/components/ui/empty-state";
import { Surface } from "@/components/ui/surface";
import { activitySentence, formatRelativeTime } from "@/lib/format";

export function ActivityTimeline({ items }: { items: ActivityItem[] }) {
  return (
    <Surface title="Recent activity" className="h-full">
      {items.length ? (
        <ol className="space-y-5">
          {items.map((item, index) => (
            <li className="relative flex gap-3.5" key={item.id}>
              {index < items.length - 1 && (
                <span
                  className="absolute bottom-[-20px] left-[7px] top-5 w-px bg-white/[0.08]"
                  aria-hidden="true"
                />
              )}
              <span className="relative z-10 mt-1 grid size-4 shrink-0 place-items-center rounded-full border border-electric-300/20 bg-ink-850 text-electric-300">
                <span className="size-1.5 rounded-full bg-current" />
              </span>
              <div className="min-w-0">
                <p className="text-sm leading-6 text-silver-200">
                  <span className="font-medium text-silver-50">
                    {item.actor?.display_name ?? "A workspace member"}
                  </span>{" "}
                  {activitySentence(item)}
                </p>
                <p className="mt-1 text-xs text-silver-500">
                  {formatRelativeTime(item.created_at)}
                </p>
              </div>
            </li>
          ))}
        </ol>
      ) : (
        <EmptyState
          icon={<Activity size={20} aria-hidden="true" />}
          title="No activity recorded yet"
          description="Workspace events will appear here when work is created or updated."
        />
      )}
    </Surface>
  );
}
