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
