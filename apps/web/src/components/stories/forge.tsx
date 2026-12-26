"use client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { ArrowLeft, Feather } from "lucide-react";
import { architectFetch } from "../architect/architect-client";
import {
  section,
  importText,
  outlines,
  type Schema,
  type World,
  type Item,
} from "./book";
import { Brief } from "./fields";
import "./studio.css";

export function Shelf({
  world,
  stories,
}: {
  world: World;
  stories: Schema["Card"][];
}) {
  const [step, setStep] = useState(0),
    [brief, update] = useState(() => section("brief", "")),
    [pages, setPages] = useState<Item[]>([]),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false);
  const [seed, seedWith] = useState(false);
  const beats = outlines[brief.settings?.structure || ""] || [];
  const router = useRouter();
  const base = `/universes/${world.id}/stories`;
  async function start() {
    setBusy(true);
    setError("");
    try {
      const story = await architectFetch<Schema["Card"]>(base, {
        method: "POST",
        body: JSON.stringify({
          items: [
            brief,
            ...(seed && Array.isArray(beats)
              ? beats.map((title) => ({
                  ...section("beat", title),
                  style: title,
                }))
              : []),
            ...pages,
          ],
        }),
      });
      router.push(`${base}/${story.id}`);
    } catch (e) {
      setError((e as Error).message);
      setBusy(false);
    }
  }
  async function upload(file: File) {
    setError("");
    setBusy(true);
    try {
      if (file.size > 10 * 1024 * 1024)
        throw Error("Choose a document under 10 MB.");
      const text = new TextDecoder("utf-8", { fatal: true }).decode(
        await file.arrayBuffer(),
      );
      if (!text.trim() || text.includes("\0"))
        throw Error("Choose a non-empty UTF-8 document.");
      const name = file.name.replace(/\.[^.]+$/, "");
      if (file.name.endsWith(".json")) {
        const { items } = JSON.parse(text);
        if (
          !Array.isArray(items) ||
          items[0]?.kind !== "brief" ||
          !items[0].settings ||
          typeof items[0].title !== "string"
        )
          throw Error("Choose a Narrato story export.");
        const root: Item = items[0];
        if (
          !root.settings ||
          Object.values(root.settings).some(
            (x) => x !== null && typeof x !== "string" && typeof x !== "number",
          ) ||
          ["characters", "events", "locations", "links"].some(
            (k) =>
              !Array.isArray(items[0][k]) ||
              items[0][k].some((x: unknown) => typeof x !== "string"),
          )
        )
          throw Error("Invalid story settings or connections.");
        update(root);
        setPages(items.slice(1));
      } else {
        setPages(
          importText(text, name, file.name.toLowerCase().endsWith(".fountain")),
        );
        update({ ...brief, title: brief.title || name });
      }
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <main className="ns page-shell">
      <Link href={`/universes/${world.id}`}>
        <ArrowLeft size={14} /> {world.name}
      </Link>
      <header className="ns-hero">
        <div className="ns-orbit" />
        <small>Narrato / production library</small>
        <h1>{step ? "The Story Forge" : "Narrative Studio"}</h1>
        {!step && world.can.create && (
          <button className="gold" onClick={() => setStep(1)}>
            <Feather size={16} /> New story
          </button>
        )}
      </header>
      {step ? (
        <div className="ns-narrow" key={step}>
          <small>
            0{step} / 02 ·{" "}
            {step === 1 ? "The premise" : "Creative direction & connections"}
          </small>
          <fieldset disabled={busy}>
            {step === 1 && (
              <label>
                Import a manuscript · UTF-8 text, Markdown, Fountain or Narrato
                JSON
                <input
                  type="file"
                  accept=".txt,.md,.fountain,.json"
                  onChange={(e) => {
                    const f = e.target.files?.[0];
                    if (f) void upload(f);
                  }}
                />
              </label>
            )}
            {pages.length > 0 && (
              <p>
                {pages.length} sections ready to import.{" "}
                <button onClick={() => setPages([])}>Clear sections</button>
              </p>
            )}
            <Brief
              item={brief}
              items={[]}
              world={world}
              update={update}
              step={step}
            />
            {step === 2 && Array.isArray(beats) && beats.length > 0 && (
              <>
                <button aria-pressed={seed} onClick={() => seedWith(!seed)}>
                  {seed ? "✓ " : ""}Start with {beats.length} editable beats
                </button>
                <p>{beats.join(" / ")}</p>
              </>
            )}
            <div className="ns-bar">
              <button
                onClick={() => {
                  setStep(step - 1);
                  setError("");
                }}
              >
                Back
              </button>
              <button
                className="gold"
                disabled={!brief.title.trim()}
                onClick={() => (step === 1 ? setStep(2) : void start())}
              >
                {step === 1 ? "Continue" : "Create story"}
              </button>
            </div>
          </fieldset>
          {error && <p role="alert">{error}</p>}
        </div>
      ) : (
        <>
          <Link href={`/universes/${world.id}/visual`}>Open Visual Production Studio →</Link>
          <small>Manuscripts · {stories.length}</small>
          {stories.map((s, n) => (
            <Link className="ns-row" key={s.id} href={`${base}/${s.id}`}>
              <small>{String(n + 1).padStart(2, "0")}</small>
              <h2>{s.title}</h2>
              <span>{s.format}</span>
            </Link>
          ))}
          {!stories.length && <p>No manuscripts in this universe yet.</p>}
        </>
      )}
    </main>
  );
}
