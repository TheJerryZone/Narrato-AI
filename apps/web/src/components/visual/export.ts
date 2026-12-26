import { architectFetch } from "../architect/architect-client";
import { image, type Desk, type Schema, type Page, cast } from "./board";
import { newLayer, newPage, slices } from "./layout";
import { paint, wrapText } from "./draw";

export const targets = [
  "Full project",
  "All pages",
  "Current page",
  "Vertical episode",
  "Storyboard",
  "Individual panel",
  "Character sheet",
  "Asset collection",
] as const;
export type Target = (typeof targets)[number];
export type Format = "PNG" | "JPEG" | "PDF";
function encode(canvas: HTMLCanvasElement, format: Format) {
  return new Promise<Blob>((resolve, reject) =>
    canvas.toBlob(
      (blob) =>
        blob
          ? resolve(blob)
          : reject(
              Error(
                "Canvas exceeds the browser limit. Try a smaller export scale.",
              ),
            ),
      format === "JPEG" ? "image/jpeg" : "image/png",
      0.96,
    ),
  );
}
const number = (i: number) => String(i + 1).padStart(3, "0");
export async function output(
  d: Desk,
  target: Target,
  format: Format,
  scale: number,
  character: string,
  slice: number,
) {
  await document.fonts.ready;
  const { board: b, world } = d;
  const canvas = document.createElement("canvas");
  const files: Record<string, Uint8Array> = {};
  const pdf =
    format === "PDF" && target !== "Asset collection"
      ? await (await import("pdf-lib")).PDFDocument.create()
      : null;
  let bytes = 0;
  function add(name: string, data: Uint8Array) {
    bytes += data.length;
    if (bytes > 350 * 1024 * 1024)
      throw Error("Package exceeds 350 MiB. Export in smaller batches.");
    files[name] = data;
  }
  async function collect(name: string) {
    const blob = await encode(canvas, format);
    const data = new Uint8Array(await blob.arrayBuffer());
    if (pdf) {
      bytes += data.length;
      if (bytes > 200 * 1024 * 1024)
        throw Error("PDF too large. Reduce scale or export individual pages.");
      const embedded = await pdf.embedPng(data);
      const page = pdf.addPage([
        (canvas.width / scale) * 0.75,
        (canvas.height / scale) * 0.75,
      ]);
      page.drawImage(embedded, {
        x: 0,
        y: 0,
        width: page.getWidth(),
        height: page.getHeight(),
      });
    } else add(name + (format === "JPEG" ? ".jpg" : ".png"), data);
  }
  async function render(page: Page, name: string) {
    if (!page.layers.some((l) => !l.hidden))
      throw Error(`${page.title} has no visible layers.`);
    for (const [i, tile] of slices(
      page.height,
      page.vertical ? slice : page.height,
    ).entries()) {
      if (page.width * tile.height * scale ** 2 > 32000000)
        throw Error("This sheet exceeds 32 megapixels. Reduce the scale.");
      await paint(canvas, page, b, world, scale, tile.y, tile.height, true);
      await collect(name + (page.vertical ? `-${number(i)}` : ""));
    }
  }
  async function source(id: string) {
    const res = await fetch(image(world, id));
    if (!res.ok) throw Error("Missing or unavailable artwork.");
    return res.blob();
  }
  if (target === "Individual panel") {
    const id = d.panel?.asset_id;
    if (!id) throw Error("Select a panel with artwork first.");
    const bitmap = await createImageBitmap(await source(id));
    try {
      if (bitmap.width * bitmap.height * scale ** 2 > 32000000)
        throw Error("Image too large for the selected scale.");
      canvas.width = bitmap.width * scale;
      canvas.height = bitmap.height * scale;
      const ctx = canvas.getContext("2d")!;
      if (format === "JPEG") {
        ctx.fillStyle = "white";
        ctx.fillRect(0, 0, canvas.width, canvas.height);
      }
      ctx.drawImage(bitmap, 0, 0, canvas.width, canvas.height);
      await collect("panel");
    } finally {
      bitmap.close();
    }
  }
  if (target === "Character sheet") {
    if (!character) throw Error("Choose a character.");
    const person = await architectFetch<Schema["CharacterDossier"]>(
      `universes/${world.id}/characters/${character}`,
    );
    const refs = person.references.filter((x) => x.approved);
    if (!refs.length)
      throw Error("No approved visual references for this character.");
    for (const [i, r] of refs.entries()) {
      const p = newPage(false, i);
      p.layers = [
        newLayer(p, "art", {
          asset_id: r.asset_id,
          x: 40,
          y: 40,
          w: 1120,
          h: 1300,
          fit: "contain",
          border: 0,
        }),
        newLayer(p, "caption", {
          x: 40,
          y: 1340,
          w: 1120,
          h: 320,
          text: `${person.entity.name} · ${r.slot}\n${r.look_label || ""}`,
          size: 30,
          border: 0,
        }),
      ];
      await render(p, "sheet-" + number(i));
    }
  }
  if (target === "Current page" || target === "Vertical episode") {
    if (!d.page || d.page.vertical !== (target === "Vertical episode"))
      throw Error("Choose a matching sheet.");
    await render(d.page, "sheet");
  }
  if (target === "All pages" || target === "Full project") {
    for (const [i, page] of b.pages.entries())
      await render(page, `${number(i)}-${page.vertical ? "episode" : "page"}`);
  }
  if (target === "Storyboard" || target === "Full project") {
    for (const [i, panel] of b.panels.entries()) {
      const scene = b.scenes.find((s) => s.id === panel.scene_id)!;
      const lines = [
        `${number(i)}  /  ${scene.title}  /  ${panel.title}`,
        `${panel.angle} · ${panel.distance}`,
        panel.description,
        panel.cast
          .map((c) =>
            [
              cast(world).find((x) => x.id === c.character_id)?.name,
              c.position,
              c.expression,
              c.gesture,
              c.costume,
            ]
              .filter(Boolean)
              .join(" · "),
          )
          .join("\n"),
        panel.background,
        panel.lighting,
        panel.emotion,
        panel.dialogue,
        panel.narration,
        panel.effects,
        panel.transition,
        panel.pacing,
        panel.arrangement,
      ]
        .filter(Boolean)
        .join("\n");
      const page = newPage(false, i);
      if (panel.asset_id)
        page.layers = [
          newLayer(page, "art", {
            asset_id: panel.asset_id,
            x: 50,
            y: 50,
            w: 1100,
            h: 780,
            fit: "contain",
            border: 0,
          }),
        ];
      const ctx = canvas.getContext("2d")!;
      ctx.font = "30px sans-serif";
      const wrapped = wrapText(ctx, lines, 1080);
      for (let j = 0; j < wrapped.length; j += 21) {
        await paint(canvas, page, b, world, scale, 0, page.height, true);
        const pen = canvas.getContext("2d")!;
        pen.font = "30px sans-serif";
        pen.fillStyle = "#181622";
        wrapped
          .slice(j, j + 21)
          .forEach((line, n) => pen.fillText(line, 54, 890 + n * 37));
        await collect(`shot-${number(i)}-${number(j / 21)}`);
      }
    }
  }
  if (pdf) {
    if (!pdf.getPageCount()) throw Error("Nothing to export for this target.");
    add("production.pdf", await pdf.save());
  }
  if (target === "Full project" || target === "Asset collection") {
    const ids = new Set([
      ...b.direction.references,
      ...b.panels.flatMap((p) => [p.asset_id, ...p.references]),
      ...b.pages.flatMap((p) => p.layers.map((l) => l.asset_id)),
      ...b.vault.flatMap((a) => [a.asset_id, a.replaces]),
    ]);
    for (const id of new Set(b.looks.map((l) => l.character_id))) {
      const dossier = await architectFetch<Schema["CharacterDossier"]>(
        `universes/${world.id}/characters/${id}`,
      );
      for (const ref of dossier.references)
        if (ref.approved && b.looks.some((l) => l.references.includes(ref.id)))
          ids.add(ref.asset_id);
    }
    const optional = new Set(
      d.studio.jobs.flatMap((j) =>
        j.result_id && !ids.has(j.result_id) ? [j.result_id] : [],
      ),
    );
    for (const id of [...ids, ...optional]) {
      if (!id) continue;
      const res = await fetch(image(world, id));
      if (optional.has(id) && res.status === 404) continue;
      if (!res.ok) throw Error("Missing or unavailable artwork.");
      ids.add(id);
      const blob = await res.blob();
      const ext = blob.type.split("/")[1];
      if (!["jpeg", "webp", "gif", "png"].includes(ext))
        throw Error("Invalid image response");
      add(`assets/${id}.${ext}`, new Uint8Array(await blob.arrayBuffer()));
    }
    if (target === "Full project")
      add(
        "production.json",
        new TextEncoder().encode(
          JSON.stringify(
            {
              project: d.studio.project,
              board: b,
              approvals: d.studio.approvals,
              assets: d.assets.filter((a) => ids.has(a.id)),
            },
            null,
            2,
          ),
        ),
      );
  }
  const entries = Object.entries(files);
  if (!entries.length) throw Error("Nothing to export for this target.");
  if (
    entries.length === 1 &&
    target !== "Full project" &&
    target !== "Asset collection"
  ) {
    const [name, data] = entries[0];
    return {
      filename: name,
      blob: new Blob([new Uint8Array(data)], {
        type:
          format === "PDF"
            ? "application/pdf"
            : format === "JPEG"
              ? "image/jpeg"
              : "image/png",
      }),
    };
  }
  const { zipSync } = await import("fflate");
  return {
    filename: "production.zip",
    blob: new Blob([new Uint8Array(zipSync(files, { level: 0 }))], {
      type: "application/zip",
    }),
  };
}
