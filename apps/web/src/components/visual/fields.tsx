import Image from "next/image";
import { useId } from "react";
import {
  image,
  type Asset,
  type Board,
  type Desk,
  type Direction,
  type World,
} from "./board";

export function Field({
  label,
  value,
  set,
  options,
  large = false,
}: {
  label: string;
  value: string;
  set: (v: string) => void;
  options?: string[];
  large?: boolean;
}) {
  const id = useId();
  return (
    <label>
      {label}
      {large ? (
        <textarea
          rows={4}
          value={value}
          onChange={(e) => set(e.target.value)}
        />
      ) : (
        <input
          value={value}
          list={options ? id : undefined}
          onChange={(e) => set(e.target.value)}
        />
      )}
      {options && (
        <datalist id={id}>
          {options.map((o) => (
            <option key={o} value={o} />
          ))}
        </datalist>
      )}
    </label>
  );
}
export function Select({
  label,
  value,
  set,
  items,
  empty,
}: {
  label: string;
  value?: string | null;
  set: (v: string) => void;
  items: { id: string; name: string }[];
  empty?: string;
}) {
  return (
    <label>
      {label}
      <select value={value || ""} onChange={(e) => set(e.target.value)}>
        {empty !== undefined && <option value="">{empty}</option>}
        {value && !items.some((i) => i.id === value) && (
          <option disabled value={value}>
            Unavailable
          </option>
        )}
        {items.map((o) => (
          <option key={o.id} value={o.id}>
            {o.name}
          </option>
        ))}
      </select>
    </label>
  );
}
export function Choices({
  label,
  value,
  set,
  list,
}: {
  label: string;
  value: string;
  set: (v: string) => void;
  list: string[];
}) {
  return (
    <Select
      label={label}
      value={value}
      set={set}
      items={list.map((id) => ({ id, name: id }))}
    />
  );
}
export function NumberField({
  label,
  value,
  set,
  min,
  max,
}: {
  label: string;
  value?: number | null;
  set: (n: number | null) => void;
  min?: number;
  max?: number;
}) {
  return (
    <label>
      {label}
      <input
        type="number"
        min={min}
        max={max}
        value={value ?? ""}
        onChange={(e) =>
          set(e.target.value === "" ? null : Number(e.target.value))
        }
      />
    </label>
  );
}
export function Picture({
  world,
  id,
  alt,
}: {
  world: World;
  id?: string | null;
  alt: string;
}) {
  return id ? (
    <Image
      unoptimized
      width={800}
      height={600}
      style={{ height: "auto" }}
      src={image(world, id)}
      alt={alt}
      loading="lazy"
    />
  ) : (
    <div className="vp-emptyart">
      <span>{alt}</span>
    </div>
  );
}
export function assetOptions(assets: Asset[]) {
  return assets.map((a) => ({
    id: a.id,
    name: a.title || a.original_filename,
  }));
}
export function ImageSelect({
  d,
  value,
  set,
  label,
}: {
  d: Desk;
  value?: string | null;
  set: (id: string | null) => void;
  label: string;
}) {
  return (
    <Select
      label={label}
      value={value}
      items={assetOptions(d.assets)}
      set={(v) => set(v || null)}
      empty="No artwork"
    />
  );
}
export function Refs({
  d,
  ids,
  set,
  max = 6,
}: {
  d: Desk;
  ids: string[];
  set: (v: string[]) => void;
  max?: number;
}) {
  return (
    <>
      <div className="vp-tools">
        {ids.map((id) => (
          <button key={id} onClick={() => set(ids.filter((i) => i !== id))}>
            × {d.assets.find((a) => a.id === id)?.title || "Missing image"}
          </button>
        ))}
      </div>
      {ids.length < max && (
        <Select
          label="Add reference"
          items={assetOptions(d.assets.filter((a) => !ids.includes(a.id)))}
          empty="Choose artwork…"
          set={(id) => {
            if (id) set([...ids, id]);
          }}
        />
      )}
    </>
  );
}
export function Upload({ d, set }: { d: Desk; set?: (id: string) => void }) {
  return d.upload ? (
    <label className="vp-upload">
      Upload artwork · PNG, JPEG, WebP, GIF · 10 MiB
      <input
        type="file"
        disabled={d.busy}
        accept="image/png,image/jpeg,image/gif,image/webp"
        onChange={(e) => {
          const f = e.target.files?.[0];
          if (f) d.uploadFile(f, set);
          e.target.value = "";
        }}
      />
    </label>
  ) : (
    <p>Asset uploads require upload permission.</p>
  );
}
export function ProjectFields({
  b,
  update,
}: {
  b: Board;
  update: (b: Partial<Board>) => void;
}) {
  return (
    <div className="vp-fields">
      <Field
        label="Project title"
        value={b.title}
        set={(title) => update({ title })}
      />
      <Field
        label="Visual format"
        value={b.format}
        options={[
          "Manga",
          "Manhwa",
          "Manhua",
          "Webtoon",
          "Western comic",
          "Graphic novel",
          "Illustrated novel",
          "Children’s illustrated story",
          "Anime storyboard",
          "Cinematic storyboard",
          "Character concept art",
          "Visual short story",
          "Experimental",
        ]}
        set={(format) => update({ format })}
      />
      <Field
        label="Layout"
        value={b.layout}
        options={[
          "Manga pages",
          "Western comic pages",
          "Vertical webtoon",
          "Cinematic storyboard",
          "Full-page illustration",
          "Custom panels",
        ]}
        set={(layout) => update({ layout })}
      />
      <Field label="Genre" value={b.genre} set={(genre) => update({ genre })} />
      <Field
        label="Audience"
        value={b.audience}
        set={(audience) => update({ audience })}
      />
      <Field
        label="Language"
        value={b.language}
        set={(language) => update({ language })}
      />
      <Field
        label="Publication platform"
        value={b.platform}
        set={(platform) => update({ platform })}
      />
      <Field
        large
        label="Description"
        value={b.description}
        set={(description) => update({ description })}
      />
    </div>
  );
}
const styleFields = {
  style: "Art style",
  palette: "Color palette",
  line: "Line quality",
  lighting: "Lighting",
  rendering: "Rendering",
  atmosphere: "Atmosphere",
  design: "Character design",
  background: "Background aesthetic",
  composition: "Panel composition",
};
export function StyleFields({
  value,
  set,
}: {
  value: Direction;
  set: (x: Direction) => void;
}) {
  return (
    <div className="vp-fields">
      {(Object.keys(styleFields) as (keyof typeof styleFields)[]).map((k) => (
        <Field
          key={k}
          label={styleFields[k]}
          value={value[k]}
          set={(v) => set({ ...value, [k]: v })}
          options={
            k === "style"
              ? [
                  "Black-and-white manga",
                  "Full-color manga",
                  "Manhwa",
                  "Manhua",
                  "Western comic",
                  "Realistic illustration",
                  "Semi-realistic illustration",
                  "Anime-inspired",
                  "Cinematic concept art",
                  "Watercolor",
                  "Painterly",
                  "3D-inspired",
                  "Retro",
                  "Experimental",
                ]
              : undefined
          }
        />
      ))}
    </div>
  );
}
