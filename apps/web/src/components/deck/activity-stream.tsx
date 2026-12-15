import type { components } from "@narrato/contracts";
import { activitySentence, formatRelativeTime } from "@/lib/format";

type ActivityItem = components["schemas"]["ActivityItem"];

export function ActivityStream({ items }: { items: ActivityItem[] }) {
  return (
    <section aria-labelledby="activity-title" className="deck-panel min-w-0 rounded-[28px] p-6">
      <p className="font-mono text-[10px] tracking-[0.34em] text-violet-400 uppercase">Creative activity stream</p>
      <h2 id="activity-title" className="mt-2 text-lg font-medium text-silver-50">What changed in the studio</h2>
      {items.length === 0 ? (
        <p className="mt-6 text-sm leading-6 text-silver-500">
          The stream is quiet. Founding universes, inviting collaborators and changing roles are recorded here as they happen.
        </p>
      ) : (
        <ol className="relative mt-6 space-y-5 before:absolute before:top-1 before:bottom-1 before:left-[5px] before:w-px before:bg-gradient-to-b before:from-violet-400/50 before:to-transparent">
          {items.map((item) => (
            <li key={item.id} className="relative min-w-0 pl-7">
              <span aria-hidden="true" className="absolute top-1.5 left-0 size-[11px] rounded-full border border-violet-400/60 bg-ink-950" />
              <p className="min-w-0 text-sm leading-6 text-silver-200 [overflow-wrap:anywhere]">
                <span className="font-medium text-silver-50">{item.actor?.display_name ?? "Someone"}</span>{" "}
                {activitySentence(item)}
              </p>
              <time dateTime={item.created_at} className="text-xs text-silver-500">
                {formatRelativeTime(item.created_at)}
              </time>
            </li>
          ))}
        </ol>
      )}
    </section>
  );
}
