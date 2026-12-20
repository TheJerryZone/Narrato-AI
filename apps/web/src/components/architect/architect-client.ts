import type { components } from "@narrato/contracts";

export type EntityType = components["schemas"]["EntityType"];
export type CanonStatus = components["schemas"]["CanonStatus"];
export type EntityRead = components["schemas"]["EntityRead"];
export type RelationshipRead = components["schemas"]["RelationshipRead"];
export type RelationshipTypeRead = components["schemas"]["RelationshipTypeRead"];
export type UniverseDetail = components["schemas"]["UniverseDetail"];
export type TimelineResponse = components["schemas"]["TimelineResponse"];
export type GraphResponse = components["schemas"]["GraphResponse"];
export type InsightsResponse = components["schemas"]["InsightsResponse"];
export type AtlasMapRead = components["schemas"]["AtlasMapRead"];
export type AtlasMapDetail = components["schemas"]["AtlasMapDetail"];
export type AssetRead = components["schemas"]["AssetRead"];
export type SuggestionRead = components["schemas"]["SuggestionRead"];
export type AIStatusResponse = components["schemas"]["AIStatusResponse"];
export type VersionRead = components["schemas"]["VersionRead"];
export type AskResponse = components["schemas"]["AskResponse"];
export type GenerationResponse = components["schemas"]["GenerationResponse"];
export type ImportReport = components["schemas"]["ImportReport"];
export type ImportResult = components["schemas"]["ImportResult"];

export const ENTITY_TYPE_META: Record<
  EntityType,
  { label: string; plural: string; color: string; group: string }
> = {
  world: { label: "World", plural: "Worlds", color: "#8fb4ff", group: "Geography" },
  continent: { label: "Continent", plural: "Continents", color: "#6ec7ff", group: "Geography" },
  region: { label: "Region", plural: "Regions", color: "#5cd1c2", group: "Geography" },
  location: { label: "Location", plural: "Locations", color: "#7bd9b0", group: "Geography" },
  civilization: { label: "Civilization", plural: "Civilizations", color: "#f5b454", group: "Civilization" },
  culture: { label: "Culture", plural: "Cultures", color: "#f09369", group: "Civilization" },
  language: { label: "Language", plural: "Languages", color: "#e87ca8", group: "Civilization" },
  historical_period: { label: "Historical period", plural: "Periods", color: "#c299ff", group: "History" },
  historical_event: { label: "Historical event", plural: "Events", color: "#a480ff", group: "History" },
  rule: { label: "World rule", plural: "Rules", color: "#7c96ff", group: "Laws" },
  magic_system: { label: "Magic system", plural: "Magic systems", color: "#b784ff", group: "Laws" },
  technology_system: { label: "Tech system", plural: "Tech systems", color: "#56c2ff", group: "Laws" },
  species: { label: "Species", plural: "Species", color: "#8fd97b", group: "Environment" },
  ecosystem: { label: "Ecosystem", plural: "Ecosystems", color: "#62c788", group: "Environment" },
  resource: { label: "Resource", plural: "Resources", color: "#e3c567", group: "Environment" },
  phenomenon: { label: "Phenomenon", plural: "Phenomena", color: "#ff8c7a", group: "Environment" },
  character: { label: "Character", plural: "Characters", color: "#d5dae6", group: "Characters" },
};

export const ALL_ENTITY_TYPES = Object.keys(ENTITY_TYPE_META) as EntityType[];

export const WORLD_CONFIG_OPTIONS = [
  { value: "single_planet", label: "Single planet", detail: "One world with continents, seas, and civilizations." },
  { value: "multiple_planets", label: "Multiple planets", detail: "Several worlds linked by travel, gates, or orbits." },
  { value: "multiple_dimensions", label: "Multiple dimensions", detail: "Layered realms with distinct physical or arcane laws." },
  { value: "galaxy", label: "Entire galaxy", detail: "Star systems, sectors, and interstellar polities." },
  { value: "parallel_realities", label: "Parallel realities", detail: "Divergent branches sharing a common origin." },
  { value: "abstract", label: "Abstract world", detail: "Non-Euclidean, mythic, or conceptual cosmology." },
  { value: "custom", label: "Custom configuration", detail: "Define your own cosmological architecture." },
] as const;

export class ClientApiError extends Error {
  status: number;
  code: string;
  details?: unknown;
  constructor(status: number, code: string, message: string, details?: unknown) {
    super(message);
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

export async function architectFetch<T>(
  path: string,
  init?: RequestInit,
): Promise<T> {
  const response = await fetch(`/api/architect/${path.replace(/^\/+/, "")}`, {
    ...init,
    headers: {
      ...(init?.body instanceof FormData ? {} : { "Content-Type": "application/json" }),
      ...(init?.headers ?? {}),
    },
  });
  if (response.status === 204) {
    return undefined as T;
  }
  const text = await response.text();
  const parsed = text ? JSON.parse(text) : null;
  if (!response.ok) {
    const err = parsed?.error;
    throw new ClientApiError(
      response.status,
      err?.code ?? "request_failed",
      err?.message ?? `Request failed (${response.status})`,
      err?.details,
    );
  }
  return parsed as T;
}
