import { ArrowLeft } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { Simulator } from "@/components/characters/simulator";
import { getCast, getScenes, getWorldEntities } from "@/lib/api/characters";
import { ApiError } from "@/lib/api/errors";
import { getWorkspaceContext, hasPermission } from "@/lib/workspace-context";

export const metadata: Metadata = { title: "Interaction Simulator" };

export default async function ScenesPage({ params }: { params: Promise<{ universeId: string }> }) {
  const [{ universeId }, context] = await Promise.all([params, getWorkspaceContext()]);
  if (context.status !== "ready") return null;
  let data;
  try {
    const [cast, entities, scenes] = await Promise.all([getCast(universeId), getWorldEntities(universeId), getScenes(universeId)]);
    data = { ...cast, entities, scenes };
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) notFound();
    throw error;
  }
  return (
    <div className="page-shell">
      <Link href={`/universes/${universeId}/characters`} className="inline-flex min-h-9 items-center gap-2 text-sm text-silver-400 hover:text-silver-50"><ArrowLeft size={14} aria-hidden="true" />The cast of {data.universe.name}</Link>
      <h1 className="display-heading mt-4 text-5xl text-silver-50 sm:text-7xl">Interaction Simulator</h1>
      <p className="mt-3 mb-10 max-w-xl text-sm leading-6 text-silver-400">Put people in a room and see what they do. A scene is a rehearsal and changes no character.</p>
      <Simulator universeId={universeId} cast={data.cast} entities={data.entities} scenes={data.scenes} ai={data.ai} can={{ create: hasPermission(context, "content.create"), edit: hasPermission(context, "content.edit"), approve: hasPermission(context, "content.approve") }} />
    </div>
  );
}
