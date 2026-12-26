import type { Schema, World } from "../stories/book";
export type { Schema, World };
export type Studio = Schema["VisualStudio"];
export type Scene = Schema["VisualScene"] & { id: string };
export type Panel = Schema["StoryboardPanel"] & {
  id: string;
  cast: Schema["PanelCharacter"][];
  references: string[];
};
export type Layer = Schema["ComicLayer"] & { id: string };
export type Page = Omit<Schema["ComicPage"], "layers"> & {
  id: string;
  layers: Layer[];
};
export type Look = Schema["AppearanceLock"] & {
  id: string;
  references: string[];
};
export type Direction = Schema["ArtDirection"] & { references: string[] };
export type Board = Omit<
  Schema["VisualBoard"],
  "direction" | "looks" | "scenes" | "panels" | "pages" | "vault"
> & {
  direction: Direction;
  looks: Look[];
  scenes: Scene[];
  panels: Panel[];
  pages: Page[];
  vault: Schema["VaultEntry"][];
};
export type Asset = Schema["AssetRead"];
export type Task = Schema["DirectionRequest"]["task"];
export const rooms = {
  story: "Cinematic Storyboard",
  style: "Art Direction Lab",
  lock: "Character Identity Lock",
  adapt: "Adaptation Engine",
  frame: "Frame Generator",
  canvas: "Page Canvas",
  strip: "Webtoon Composer",
  letter: "Lettering Room",
  check: "Frame Guardian",
  vault: "Creative Asset Vault",
  ask: "Production Assistant",
  history: "History",
  publish: "Export",
};
export type Room = keyof typeof rooms;
export type Desk = {
  world: World;
  upload: boolean;
  edit: boolean;
  busy: boolean;
  dirty: boolean;
  script: Schema["Section"][];
  studio: Studio;
  board: Board;
  path: string;
  assets: Asset[];
  room: Room;
  go: (room: Room) => void;
  panel: Panel | undefined;
  pick: (id: string) => void;
  page: Page | undefined;
  choose: (id: string) => void;
  change: (delta: Partial<Board>) => void;
  alter: (delta: Partial<Panel>) => void;
  action: (fn: () => Promise<void>, refresh?: boolean) => Promise<void>;
  review: (
    action: Schema["VisualDecision"]["action"],
    target: string,
    note?: string,
  ) => void;
  uploadFile: (file: File, apply?: (id: string) => void) => void;
};
export const uid = () => crypto.randomUUID();
export function scene(title = "Scene 01"): Scene {
  return { id: uid(), title, action: "", transition: "" };
}
export function panel(scene_id: string, title = "Opening shot"): Panel {
  return {
    id: uid(),
    scene_id,
    title,
    description: "",
    distance: "Medium shot",
    angle: "Eye level",
    background: "",
    lighting: "",
    environment: "",
    dialogue: "",
    narration: "",
    effects: "",
    emotion: "",
    transition: "",
    pacing: "",
    instructions: "",
    arrangement: "",
    cast: [],
    references: [],
  };
}
export function board(): Board {
  return {
    title: "",
    description: "",
    genre: "",
    format: "Manga",
    layout: "Manga pages",
    language: "English",
    platform: "",
    audience: "",
    direction: {
      style: "",
      palette: "",
      line: "",
      lighting: "",
      rendering: "",
      atmosphere: "",
      design: "",
      background: "",
      composition: "",
      references: [],
    },
    looks: [],
    pages: [],
    scenes: [],
    panels: [],
    vault: [],
  };
}
export function replace<T extends { id?: string }>(items: T[], item: T) {
  return items.map((i) => (i.id === item.id ? item : i));
}
export function move<T>(items: T[], index: number, to: number) {
  if (index < 0 || to < 0 || to >= items.length) return items;
  const list = [...items];
  list.splice(to, 0, ...list.splice(index, 1));
  return list;
}
export function image(world: World, id: string) {
  return `/api/architect/universes/${world.id}/assets/${id}/content`;
}
export function saveBlob(name: string, blob: Blob) {
  const a = document.createElement("a");
  a.download = name;
  a.href = URL.createObjectURL(blob);
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 5000);
}
export const locations = (world: World) =>
  world.entities.filter((e) =>
    ["location", "region", "world", "continent"].includes(e.entity_type),
  );
export const cast = (world: World) =>
  world.entities.filter((e) => e.entity_type === "character");
export function activeLook(
  looks: Look[],
  id: string,
  time: number | null | undefined,
) {
  const options = looks.filter((r) => r.character_id === id);
  return (
    (time != null
      ? options.find(
          (r) =>
            (r.start != null || r.end != null) &&
            (r.start == null || r.start <= time) &&
            (r.end == null || r.end >= time),
        )
      : undefined) ?? options.find((r) => r.start == null && r.end == null)
  );
}

export function restorePart(
  b: Board,
  old: Board,
  part: Panel | Page,
  script: Desk["script"] = [],
): Partial<Board> {
  const page = "layers" in part ? part : null;
  const needs = new Set(page?.layers.map((l) => l.panel_id));
  const incoming =
    "layers" in part
      ? old.panels.filter(
          (x) => needs.has(x.id) && !b.panels.some((p) => p.id === x.id),
        )
      : [part];
  const scenes = old.scenes.filter(
    (sc) =>
      incoming.some((x) => x.scene_id === sc.id) &&
      !b.scenes.some((x) => x.id === sc.id),
  );
  const needed = new Set(incoming.flatMap((x) => x.cast.map((c) => c.look_id)));
  const looks = [...b.looks];
  for (const look of old.looks) {
    if (!needed.has(look.id) || looks.some((x) => x.id === look.id)) continue;
    const timeless = look.start == null && look.end == null;
    const overlaps = looks.some(
      (x) =>
        x.character_id === look.character_id &&
        timeless === (x.start == null && x.end == null) &&
        (x.start ?? -Infinity) <= (look.end ?? Infinity) &&
        (x.end ?? Infinity) >= (look.start ?? -Infinity),
    );
    if (overlaps)
      throw Error(
        `Restore or adjust the conflicting appearance before restoring ${look.label}.`,
      );
    looks.push(look);
  }
  const ids = new Set(incoming.map((p) => p.id));
  if (looks.length !== b.looks.length) {
    const times = new Map(script.map((s) => [s.id, s.moment]));
    const moments = new Map(
      b.scenes.map((s) => [
        s.id,
        s.moment ?? (s.section_id ? times.get(s.section_id) : null),
      ]),
    );
    const restored = new Set(looks.slice(b.looks.length));
    for (const shot of b.panels) {
      if (ids.has(shot.id)) continue;
      for (const c of shot.cast) {
        if (c.look_id) continue;
        const look = activeLook(
          looks,
          c.character_id,
          moments.get(shot.scene_id),
        );
        if (look && restored.has(look))
          throw Error(
            `Restoring ${look.label} would change the appearance in “${shot.title}”. Assign an explicit look there first or restore the entire cut.`,
          );
      }
    }
  }
  const panels = b.panels.map((x) =>
    ids.has(x.id) ? incoming.find((p) => p.id === x.id)! : x,
  );
  for (const shot of incoming)
    if (!b.panels.some((p) => p.id === shot.id)) panels.push(shot);
  return {
    panels,
    scenes: [...b.scenes, ...scenes],
    looks,
    ...(page
      ? {
          pages: b.pages.some((x) => x.id === page.id)
            ? replace(b.pages, page)
            : [...b.pages, page],
        }
      : {}),
  };
}
