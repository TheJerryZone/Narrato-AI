import type { components } from "@narrato/contracts";

type Schemas = components["schemas"];

export type CharacterCard = Schemas["CharacterCard"];
export type CharacterDossier = Schemas["CharacterDossier"];
export type ProfileRead = Schemas["ProfileRead"];
export type ProfileVersion = Schemas["ProfileVersionRead"];
export type MemoryRead = Schemas["MemoryRead"];
export type ArcRead = Schemas["ArcRead"];
export type StateRead = Schemas["StateRead"];
export type VisualReference = Schemas["VisualReferenceRead"];
export type DialogueSample = Schemas["DialogueSampleRead"];
export type CharacterRelation = Schemas["CharacterRelationRead"];
export type InteractionRead = Schemas["InteractionRead"];
export type ReportRead = Schemas["ReportRead"];
export type FindingRead = Schemas["FindingRead"];
export type CharacterAnswer = Schemas["CharacterAnswer"];
export type TruthStatus = Schemas["TruthStatus"];
export type VariantKind = Schemas["VariantKind"];
export type ReferenceSlot = Schemas["ReferenceSlot"];

export type SectionKey =
  | "identity"
  | "personality"
  | "dimensions"
  | "psychology"
  | "purpose"
  | "appearance"
  | "voice";

export type Values = Record<string, unknown>;

export interface Option {
  value: string;
  label: string;
}

export interface FieldSpec {
  key: string;
  label: string;
  kind: "text" | "long" | "list" | "select" | "number" | "check";
  options?: Option[];
  hint?: string;
  required?: boolean;
  wide?: boolean;
}

export function humanize(value: string): string {
  const text = value.replaceAll("_", " ");
  return text.charAt(0).toUpperCase() + text.slice(1);
}

export function options(...values: string[]): Option[] {
  return values.map((value) => ({ value, label: humanize(value) }));
}

const text = (key: string, label: string, hint?: string): FieldSpec => ({ key, label, hint, kind: "text" });
const long = (key: string, label: string, hint?: string): FieldSpec => ({ key, label, hint, kind: "long", wide: true });
const list = (key: string, label: string, hint?: string): FieldSpec => ({ key, label, hint, kind: "list" });
const select = (key: string, label: string, values: Option[]): FieldSpec => ({ key, label, kind: "select", options: values });

export const SECTION_FIELDS: Record<Exclude<SectionKey, "dimensions">, FieldSpec[]> = {
  identity: [
    select("character_type", "Role in the story", [
      ...options("protagonist", "antagonist", "supporting", "side", "background", "villain", "antihero", "mentor", "companion", "love_interest", "rival", "historical_figure", "mythological", "creature"),
      { value: "custom", label: "Your own type" },
    ]),
    text("custom_type", "Name of your own type"),
    select("nature", "Nature", options("realistic", "fictional", "supernatural", "robotic", "extraterrestrial", "hybrid")),
    text("species_note", "Species"),
    text("age", "Age"),
    text("apparent_age", "Apparent age"),
    text("gender_identity", "Gender identity"),
    text("occupation", "Occupation"),
    list("alternative_names", "Other names"),
    list("titles", "Titles"),
    long("origin", "Origin"),
  ],
  personality: [
    long("core_personality", "Core personality"),
    list("strengths", "Strengths"),
    list("weaknesses", "Weaknesses"),
    list("fears", "Fears"),
    list("desires", "Desires"),
    list("ambitions", "Ambitions"),
    list("insecurities", "Insecurities"),
    list("habits", "Habits"),
    list("emotional_triggers", "Emotional triggers"),
    list("beliefs", "Beliefs"),
    list("moral_values", "Moral values"),
    list("contradictions", "Contradictions", "Deliberate ones. The Identity Guardian will not flag these."),
    list("secrets", "Secrets"),
  ],
  psychology: [
    long("childhood_experiences", "Childhood"),
    long("traumatic_experiences", "Trauma"),
    list("emotional_wounds", "Emotional wounds"),
    list("motivations", "Motivations"),
    list("internal_conflicts", "Inner conflicts"),
    list("external_conflicts", "Outer conflicts"),
    long("attachment_patterns", "How they attach to people"),
    long("personal_philosophy", "Personal philosophy"),
  ],
  purpose: [
    long("central_motivation", "Central motivation"),
    long("personal_goal", "Personal goal"),
    long("long_term_ambition", "Long-term ambition"),
    long("main_obstacle", "Main obstacle"),
    long("character_flaw", "Flaw"),
    long("stands_to_lose", "What they stand to lose"),
    long("must_learn", "What they must learn"),
    long("narrative_purpose", "Why the story needs them"),
  ],
  appearance: [
    long("face", "Face"),
    text("eyes", "Eyes"),
    text("hair", "Hair"),
    text("skin", "Skin"),
    text("body_type", "Build"),
    text("height", "Height"),
    text("posture", "Posture"),
    long("clothing", "Clothing"),
    list("accessories", "Accessories"),
    list("distinctive_features", "Distinctive features"),
    list("scars_and_markings", "Scars and markings"),
    list("expressions", "Expressions"),
    select("art_style", "Art style", [
      ...options("anime", "manga", "realistic", "cinematic"),
      { value: "3d_animation", label: "3D animation" },
      ...options("comic_book", "fantasy_illustration", "science_fiction", "stylized_original"),
    ]),
    long("aesthetic", "Visual aesthetic"),
    long("art_direction", "Art direction"),
  ],
  voice: [
    long("communication_style", "How they communicate"),
    long("vocabulary", "Vocabulary"),
    long("sentence_structure", "Sentence structure"),
    text("rhythm", "Rhythm"),
    text("formality", "Formality"),
    text("humour", "Humour"),
    long("emotional_expression", "How feeling shows"),
    list("favourite_expressions", "Favourite expressions"),
    list("verbal_habits", "Verbal habits"),
    list("dialogue_restrictions", "Would never say"),
  ],
};

