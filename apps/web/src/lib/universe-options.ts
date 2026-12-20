import {
  UNIVERSE_GENRES,
  UNIVERSE_TYPES,
} from "@narrato/contracts";
import type {
  components,
  UniverseGenre,
  UniverseType,
} from "@narrato/contracts";

type UniverseStatus = components["schemas"]["UniverseStatus"];

export const GENRE_LABELS = {
  fantasy: "Fantasy",
  dark_fantasy: "Dark fantasy",
  science_fiction: "Science fiction",
  cyberpunk: "Cyberpunk",
  post_apocalyptic: "Post-apocalyptic",
  action: "Action",
  adventure: "Adventure",
  drama: "Drama",
  romance: "Romance",
  mystery: "Mystery",
  thriller: "Thriller",
  horror: "Horror",
  comedy: "Comedy",
  slice_of_life: "Slice of life",
  historical: "Historical",
  supernatural: "Supernatural",
  anime_manga: "Anime & manga",
  superhero: "Superhero",
  hybrid: "Original hybrid",
  sports: "Sports",
  other: "Other",
} satisfies Record<UniverseGenre, string>;

export const UNIVERSE_TYPE_OPTIONS: Record<
  UniverseType,
  { label: string; description: string }
> = {
  original: {
    label: "Original",
    description: "A universe created from your own ideas.",
  },
  adaptation: {
    label: "Adaptation",
    description: "A new interpretation of an existing work.",
  },
  expansion: {
    label: "Expansion",
    description: "A new story within an established universe.",
  },
  shared_universe: {
    label: "Shared universe",
    description: "A world built collaboratively across creators.",
  },
};

export const UNIVERSE_STATUS_LABELS = {
  draft: "Draft",
  active: "Active",
  archived: "Archived",
} satisfies Record<UniverseStatus, string>;

export const PRIMARY_LANGUAGES = [
  { tag: "en", label: "English" },
  { tag: "ja", label: "Japanese" },
  { tag: "ko", label: "Korean" },
  { tag: "zh-Hans", label: "Chinese (Simplified)" },
  { tag: "zh-Hant", label: "Chinese (Traditional)" },
  { tag: "es", label: "Spanish" },
  { tag: "fr", label: "French" },
  { tag: "de", label: "German" },
  { tag: "pt-BR", label: "Portuguese (Brazil)" },
  { tag: "it", label: "Italian" },
  { tag: "hi", label: "Hindi" },
  { tag: "ar", label: "Arabic" },
  { tag: "id", label: "Indonesian" },
  { tag: "th", label: "Thai" },
  { tag: "vi", label: "Vietnamese" },
] as const;

export function languageLabel(tag: string): string {
  return PRIMARY_LANGUAGES.find((language) => language.tag === tag)?.label ?? tag;
}

export { UNIVERSE_GENRES, UNIVERSE_TYPES };
