import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { CharacterWorkspace } from "@/components/characters/character-workspace";
import { getCast, getDossier, getWorldEntities } from "@/lib/api/characters";
import { ApiError } from "@/lib/api/errors";
import { getWorkspaceContext } from "@/lib/workspace-context";

export const metadata: Metadata = { title: "Character" };

export default async function CharacterPage({ params }: { params: Promise<{ universeId: string; characterId: string }> }) {
  const [{ universeId, characterId }, context] = await Promise.all([params, getWorkspaceContext()]);
  if (context.status !== "ready") return null;
  let data;
  try {
    const [cast, dossier, entities] = await Promise.all([getCast(universeId), getDossier(universeId, characterId), getWorldEntities(universeId)]);
    data = { ...cast, dossier, entities };
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) notFound();
    throw error;
  }
  const { universe, ...initial } = data;
  return <CharacterWorkspace key={characterId} universeId={universeId} universeName={universe.name} initial={initial} permissions={context.organization.permissions} />;
}
