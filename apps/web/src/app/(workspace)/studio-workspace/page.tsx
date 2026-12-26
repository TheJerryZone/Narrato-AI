import Link from "next/link";
import { getUniverses } from "@/lib/api/data";
import { getWorkspaceContext } from "@/lib/workspace-context";
import "@/components/visual/visual.css";
export const metadata = { title: "Visual Production Studio" };
export default async function VisualIndex({
  searchParams,
}: {
  searchParams: Promise<{ offset?: string }>;
}) {
  const c = await getWorkspaceContext();
  if (c.status !== "ready") return null;
  const offset = Math.max(
    0,
    Math.trunc(Number((await searchParams).offset) || 0),
  );
  const universes = await getUniverses(c.workspace.id, 50, offset);
  return (
    <div className="vp page-shell">
      <div className="vp-intro">
        <small>Production floor / 06</small>
        <h1>Visual Production Studio</h1>
        <p>
          Choose a universe to adapt its stories or start an independent
          production.
        </p>
      </div>
      {universes.items.map((u, n) => (
        <Link className="vp-row" href={`/universes/${u.id}/visual`} key={u.id}>
          <small>{String(n + offset + 1).padStart(2, "0")}</small>
          <h2>{u.name}</h2>
          <span>Open studio →</span>
        </Link>
      ))}
      {!universes.items.length && (
        <Link href="/universes">Create a universe first →</Link>
      )}
      {offset > 0 && <Link href={`?offset=${offset - 50}`}>← Previous</Link>}{" "}
      {offset + 50 < universes.total && (
        <Link href={`?offset=${offset + 50}`}>Next →</Link>
      )}
    </div>
  );
}
