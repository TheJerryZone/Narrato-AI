import type { components } from "./schema";

export type { components, paths } from "./schema";

export type UniverseRead = components["schemas"]["UniverseRead"];
export type UniverseCreate = components["schemas"]["UniverseCreate"];
export type MeResponse = components["schemas"]["MeResponse"];
export type ActivityItem = components["schemas"]["ActivityItem"];
export type ErrorResponse = components["schemas"]["ErrorResponse"];
export type UniverseGenre = components["schemas"]["UniverseGenre"];
export type UniverseType = components["schemas"]["UniverseType"];

export const UNIVERSE_GENRES = [
  "fantasy",
  "dark_fantasy",
  "science_fiction",
  "cyberpunk",
  "post_apocalyptic",
  "action",
  "adventure",
  "drama",
  "romance",
  "mystery",
  "thriller",
  "horror",
  "comedy",
  "slice_of_life",
  "historical",
  "supernatural",
  "anime_manga",
  "superhero",
  "hybrid",
  "sports",
  "other",
] as const satisfies readonly UniverseGenre[];

export const UNIVERSE_TYPES = [
  "original",
  "adaptation",
  "expansion",
  "shared_universe",
] as const satisfies readonly UniverseType[];
