"use client";

import { Check, CheckCheck, Send, Sparkles, X } from "lucide-react";
import { useState } from "react";
import { createPortal } from "react-dom";
import {
  architectFetch,
  type AIStatusResponse,
  type AskResponse,
  type GenerationResponse,
  type SuggestionRead,
} from "@/components/architect/architect-client";

const GENERATION_KINDS = [
  { value: "world", label: "Full World Seed", desc: "Worlds, continents, civilizations, and rules" },
  { value: "geography", label: "Geography", desc: "Continents, regions, cities, landmarks" },
  { value: "civilizations", label: "Civilizations", desc: "Polities, cultures, languages, treaties" },
  { value: "history", label: "History & Timeline", desc: "Eras and chronological turning points" },
  { value: "rules", label: "World Rules & Magic", desc: "Laws, magic systems, tech limits" },
  { value: "environment", label: "Environment", desc: "Species, ecosystems, resources, phenomena" },
  { value: "relationships", label: "Relationships", desc: "Connect existing entities meaningfully" },
  { value: "consistency", label: "Consistency Check", desc: "Spot gaps and propose clarifications" },
] as const;

export function IntelligencePanel({
  open,
  onClose,
  universeId,
  aiStatus,
  suggestions,
  canCreate,
  canApprove,
  onSelectEntity,
  onRefresh,
}: {
  open: boolean;
  onClose: () => void;
  universeId: string;
  aiStatus: AIStatusResponse;
  suggestions: SuggestionRead[];
  canCreate: boolean;
  canApprove: boolean;
  onSelectEntity: (entityId: string) => void;
  onRefresh: () => Promise<void>;
}) {
  const [tab, setTab] = useState<"ask" | "generate" | "queue">("ask");
  const [question, setQuestion] = useState("");
  const [askHistory, setAskHistory] = useState<Array<{ q: string; res: AskResponse }>>([]);
  const [genKind, setGenKind] = useState<string>("world");
  const [instruction, setInstruction] = useState("");
  const [count, setCount] = useState(5);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (!open) return null;

  const pending = suggestions.filter((s) => s.status === "pending");

  const handleAsk = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!question.trim()) return;
    setBusy(true);
    setError(null);
    try {
      const q = question.trim();
      const res = await architectFetch<AskResponse>(
        `universes/${universeId}/intelligence/ask`,
        { method: "POST", body: JSON.stringify({ question: q }) },
      );
      setAskHistory((prev) => [{ q, res }, ...prev]);
      setQuestion("");
      if (res.suggestions.length > 0) await onRefresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not reach Universe Intelligence");
    } finally {
      setBusy(false);
    }
  };

  const handleGenerate = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await architectFetch<GenerationResponse>(
        `universes/${universeId}/ai/generations`,
        {
          method: "POST",
          body: JSON.stringify({
            kind: genKind,
            instruction: instruction.trim() || null,
            count,
          }),
        },
      );
      setInstruction("");
      await onRefresh();
      setTab("queue");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Generation failed");
    } finally {
      setBusy(false);
    }
  };

  const handleApprove = async (sid: string, canon: "draft" | "canon") => {
    setBusy(true);
    setError(null);
    try {
      await architectFetch(
        `universes/${universeId}/ai/suggestions/${sid}/approve`,
        { method: "POST", body: JSON.stringify({ canon_status: canon }) },
      );
      await onRefresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Approval failed");
    } finally {
      setBusy(false);
    }
  };

  const handleApproveAll = async () => {
    if (pending.length === 0) return;
    setBusy(true);
    setError(null);
    try {
      await architectFetch(`universes/${universeId}/ai/suggestions/approve-batch`, {
        method: "POST",
        body: JSON.stringify({
          suggestion_ids: pending.map((s) => s.id),
          canon_status: "canon",
        }),
      });
      await onRefresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Batch approval failed");
    } finally {
      setBusy(false);
    }
  };

  const handleReject = async (sid: string) => {
    setBusy(true);
    setError(null);
    try {
      await architectFetch(
        `universes/${universeId}/ai/suggestions/${sid}/reject`,
        { method: "POST", body: JSON.stringify({}) },
      );
      await onRefresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Reject failed");
    } finally {
      setBusy(false);
    }
  };

  const drawer = (
    <div
      className="fixed inset-0 z-[70] flex justify-end bg-black/60 backdrop-blur-sm"
      role="dialog"
      aria-label="Universe Intelligence"
    >
      <div className="flex h-full w-full max-w-lg flex-col border-l border-white/10 bg-[#070b18] shadow-2xl">
        <div className="flex items-center justify-between border-b border-white/[0.08] px-5 py-4">
          <div>
            <p className="flex items-center gap-1.5 font-mono text-[10px] tracking-[0.2em] text-electric-300 uppercase">
              <Sparkles size={12} /> Universe Intelligence
            </p>
            <p className="mt-0.5 text-[11px] text-silver-400">
              {aiStatus.available
                ? `Connected: ${aiStatus.provider} (${aiStatus.model})`
                : "AI provider not configured — proposals unavailable"}
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close Universe Intelligence"
            className="grid size-8 place-items-center rounded-xl text-silver-400 hover:bg-white/[0.06] hover:text-silver-100"
          >
            <X size={16} />
          </button>
        </div>

        <div className="grid grid-cols-3 gap-1 border-b border-white/[0.08] bg-ink-950/60 p-2">
          {[
            { id: "ask", label: "Ask" },
            { id: "generate", label: "Generate" },
            { id: "queue", label: `Queue (${pending.length})` },
          ].map((item) => (
            <button
              key={item.id}
              type="button"
              onClick={() => setTab(item.id as typeof tab)}
              className={`rounded-xl py-1.5 text-xs font-medium transition ${
                tab === item.id
                  ? "bg-electric-500/20 text-silver-50"
                  : "text-silver-400 hover:text-silver-100"
              }`}
            >
              {item.label}
            </button>
          ))}
        </div>

        {error && (
          <div className="mx-5 mt-3 rounded-xl border border-rose-400/30 bg-rose-500/10 px-3.5 py-2 text-xs text-rose-200">
            {error}
          </div>
        )}

        <div className="flex-1 overflow-y-auto p-5">
          {!aiStatus.available && tab !== "queue" ? (
            <div className="rounded-2xl border border-white/10 bg-ink-900/50 p-5 text-xs text-silver-400">
              AI generation requires configuring a provider (for example{" "}
              <code className="text-silver-200">AI_DEFAULT_PROVIDER=gemini</code> and{" "}
              <code className="text-silver-200">GEMINI_API_KEY</code>) on the API service.
              All manual worldbuilding tools remain fully operational.
            </div>
          ) : tab === "ask" ? (
            <div className="space-y-4">
              <form onSubmit={handleAsk} className="space-y-2.5">
                <textarea
                  rows={3}
                  disabled={!canCreate || busy}
                  value={question}
                  onChange={(e) => setQuestion(e.target.value)}
                  placeholder="Ask about your universe: Which regions lack history? What happens if two empires go to war?"
                  className="w-full rounded-xl border border-white/10 bg-ink-950 p-3 text-xs text-silver-100 placeholder:text-silver-500"
                />
                <button
                  type="submit"
                  disabled={!canCreate || busy || !question.trim()}
                  className="inline-flex items-center gap-1.5 rounded-xl bg-electric-500 px-4 py-2 text-xs font-medium text-ink-950 disabled:opacity-50"
                >
                  <Send size={13} /> {busy ? "Thinking..." : "Ask Universe Intelligence"}
                </button>
              </form>

              <div className="space-y-3">
                {askHistory.map((item, idx) => (
                  <div
                    key={idx}
                    className="rounded-2xl border border-white/[0.07] bg-ink-900/60 p-4 text-xs"
                  >
                    <p className="font-medium text-silver-200">{item.q}</p>
                    <p className="mt-2 whitespace-pre-wrap leading-relaxed text-silver-300">
                      {item.res.answer}
                    </p>
                    {item.res.references.length > 0 && (
                      <div className="mt-3 flex flex-wrap gap-1.5 border-t border-white/[0.06] pt-2.5">
                        {item.res.references.map((ref) => (
                          <button
                            key={ref.entity_id}
                            type="button"
                            onClick={() => {
                              onSelectEntity(ref.entity_id);
                              onClose();
                            }}
                            className="rounded-full border border-electric-400/30 bg-electric-500/10 px-2.5 py-0.5 text-[11px] text-electric-200 hover:bg-electric-500/20"
                          >
                            {ref.name}
                          </button>
                        ))}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            </div>
          ) : tab === "generate" ? (
            <form onSubmit={handleGenerate} className="space-y-4">
              <p className="text-xs text-silver-400">
                Every generated entity and relationship lands in the Review Queue first — nothing modifies your official canon until you approve it.
              </p>
              <div className="grid grid-cols-2 gap-2">
                {GENERATION_KINDS.map((k) => (
                  <button
                    key={k.value}
                    type="button"
                    onClick={() => setGenKind(k.value)}
                    className={`rounded-xl border p-2.5 text-left transition ${
                      genKind === k.value
                        ? "border-electric-400/60 bg-electric-500/15"
                        : "border-white/[0.07] bg-ink-900/40 hover:border-white/15"
                    }`}
                  >
                    <p className="text-xs font-medium text-silver-100">{k.label}</p>
                    <p className="mt-0.5 text-[10px] text-silver-400">{k.desc}</p>
                  </button>
                ))}
              </div>
              <textarea
                rows={3}
                value={instruction}
                onChange={(e) => setInstruction(e.target.value)}
                placeholder="Creative direction (optional): tone, constraints, specific region or theme..."
                className="w-full rounded-xl border border-white/10 bg-ink-950 p-3 text-xs text-silver-100"
              />
              <div className="flex items-center justify-between">
                <label className="flex items-center gap-2 text-xs text-silver-300">
                  Target items:
                  <input
                    type="number"
                    min={1}
                    max={12}
                    value={count}
                    onChange={(e) => setCount(Number(e.target.value) || 4)}
                    className="w-16 rounded-lg border border-white/10 bg-ink-950 px-2 py-1 text-xs text-silver-100"
                  />
                </label>
                <button
                  type="submit"
                  disabled={!canCreate || busy}
                  className="inline-flex items-center gap-1.5 rounded-xl bg-electric-500 px-4 py-2 text-xs font-medium text-ink-950 disabled:opacity-50"
                >
                  <Sparkles size={13} /> {busy ? "Generating..." : "Propose world elements"}
                </button>
              </div>
            </form>
          ) : (
            <div className="space-y-3">
              {pending.length > 1 && canApprove && (
                <button
                  type="button"
                  disabled={busy}
                  onClick={handleApproveAll}
                  className="inline-flex w-full items-center justify-center gap-1.5 rounded-xl bg-emerald-400 px-4 py-2 text-xs font-medium text-ink-950 hover:bg-emerald-300 disabled:opacity-50"
                >
                  <CheckCheck size={14} /> Approve all {pending.length} proposals as Canon
                </button>
              )}
              {pending.length === 0 ? (
                <p className="py-10 text-center text-xs text-silver-500">
                  No pending AI suggestions. Generate proposals from the Generate tab.
                </p>
              ) : (
                pending.map((sug) => {
                  const p = sug.payload as Record<string, unknown>;
                  const title =
                    (p.name as string) ||
                    (p.relationship_type as string) ||
                    sug.kind;
                  return (
                    <div
                      key={sug.id}
                      className="rounded-2xl border border-amber-400/25 bg-ink-900/70 p-4 text-xs"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="rounded-full bg-amber-400/15 px-2 py-0.5 font-mono text-[10px] text-amber-200 uppercase">
                          AI Proposal · {String(p.entity_type || sug.kind).replaceAll("_", " ")}
                        </span>
                      </div>
                      <h4 className="mt-1.5 font-display text-base text-silver-50">
                        {title}
                      </h4>
                      {typeof p.summary === "string" && p.summary && (
                        <p className="mt-1 text-silver-300">{p.summary}</p>
                      )}
                      {sug.rationale && (
                        <p className="mt-1.5 text-[11px] italic text-silver-400">
                          Why: {sug.rationale}
                        </p>
                      )}
                      {canApprove && (
                        <div className="mt-3 flex flex-wrap gap-2">
                          <button
                            type="button"
                            disabled={busy}
                            onClick={() => handleApprove(sug.id, "canon")}
                            className="inline-flex items-center gap-1 rounded-lg bg-emerald-400 px-3 py-1 text-[11px] font-medium text-ink-950"
                          >
                            <Check size={12} /> Approve Canon
                          </button>
                          <button
                            type="button"
                            disabled={busy}
                            onClick={() => handleApprove(sug.id, "draft")}
                            className="rounded-lg border border-white/15 px-3 py-1 text-[11px] text-silver-200"
                          >
                            Approve Draft
                          </button>
                          <button
                            type="button"
                            disabled={busy}
                            onClick={() => handleReject(sug.id)}
                            className="rounded-lg border border-rose-400/30 px-3 py-1 text-[11px] text-rose-200"
                          >
                            Reject
                          </button>
                        </div>
                      )}
                    </div>
                  );
                })
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );

  return typeof document !== "undefined"
    ? createPortal(drawer, document.body)
    : drawer;
}
