import { useRouter } from "next/navigation";
import { useState, useTransition } from "react";
import type { Schema, World } from "../stories/book";

export type { Schema, World };
export type Card = Schema["PublicationCard"];
export type Publication = Schema["PublicationRead"];
export type Chapter = Schema["ChapterRead"];
export type Desk = {
  world: World;
  pub: Publication;
  /** API path of this publication. */
  path: string;
  busy: boolean;
  run: Run;
};
export type Run = (fn: () => Promise<unknown>, done?: string) => Promise<boolean>;

export const json = (method: string, body?: unknown): RequestInit => ({
  method,
  body: body === undefined ? undefined : JSON.stringify(body),
});

/** Runs one action at a time, then reloads the page's data. */
export function useRun() {
  const router = useRouter();
  const [working, wait] = useState(false);
  // Stay busy until the new data is on the page, so the next action uses it.
  const [loading, reload] = useTransition();
  const busy = working || loading;
  const [note, say] = useState("");
  const [error, fail] = useState("");
  const run: Run = async (fn, done = "") => {
    wait(true);
    fail("");
    say("");
    try {
      await fn();
      say(done);
      reload(() => router.refresh());
      return true;
    } catch (e) {
      fail((e as Error).message);
      return false;
    } finally {
      wait(false);
    }
  };
  return { busy, note, error, run, say };
}

export function stateOf(p: {
  status: string;
  release_at?: string | null;
  blocked?: boolean;
}) {
  if (p.blocked) return "Blocked";
  if (p.status === "published")
    return p.release_at && new Date(p.release_at) > new Date() ? "Scheduled" : "Published";
  return p.status === "archived" ? "Archived" : "Draft";
}

/** A datetime-local value in the reader's own time zone, and back. */
export const toLocal = (iso?: string | null) => {
  if (!iso) return "";
  const d = new Date(iso);
  return new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
};
export const fromLocal = (value: string) => (value ? new Date(value).toISOString() : null);
