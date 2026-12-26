import Link from "next/link";
import { getUniverses } from "@/lib/api/data";
import { getWorkspaceContext } from "@/lib/workspace-context";
import "@/components/visual/visual.css";
import "@/components/motion/motion.css";
export const metadata = { title: "Motion Studio" };
export default async function MotionIndex({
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
    <div className="vp ms page-shell">
      <div className="vp-intro">
        <small>Production floor / 07</small>
        <h1>Motion Studio</h1>
        <p>
          Choose a universe to animate its panels, stories and characters.
        </p>
      </div>
      {universes.items.map((u, n) => (
        <Link className="vp-row" href={`/universes/${u.id}/motion`} key={u.id}>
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