export const DIMENSIONS: [string, string, string][] = [
  ["emotional_intelligence", "Oblivious", "Perceptive"],
  ["confidence", "Doubtful", "Certain"],
  ["empathy", "Detached", "Feels it all"],
  ["aggression", "Gentle", "Violent"],
  ["patience", "Restless", "Unhurried"],
  ["trust", "Guarded", "Open"],
  ["ambition", "Content", "Driven"],
  ["self_control", "Impulsive", "Restrained"],
  ["social_behaviour", "Solitary", "Gregarious"],
  ["risk_tolerance", "Cautious", "Reckless"],
  ["moral_flexibility", "Principled", "Pragmatic"],
];

export const TRUTH: Record<TruthStatus, { label: string; detail: string; color: string; line: string }> = {
  canon: { label: "Canon", detail: "It happened", color: "#f4f6fb", line: "solid" },
  belief: { label: "Belief", detail: "They think so", color: "#8fb4ff", line: "dashed" },
  false_memory: { label: "False memory", detail: "They are wrong", color: "#ff6b7d", line: "dotted" },
  secret: { label: "Secret", detail: "True and hidden", color: "#f5b454", line: "double" },
  ai_suggestion: { label: "AI suggestion", detail: "Not approved", color: "#a08bff", line: "dotted" },
  unverified: { label: "Unverified", detail: "Undecided", color: "#727b94", line: "dashed" },
};

export const ANSWER_LABELS: Record<string, string> = {
  fact: "Established",
  belief: "They believe",
  secret: "Secret",
  history: "History",
  ai_suggestion: "AI inference",
  unapproved: "Not approved yet",
};

export const VARIANT_KINDS = options("alternate_universe", "future", "younger", "corrupted", "alternate_personality", "visual", "custom");

export const MEMORY_CATEGORIES = options("childhood", "family", "relationship", "life_event", "defining_experience", "achievement", "failure", "secret", "promise", "unresolved_conflict", "conversation", "turning_point");

export function assetUrl(universeId: string, assetId: string): string {
  return `/api/architect/universes/${universeId}/assets/${assetId}/content`;
}

/** Drops empty text so untouched fields stay absent instead of being stored blank. */
export function compact(values: Values): Values {
  return Object.fromEntries(
    Object.entries(values)
      .map(([key, value]) => [key, typeof value === "string" ? value.trim() || null : value])
      .filter(([, value]) => value !== undefined),
  );
}
