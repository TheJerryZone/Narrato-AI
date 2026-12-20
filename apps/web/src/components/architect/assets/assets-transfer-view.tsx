"use client";

import { Download, FileText, Trash2, Upload } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState } from "react";
import {
  architectFetch,
  type AssetRead,
  type EntityRead,
  type ImportReport,
  type ImportResult,
} from "@/components/architect/architect-client";

export function AssetsTransferView({
  universeId,
  workspaceId,
  assets,
  entities,
  canUpload,
  onRefresh,
}: {
  universeId: string;
  workspaceId: string;
  assets: AssetRead[];
  entities: EntityRead[];
  canUpload: boolean;
  onRefresh: () => Promise<void>;
}) {
  const router = useRouter();
  const [file, setFile] = useState<File | null>(null);
  const [kind, setKind] = useState<"reference_art" | "map_illustration" | "document" | "other">("reference_art");
  const [title, setTitle] = useState("");
  const [entityId, setEntityId] = useState("");
  const [importJson, setImportJson] = useState("");
  const [dryReport, setDryReport] = useState<ImportReport | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!file) return;
    setBusy(true);
    setError(null);
    try {
      const form = new FormData();
      form.append("file", file);
      form.append("kind", kind);
      if (title.trim()) form.append("title", title.trim());
      if (entityId) form.append("entity_id", entityId);
      await architectFetch(`universes/${universeId}/assets`, {
        method: "POST",
        body: form,
      });
      setFile(null);
      setTitle("");
      setEntityId("");
      await onRefresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Upload failed");
    } finally {
      setBusy(false);
    }
  };

  const handleDeleteAsset = async (assetId: string) => {
    setBusy(true);
    setError(null);
    try {
      await architectFetch(`universes/${universeId}/assets/${assetId}`, {
        method: "DELETE",
      });
      await onRefresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Delete failed");
    } finally {
      setBusy(false);
    }
  };

  const handleDryRun = async () => {
    setBusy(true);
    setError(null);
    setDryReport(null);
    try {
      const parsed = JSON.parse(importJson);
      const report = await architectFetch<ImportReport>(
        `workspaces/${workspaceId}/universes/import?dry_run=true`,
        { method: "POST", body: JSON.stringify(parsed) },
      );
      setDryReport(report);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Invalid JSON document");
    } finally {
      setBusy(false);
    }
  };

  const handleImport = async () => {
    setBusy(true);
    setError(null);
    try {
      const parsed = JSON.parse(importJson);
      const result = await architectFetch<ImportResult>(
        `workspaces/${workspaceId}/universes/import?dry_run=false`,
        { method: "POST", body: JSON.stringify(parsed) },
      );
      router.push(`/universes/${result.universe_id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Import failed");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-6">
      {error && (
        <div className="rounded-xl border border-rose-400/30 bg-rose-500/10 px-4 py-2.5 text-xs text-rose-200">
          {error}
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-2">
        {/* Assets panel */}
        <div className="rounded-[26px] border border-white/[0.07] bg-ink-900/60 p-5 space-y-4">
          <p className="font-mono text-[10px] tracking-[0.2em] text-electric-300 uppercase">
            Reference Artwork, Maps & Documents ({assets.length})
          </p>

          {canUpload && (
            <form onSubmit={handleUpload} className="space-y-3 rounded-2xl border border-white/[0.06] bg-ink-950/60 p-4">
              <input
                type="file"
                accept="image/png,image/jpeg,image/webp,image/gif,application/pdf,text/plain,text/markdown"
                onChange={(e) => setFile(e.target.files?.[0] ?? null)}
                className="w-full text-xs text-silver-300"
              />
              <div className="grid gap-2 sm:grid-cols-2">
                <select
                  value={kind}
                  onChange={(e) => setKind(e.target.value as typeof kind)}
                  className="rounded-xl border border-white/10 bg-ink-950 px-3 py-2 text-xs text-silver-100"
                >
                  <option value="reference_art">Reference artwork</option>
                  <option value="map_illustration">Map illustration (Atlas overlay)</option>
                  <option value="document">Lore document (PDF/MD/TXT)</option>
                  <option value="other">Other</option>
                </select>
                <input
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  placeholder="Asset title (optional)"
                  className="rounded-xl border border-white/10 bg-ink-950 px-3 py-2 text-xs text-silver-100"
                />
              </div>
              <select
                value={entityId}
                onChange={(e) => setEntityId(e.target.value)}
                className="w-full rounded-xl border border-white/10 bg-ink-950 px-3 py-2 text-xs text-silver-100"
              >
                <option value="">Associate with universe (no specific entity)</option>
                {entities.map((ent) => (
                  <option key={ent.id} value={ent.id}>
                    {ent.name}
                  </option>
                ))}
              </select>
              <button
                type="submit"
                disabled={busy || !file}
                className="inline-flex items-center gap-1.5 rounded-xl bg-electric-500 px-4 py-2 text-xs font-medium text-ink-950 disabled:opacity-50"
              >
                <Upload size={14} /> Upload asset
              </button>
            </form>
          )}

          <div className="grid gap-3 sm:grid-cols-2">
            {assets.map((asset) => {
              const isImage = asset.content_type.startsWith("image/");
              const url = `/api/architect/universes/${universeId}/assets/${asset.id}/content`;
              return (
                <div
                  key={asset.id}
                  className="overflow-hidden rounded-2xl border border-white/[0.07] bg-ink-950/70"
                >
                  {isImage ? (
                    // eslint-disable-next-line @next/next/no-img-element
                    <img
                      src={url}
                      alt={asset.title}
                      className="h-32 w-full object-cover"
                    />
                  ) : (
                    <div className="grid h-32 place-items-center bg-ink-900">
                      <FileText size={24} className="text-silver-500" />
                    </div>
                  )}
                  <div className="flex items-center justify-between gap-2 p-3">
                    <div className="min-w-0">
                      <p className="truncate text-xs font-medium text-silver-100">
                        {asset.title}
                      </p>
                      <p className="font-mono text-[10px] text-silver-500">
                        {asset.kind.replaceAll("_", " ")} · {(asset.size_bytes / 1024).toFixed(1)} KB
                      </p>
                    </div>
                    <div className="flex items-center gap-1">
                      <a
                        href={url}
                        target="_blank"
                        rel="noreferrer"
                        className="rounded-lg p-1.5 text-silver-400 hover:bg-white/[0.06] hover:text-silver-100"
                        aria-label={`Download ${asset.title}`}
                      >
                        <Download size={13} />
                      </a>
                      {canUpload && (
                        <button
                          type="button"
                          onClick={() => handleDeleteAsset(asset.id)}
                          aria-label={`Delete ${asset.title}`}
                          className="rounded-lg p-1.5 text-rose-300 hover:bg-rose-500/15"
                        >
                          <Trash2 size={13} />
                        </button>
                      )}
                    </div>
                  </div>
                </div>
              );
            })}
            {assets.length === 0 && (
              <p className="col-span-full py-6 text-center text-xs text-silver-500">
                No visual assets or reference documents uploaded yet.
              </p>
            )}
          </div>
        </div>

        {/* Export / Import panel */}
        <div className="rounded-[26px] border border-white/[0.07] bg-ink-900/60 p-5 space-y-5">
          <div>
            <p className="font-mono text-[10px] tracking-[0.2em] text-amber-300 uppercase">
              Export Universe Archive
            </p>
            <p className="mt-1.5 text-xs text-silver-400">
              Download the complete structured universe (identity, settings, entities, relationships, and Living Atlas charts) as a portable Narrato JSON archive.
            </p>
            <a
              href={`/api/architect/universes/${universeId}/export`}
              className="mt-3 inline-flex items-center gap-1.5 rounded-xl border border-amber-400/40 bg-amber-400/15 px-4 py-2 text-xs font-medium text-amber-200 hover:bg-amber-400/25"
            >
              <Download size={14} /> Export JSON archive
            </a>
          </div>

          <div className="border-t border-white/[0.06] pt-4 space-y-3">
            <p className="font-mono text-[10px] tracking-[0.2em] text-electric-300 uppercase">
              Import Structured Universe
            </p>
            <p className="text-xs text-silver-400">
              Paste a Narrato export JSON to validate via dry-run and import into this workspace as a new universe with fresh identifiers.
            </p>
            <textarea
              rows={7}
              value={importJson}
              onChange={(e) => setImportJson(e.target.value)}
              placeholder='{"format": "narrato.universe", "format_version": 1, ...}'
              className="w-full rounded-xl border border-white/10 bg-ink-950 p-3 font-mono text-[11px] text-silver-200"
            />
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                disabled={busy || !importJson.trim()}
                onClick={handleDryRun}
                className="rounded-xl border border-white/15 px-3.5 py-2 text-xs text-silver-200 hover:bg-white/[0.05] disabled:opacity-50"
              >
                Validate (dry run)
              </button>
              <button
                type="button"
                disabled={busy || !importJson.trim()}
                onClick={handleImport}
                className="rounded-xl bg-electric-500 px-3.5 py-2 text-xs font-medium text-ink-950 hover:bg-electric-400 disabled:opacity-50"
              >
                Import as new universe
              </button>
            </div>
            {dryReport && (
              <div
                className={`rounded-xl border p-3 text-xs ${
                  dryReport.valid
                    ? "border-emerald-400/30 bg-emerald-500/10 text-emerald-100"
                    : "border-rose-400/30 bg-rose-500/10 text-rose-100"
                }`}
              >
                <p className="font-medium">
                  {dryReport.valid ? "Valid archive — ready to import" : "Validation issues found"}
                </p>
                <p className="mt-1 text-[11px] opacity-80">
                  {Object.values(dryReport.entity_counts).reduce((a, b) => a + b, 0)} entities ·{" "}
                  {dryReport.relationship_count} relationships · {dryReport.map_count} atlas maps
                </p>
                {dryReport.errors.map((err, i) => (
                  <p key={i} className="mt-1 font-mono text-[11px]">
                    {err.path}: {err.message}
                  </p>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
