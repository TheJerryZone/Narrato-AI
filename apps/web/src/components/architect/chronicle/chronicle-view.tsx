"use client";

import { Calendar, Clock, Plus } from "lucide-react";
import { useState } from "react";
import {
  architectFetch,
  type TimelineResponse,
} from "@/components/architect/architect-client";

export function ChronicleView({
  universeId,
  timeline,
  editable,
  onSelectEntity,
  onRefresh,
}: {
  universeId: string;
  timeline: TimelineResponse;
  editable: boolean;
  onSelectEntity: (entityId: string) => void;
  onRefresh: () => Promise<void>;
}) {
  const [selectedPeriodId, setSelectedPeriodId] = useState<string>("");
  const [mode, setMode] = useState<"event" | "period">("event");
  const [name, setName] = useState("");
  const [summary, setSummary] = useState("");
  const [sortKey, setSortKey] = useState("0");
  const [endSortKey, setEndSortKey] = useState("");
  const [displayDate, setDisplayDate] = useState("");
  const [parentId, setParentId] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const visibleEvents = selectedPeriodId
    ? timeline.events.filter((ev) => ev.parent_id === selectedPeriodId)
    : timeline.events;

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!name.trim()) return;
    setBusy(true);
    setError(null);
    try {
      await architectFetch(`universes/${universeId}/entities`, {
        method: "POST",
        body: JSON.stringify({
          entity_type: mode === "period" ? "historical_period" : "historical_event",
          name: name.trim(),
          summary: summary.trim() || null,
          parent_id: parentId || null,
          sort_key: Number(sortKey) || 0,
          end_sort_key:
            mode === "period" && endSortKey.trim() !== ""
              ? Number(endSortKey)
              : null,
          display_date: displayDate.trim() || null,
        }),
      });
      setName("");
      setSummary("");
      setDisplayDate("");
      await onRefresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not record entry");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="grid gap-6 lg:grid-cols-[1fr_340px]">
      <div className="flex flex-col gap-5">
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-white/[0.07] bg-ink-900/50 px-4 py-3">
          <div className="flex items-center gap-2.5 text-xs text-silver-300">
            <Calendar size={14} className="text-violet-300" />
            <span className="font-medium text-silver-100">
              {timeline.calendar.calendar_name}
            </span>
            <span className="text-silver-500">·</span>
            <span className="text-silver-400">
              unit: {timeline.calendar.time_unit_label}
              {timeline.calendar.epoch_label ? ` (${timeline.calendar.epoch_label})` : ""}
            </span>
          </div>
          <div className="flex flex-wrap gap-1.5">
            <button
              type="button"
              onClick={() => setSelectedPeriodId("")}
              className={`rounded-full px-3 py-1 text-[11px] transition ${
                selectedPeriodId === ""
                  ? "bg-violet-400/20 text-violet-100"
                  : "bg-white/[0.04] text-silver-400 hover:text-silver-100"
              }`}
            >
              All periods ({timeline.events.length})
            </button>
            {timeline.periods.map((period) => (
              <button
                key={period.id}
                type="button"
                onClick={() => setSelectedPeriodId(period.id)}
                className={`rounded-full px-3 py-1 text-[11px] transition ${
                  selectedPeriodId === period.id
                    ? "bg-violet-400/20 text-violet-100"
                    : "bg-white/[0.04] text-silver-400 hover:text-silver-100"
                }`}
              >
                {period.name}
              </button>
            ))}
          </div>
        </div>

        {visibleEvents.length === 0 ? (
          <div className="rounded-[26px] border border-white/[0.07] bg-ink-900/40 p-10 text-center">
            <Clock size={24} className="mx-auto text-violet-300" />
            <p className="mt-3 font-display text-xl text-silver-100">
              The Chronicle is unwritten
            </p>
            <p className="mt-1 text-xs text-silver-400">
              Record historical periods and turning points ordered by your universe&apos;s own calendar.
            </p>
          </div>
        ) : (
          <ol className="relative ml-3 space-y-4 border-l border-violet-400/25 pl-6">
            {visibleEvents.map((ev) => (
              <li key={ev.id} className="relative">
                <span className="absolute top-3 -left-[31px] size-2.5 rounded-full border border-violet-300 bg-ink-950" />
                <button
                  type="button"
                  onClick={() => onSelectEntity(ev.id)}
                  className="w-full rounded-2xl border border-white/[0.07] bg-ink-900/60 p-4 text-left transition hover:border-violet-400/40 hover:bg-ink-900"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-mono text-[11px] text-violet-300">
                      {ev.display_date || `${ev.sort_key ?? 0} ${timeline.calendar.time_unit_label}`}
                    </span>
                    <span className="rounded-full border border-white/10 px-2 py-0.5 font-mono text-[10px] uppercase text-silver-400">
                      {ev.canon_status}
                    </span>
                  </div>
                  <h4 className="mt-1 font-display text-lg text-silver-50">{ev.name}</h4>
                  {ev.summary && (
                    <p className="mt-1 text-xs text-silver-400">{ev.summary}</p>
                  )}
                </button>
              </li>
            ))}
          </ol>
        )}
      </div>

      {editable && (
        <form
          onSubmit={handleCreate}
          className="h-fit rounded-[26px] border border-white/[0.07] bg-ink-900/60 p-5"
        >
          <p className="font-mono text-[10px] tracking-[0.2em] text-violet-300 uppercase">
            Record in Chronicle
          </p>
          <div className="mt-3 grid grid-cols-2 gap-1 rounded-xl bg-ink-950 p-1">
            <button
              type="button"
              onClick={() => setMode("event")}
              className={`rounded-lg py-1.5 text-xs ${
                mode === "event" ? "bg-violet-500/25 text-silver-50" : "text-silver-400"
              }`}
            >
              Event
            </button>
            <button
              type="button"
              onClick={() => setMode("period")}
              className={`rounded-lg py-1.5 text-xs ${
                mode === "period" ? "bg-violet-500/25 text-silver-50" : "text-silver-400"
              }`}
            >
              Period / Era
            </button>
          </div>
          {error && (
            <p className="mt-3 rounded-lg bg-rose-500/15 px-3 py-2 text-xs text-rose-200">
              {error}
            </p>
          )}
          <div className="mt-3 space-y-3">
            <input
              required
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder={mode === "period" ? "Era title (e.g. Age of Ash)" : "Event title"}
              className="w-full rounded-xl border border-white/10 bg-ink-950 px-3 py-2 text-xs text-silver-100"
            />
            <div className="grid grid-cols-2 gap-2">
              <input
                type="number"
                step="any"
                required
                value={sortKey}
                onChange={(e) => setSortKey(e.target.value)}
                placeholder="Order number"
                className="rounded-xl border border-white/10 bg-ink-950 px-3 py-2 text-xs text-silver-100"
              />
              <input
                value={displayDate}
                onChange={(e) => setDisplayDate(e.target.value)}
                placeholder="Fictional date"
                className="rounded-xl border border-white/10 bg-ink-950 px-3 py-2 text-xs text-silver-100"
              />
            </div>
            {mode === "period" && (
              <input
                type="number"
                step="any"
                value={endSortKey}
                onChange={(e) => setEndSortKey(e.target.value)}
                placeholder="End order number (optional)"
                className="w-full rounded-xl border border-white/10 bg-ink-950 px-3 py-2 text-xs text-silver-100"
              />
            )}
            {timeline.periods.length > 0 && (
              <select
                value={parentId}
                onChange={(e) => setParentId(e.target.value)}
                className="w-full rounded-xl border border-white/10 bg-ink-950 px-3 py-2 text-xs text-silver-100"
              >
                <option value="">No parent period</option>
                {timeline.periods.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name}
                  </option>
                ))}
              </select>
            )}
            <textarea
              rows={3}
              value={summary}
              onChange={(e) => setSummary(e.target.value)}
              placeholder="What happened, causes, consequences..."
              className="w-full rounded-xl border border-white/10 bg-ink-950 px-3 py-2 text-xs text-silver-100"
            />
            <button
              type="submit"
              disabled={busy}
              className="inline-flex w-full items-center justify-center gap-1.5 rounded-xl bg-violet-400 px-4 py-2 text-xs font-medium text-ink-950 transition hover:bg-violet-300 disabled:opacity-50"
            >
              <Plus size={14} /> Add to Chronicle
            </button>
          </div>
        </form>
      )}
    </div>
  );
}
