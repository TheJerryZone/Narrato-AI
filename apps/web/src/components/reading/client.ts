import type { components } from "@narrato/contracts";
import { ClientApiError } from "../architect/architect-client";

export type Schema = components["schemas"];
export type Work = Schema["Work"];
export type WorkPage = Schema["WorkPage"];
export type ReadChapter = Schema["ReadChapter"];

export const KINDS: Record<Work["kind"], string> = {
  novel: "Story",
  manga: "Manga",
  manhwa: "Manhwa",
  manhua: "Manhua",
  comic: "Comic",
  webtoon: "Webtoon",
  motion_comic: "Motion comic",
  animation: "Animation",
};
export const RATINGS: Record<Work["age_rating"], string> = {
  all: "All ages",
  teen: "Teen",
  mature: "Mature",
};

export async function readingFetch<T = void>(
  path: string,
  method = "GET",
  body?: unknown,
  keepalive = false,
): Promise<T> {
  const response = await fetch(`/api/reading/${path}`, {
    method,
    keepalive,
    headers: body === undefined ? undefined : { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const text = await response.text();
  const parsed = text ? JSON.parse(text) : undefined;
  if (!response.ok)
    throw new ClientApiError(
      response.status,
      parsed?.error?.code ?? "request_failed",
      parsed?.error?.message ?? "Something went wrong. Try again.",
    );
  return parsed as T;
}

/** The latest place being saved, so the next page can wait for it. */
export const saving: { last: Promise<void> | null } = { last: null };

export const dateText = (value: string) =>
  new Date(value).toLocaleDateString("en", {
    day: "numeric",
    month: "short",
    year: "numeric",
    timeZone: "UTC",
  });
