import { architectFetch } from "../architect/architect-client";
import type { Transport } from "../motion/player";
import type { Asset, Reel, Schema, World } from "../motion/reel";
import type { Effect, Studio } from "./mix";

export const rooms = {
  dialogue: "Dialogue",
  voices: "Character Voices",
  effects: "Sound Effects",
  music: "Music",
  animation: "Animation",
  output: "Export & History",
};
export type Room = keyof typeof rooms;
export type Desk = {
  world: World;
  edit: boolean;
  upload: boolean;
  dirty: boolean;
  /** Lines with edits that are not saved yet. */
  drafts: string[];
  studio: Studio;
  reel: Reel;
  assets: Asset[];
  effects: Effect[];
  reels: Schema["ReelCard"][];
  script: Schema["Section"][];
  root: string;
  path: string;
  transport: Transport;
  go: (room: Room) => void;
  select: (id: string | null) => void;
  change: (reel: Reel) => void;
  /** Run one request at a time, then reload when asked. */
  action: (fn: () => Promise<void>, refresh?: boolean) => Promise<boolean>;
  touched: (id: string, dirty: boolean) => void;
};
export function send<T>(path: string, data: object = {}, method = "POST") {
  return architectFetch<T>(path, { method, body: JSON.stringify(data) });
}
export const audioUrl = (d: Desk, take: string) =>
  `/api/architect/${d.root}/sound/recordings/${take}/audio`;
export const assetUrl = (d: Desk, id: string) =>
  `/api/architect/${d.root}/assets/${id}/content`;
export const people = (world: World) =>
  world.entities.filter((e) => e.entity_type === "character");
