import type { components } from "@narrato/contracts";
export type Schema = components["schemas"];
export type World = {
  id: string;
  name: string;
  calendar: string;
  entities: Pick<
    Schema["EntityRead"],
    "id" | "name" | "entity_type" | "sort_key" | "display_date"
  >[];
  relations: { id: string; name: string }[];
  ai: boolean;
  can: { edit: boolean; review: boolean; approve: boolean; create: boolean };
};
export type Item = Schema["Section"] & { id: string };
export type Kind = Item["kind"];
export type Book = Omit<Schema["Studio"], "items"> & { items: Item[] };
export type Command = Omit<
  Schema["Change"],
  "expected_version" | "branch_id" | "note"
> & { note?: string };
export type Task = Schema["WritingRequest"]["task"];
export type Write = Pick<
  Schema["WritingRequest"],
  "task" | "direction" | "style"
> & { start?: number; selection?: string };
export const formats = [
  "Short story",
  "Novel",
  "Novella",
  "Screenplay",
  "Anime",
  "Manga",
  "Comic book",
  "Webtoon",
  "Interactive fiction",
  "Game narrative",
  "Episodic series",
  "Anthology",
  "Multi-season series",
  "Experimental",
];
export const structures = [
  "Three acts",
  "Five acts",
  "Hero’s journey",
  "Save the Cat",
  "Kishōtenketsu",
  "Nonlinear",
  "Multiple timelines",
  "Mystery",
  "Episodic",
  "Character-driven",
  "Experimental",
  "Custom",
];
export const outlines: Record<string, string[]> = {
  "Three acts": ["Setup", "Confrontation", "Resolution"],
  "Five acts": [
    "Exposition",
    "Rising action",
    "Climax",
    "Falling action",
    "Denouement",
  ],
  "Hero’s journey": [
    "Ordinary world",
    "Call",
    "Refusal",
    "Mentor",
    "Threshold",
    "Tests and allies",
    "Approach",
    "Ordeal",
    "Reward",
    "Return",
    "Transformation",
    "Homecoming",
  ],
  "Save the Cat": [
    "Opening image",
    "Theme",
    "Setup",
    "Catalyst",
    "Debate",
    "Second act",
    "Secondary thread",
    "Promise of the premise",
    "Midpoint",
    "Pressure",
    "All is lost",
    "Dark night",
    "Third act",
    "Finale",
    "Final image",
  ],
  Kishōtenketsu: [
    "Ki · Introduction",
    "Shō · Development",
    "Ten · Turn",
    "Ketsu · Reconciliation",
  ],
  Nonlinear: ["Aftermath", "Earlier cause", "Convergence"],
  "Multiple timelines": ["Past", "Present", "Crossing"],
  Mystery: ["Disturbance", "Clues", "False solution", "Reveal", "Consequences"],
  Episodic: ["Cold open", "Episode conflict", "Reversal", "Payoff", "Tag"],
  "Character-driven": ["Want", "Wound", "Choice", "Cost", "New self"],
  Experimental: ["Fragment", "Echo", "Variation"],
};
export const styles: Record<Kind, string[]> = {
  brief: [],
  chapter: ["Chapter", "Book", "Part", "Act", "Episode", "Sequence", "Section"],
  scene: [
    "Linear",
    "Flashback",
    "Flash-forward",
    "Parallel",
    "Nonlinear",
    "Alternate reality",
  ],
  beat: [
    "Opening",
    "Inciting incident",
    "Main conflict",
    "Rising action",
    "Turning point",
    "Midpoint",
    "Climax",
    "Resolution",
    "Epilogue",
  ],
  plot: [
    "Main plot",
    "Subplot",
    "Parallel",
    "Character arc",
    "Political conflict",
    "Romance",
    "Mystery",
    "Revenge",
    "Personal conflict",
    "Historical conflict",
  ],
  timeline: ["Linear", "Nonlinear", "Parallel", "Alternate reality"],
  ending: [
    "Happy",
    "Tragic",
    "Bittersweet",
    "Open",
    "Ambiguous",
    "Twist",
    "Cliffhanger",
    "Cyclical",
    "Multi-ending",
  ],
};
export function section(kind: Kind, title: string): Item {
  return {
    id: crypto.randomUUID(),
    kind,
    title,
    style: styles[kind][0] || "",
    body: "",
    time: "",
    perspective: "",
    description: "",
    objective: "",
    conflict: "",
    emotion: "",
    opening: "",
    turns: "",
    resolution: "",
    consequences: "",
    dialogue: "",
    actions: "",
    revelations: "",
    continuity: "",
    intentional: "",
    characters: [],
    events: [],
    locations: [],
    links: [],
    ...(kind === "brief"
      ? {
          settings: {
            format: "Novel",
            language: "English",
            structure: "Custom",
            configuration: "Standalone",
            genre: "",
            subgenre: "",
            subtitle: "",
            logline: "",
            tone: "",
            audience: "",
            theme: "",
            experience: "",
            inspiration: "",
            originality: "",
            idea: "",
            context_tokens: 8000,
          },
        }
      : {}),
  };
}
export function ordered(items: Item[], root?: string): Item[] {
  const children = new Map<string, Item[]>();
  for (const i of items) {
    const k = i.parent_id || "";
    const list = children.get(k) || [];
    list.push(i);
    children.set(k, list);
  }
  function walk(id: string): Item[] {
    return (children.get(id) || []).flatMap((i) => [i, ...walk(i.id)]);
  }
  return walk(root || "");
}
export function reorder(items: Item[], item: Item, dir: number) {
  const group = (i: Item) => (i.kind === "scene" ? "chapter" : i.kind);
  const peers = items.filter(
    (i) =>
      group(i) === group(item) &&
      (i.parent_id ?? null) === (item.parent_id ?? null),
  );
  const other = peers[peers.indexOf(item) + dir];
  if (!other) return null;
  return items.map((i) =>
    i.id === other.id ? item.id : i.id === item.id ? other.id : i.id,
  );
}
function continuationTitle(title: string, part: number) {
  return `${Array.from(title).slice(0, 220).join("")} · ${part}`;
}
export function importText(
  text: string,
  title: string,
  fountain = false,
): Item[] {
  const items: Item[] = [];
  let current: Item | undefined, parent: string | undefined;
  for (const line of text.replace(/\r\n?/g, "\n").split("\n")) {
    const heading = /^(#{1,6})\s+(.+)$/.exec(line);
    const forced = fountain ? /^\.([^\s.].*)$/.exec(line) : null;
    const scene =
      forced ||
      (heading && heading[1].length >= 3) ||
      /^(?:INT\.|EXT\.|INT\.\/EXT\.|SCENE\s+\d)/i.test(line);
    if (
      heading ||
      scene ||
      /^(chapter|episode|act|part|book)\s+\S+/i.test(line)
    ) {
      current = section(
        scene ? "scene" : "chapter",
        forced?.[1] || heading?.[2] || line,
      );
      if (scene) current.parent_id = parent;
      else parent = current.id;
      items.push(current);
    } else {
      if (!current) {
        current = section("chapter", title);
        items.push(current);
        parent = current.id;
      }
      current.body += line + "\n";
    }
  }
  return items.flatMap((item) => {
    const parts = [item];
    let current = item;
    const limit = 500_000;
    while (current.body.length > limit) {
      const newline = current.body.lastIndexOf("\n", limit - 1);
      let end = newline >= limit / 2 ? newline + 1 : limit;
      if (/[\uD800-\uDBFF]/.test(current.body[end - 1])) end--;
      const next = {
        ...item,
        id: crypto.randomUUID(),
        style:
          item.kind !== "chapter"
            ? item.style
            : current.body[end - 1] === "\n"
              ? "Continuation"
              : "Inline continuation",
        parent_id: item.kind === "chapter" ? item.id : item.parent_id,
        title: continuationTitle(item.title, parts.length + 1),
        body: current.body.slice(end),
      };
      current.body = current.body.slice(0, end);
      parts.push(next);
      current = next;
    }
    return parts;
  });
}
export function manuscript(
  items: Item[],
  format: "md" | "txt" | "fountain",
  chapter?: Item,
) {
  const group = chapter
    ? [chapter, ...ordered(items, chapter.id)]
    : ordered(items);
  const pages: Item[] = [];
  let part = 1;
  for (const page of group) {
    if (page.kind !== "chapter" && page.kind !== "scene") continue;
    const last = pages.at(-1);
    if (
      last &&
      page.kind === "chapter" &&
      (page.style === "Continuation" || page.style === "Inline continuation") &&
      page.parent_id === last.id &&
      page.title === continuationTitle(last.title, part + 1) &&
      !page.dialogue
    ) {
      part++;
      const paragraphBreak =
        page.style === "Continuation" &&
        last.body &&
        page.body &&
        !last.body.endsWith("\n") &&
        !page.body.startsWith("\n");
      last.body += (paragraphBreak ? "\n\n" : "") + page.body;
    } else {
      part = 1;
      pages.push({ ...page });
    }
  }
  return pages
    .map((i) => {
      const scene = i.kind === "scene";
      const heading =
        format === "md"
          ? scene
            ? "### "
            : "## "
          : format === "fountain"
            ? scene
              ? /^(INT\.|EXT\.)/i.test(i.title)
                ? ""
                : "."
              : "# "
            : "";
      return [heading + i.title, i.body, i.dialogue]
        .filter(Boolean)
        .join("\n\n");
    })
    .join("\n\n");
}
export function download(name: string, text: string) {
  const link = document.createElement("a");
  link.href = URL.createObjectURL(
    new Blob([text], { type: "text/plain;charset=utf-8" }),
  );
  link.download = name;
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
}
