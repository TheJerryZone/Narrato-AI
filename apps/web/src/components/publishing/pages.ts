import { architectFetch } from "../architect/architect-client";
import type { Board, Page } from "../visual/board";
import { paint } from "../visual/draw";
import { slices } from "../visual/layout";
import { json, type World } from "./desk";

const SHEET = 1600;
const encode = (canvas: HTMLCanvasElement) =>
  new Promise<Blob>((resolve, reject) =>
    canvas.toBlob(
      (blob) => (blob ? resolve(blob) : reject(Error("This page is too large to prepare"))),
      "image/jpeg",
      0.92,
    ),
  );

export type Sheet = { page: Page; y: number; height: number };
/** Long vertical pages are cut into sheets that readers see as one strip. */
export const sheets = (pages: Page[]): Sheet[] =>
  pages.flatMap((page) =>
    slices(page.height, page.vertical ? SHEET : page.height).map((s) => ({ page, ...s })),
  );

async function send(
  chapter: string,
  body: { visual_id: string | null; vertical: boolean; count: number },
  make: (i: number) => Promise<Blob>,
  progress: (done: number) => void,
) {
  const id = await architectFetch<string>(`${chapter}/pages`, json("POST", body));
  for (let i = 0; i < body.count; i++) {
    const page = await make(i);
    await architectFetch(`${chapter}/versions/${id}/pages/${i}`, {
      method: "PUT",
      headers: { "Content-Type": page.type },
      body: page,
    });
    progress(i + 1);
  }
}

export function sendBoard(
  world: World,
  chapter: string,
  visual: string,
  board: Board,
  pages: Page[],
  progress: (done: number, total: number) => void,
) {
  const parts = sheets(pages);
  if (!parts.length) throw Error("Choose at least one page");
  if (parts.length > 300) throw Error("A chapter holds up to 300 sheets. Choose fewer pages.");
  const canvas = document.createElement("canvas");
  return send(
    chapter,
    { visual_id: visual, vertical: pages[0].vertical, count: parts.length },
    async (i) => {
      const { page, y, height } = parts[i];
      const scale = Math.min(2, SHEET / page.width, Math.sqrt(3e7 / (page.width * height)));
      await paint(canvas, page, board, world, scale, y, height, true);
      return encode(canvas);
    },
    (n) => progress(n, parts.length),
  );
}

export const sendFiles = (
  chapter: string,
  files: File[],
  vertical: boolean,
  progress: (done: number, total: number) => void,
) =>
  send(
    chapter,
    { visual_id: null, vertical, count: files.length },
    async (i) => files[i],
    (n) => progress(n, files.length),
  );
