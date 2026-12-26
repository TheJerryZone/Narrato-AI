import type { Metadata } from "next";
import Link from "next/link";
import { getUniverses } from "@/lib/api/data";
import { getWorkspaceContext } from "@/lib/workspace-context";

export const metadata: Metadata = { title: "Character Intelligence" };

export default async function CharactersPage() {
  const context = await getWorkspaceContext();
  if (context.status !== "ready") return null;
  const universes = await getUniverses(context.workspace.id, 100, 0);
  return (
    <div className="page-shell">
      <h1 className="display-heading text-5xl text-silver-50 sm:text-7xl">Whose story?</h1>
      <p className="mt-3 max-w-xl text-sm leading-6 text-silver-400">Characters live inside a universe. Choose one to meet its cast.</p>
      <ul className="mt-10 divide-y divide-white/10 border-y border-white/10">
        {universes.items.map((u) => <li key={u.id}><Link href={`/universes/${u.id}/characters`} className="block py-5 font-display text-3xl break-words text-silver-200 hover:text-amber-300">{u.name}</Link></li>)}
      </ul>
      {!universes.items.length && <p className="py-6 text-sm text-silver-400">Create a <Link href="/universes" className="text-silver-50 underline underline-offset-4">universe</Link> first, then come back to fill it with people.</p>}
    </div>
  );
}
