import { useId } from "react";
import { formats, structures, styles, type Item, type World } from "./book";

export function Field({
  label,
  value,
  onChange,
  options,
  large = false,
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
  options?: string[];
  large?: boolean;
}) {
  const id = useId();
  return (
    <label>
      {label}
      {large ? (
        <textarea
          rows={3}
          value={value}
          onChange={(e) => onChange(e.target.value)}
        />
      ) : (
        <input
          list={options ? id : undefined}
          value={value}
          onChange={(e) => onChange(e.target.value)}
        />
      )}
      {options && (
        <datalist id={id}>
          {options.map((x) => (
            <option key={x} value={x} />
          ))}
        </datalist>
      )}
    </label>
  );
}
export type FormProps = {
  item: Item;
  update: (item: Item) => void;
  world: World;
  items: Item[];
};
export function Connections({ item: i, update, world, items }: FormProps) {
  const groups = {
    characters: "Cast",
    locations: "Places",
    events: "History",
    links: "Continuity links",
  };
  return (
    <div className="ns-fields">
      {(Object.keys(groups) as (keyof typeof groups)[]).map((key) => {
        const options =
          key === "links"
            ? items
                .filter((j) => j.id !== i.id && j.kind !== "brief")
                .map((j) => ({ id: j.id, name: j.title }))
            : world.entities.filter((e) =>
                key === "characters"
                  ? e.entity_type === "character"
                  : key === "events"
                    ? e.entity_type === "historical_event"
                    : ["location", "region", "world", "continent"].includes(
                        e.entity_type,
                      ),
              );
        const ids = i[key] || [];
        if (!options.length && !ids.length) return null;
        return (
          <div key={key}>
            <label>
              {groups[key]}
              <select
                value=""
                onChange={(e) =>
                  update({ ...i, [key]: [...ids, e.target.value] })
                }
              >
                <option value="" disabled>
                  Add {groups[key].toLowerCase()}…
                </option>
                {options
                  .filter((x) => !ids.includes(x.id))
                  .map((x) => (
                    <option key={x.id} value={x.id}>
                      {x.name}
                    </option>
                  ))}
              </select>
            </label>
            {ids.map((id) => (
              <button
                type="button"
                key={id}
                onClick={() =>
                  update({ ...i, [key]: ids.filter((x) => x !== id) })
                }
              >
                {options.find((x) => x.id === id)?.name || "Unavailable"} ×
              </button>
            ))}
          </div>
        );
      })}
    </div>
  );
}
export function Brief(props: FormProps & { step?: number }) {
  const { item: i, update, world, step } = props,
    s = i.settings!;
  function setting(
    key: keyof typeof s,
    label: string,
    options?: string[],
    large = false,
  ) {
    return (
      <Field
        key={key}
        label={label}
        options={options}
        large={large}
        value={String(s[key] || "")}
        onChange={(v) => update({ ...i, settings: { ...s, [key]: v } })}
      />
    );
  }
  return (
    <>
      {(!step || step === 1) && (
        <>
          <div className="ns-fields">
            <Field
              label="Story title"
              value={i.title}
              onChange={(title) => update({ ...i, title })}
            />
            {setting("subtitle", "Subtitle")}
            {setting("format", "Format · choose or invent", formats)}
            {setting("language", "Language")}
            {setting("genre", "Genre")}
            {setting("subgenre", "Subgenre")}
            {setting("tone", "Narrative tone")}
            {setting("audience", "Target audience")}
          </div>
          {setting("idea", "Starting idea or scene", undefined, true)}
          {setting("logline", "Logline")}
          <Field
            label="Synopsis"
            value={i.body}
            large
            onChange={(body) => update({ ...i, body })}
          />
        </>
      )}
      {(!step || step === 2) && (
        <>
          <div className="ns-fields">
            {setting("theme", "Central theme")}
            <Field
              label="Main conflict"
              value={i.conflict}
              onChange={(conflict) => update({ ...i, conflict })}
            />
            <Field
              label="Emotional direction"
              value={i.emotion}
              onChange={(emotion) => update({ ...i, emotion })}
            />
            {setting("experience", "Audience experience")}
            {setting("inspiration", "Creative inspiration")}
            {setting("originality", "Originality notes")}
            {setting("configuration", "Configuration", [
              "Standalone",
              "Connected universe",
              "Sequel",
              "Prequel",
              "Spin-off",
              "Anthology entry",
              "Alternate timeline",
              "Episodic",
              "Custom",
            ])}
            {setting("structure", "Narrative structure", structures)}
            <label>
              Context budget · approximate tokens
              <input
                type="number"
                min={2000}
                max={24000}
                value={s.context_tokens}
                onChange={(e) =>
                  update({
                    ...i,
                    settings: { ...s, context_tokens: Number(e.target.value) },
                  })
                }
              />
            </label>
            {(world.relations.length > 0 || s.relationship_id) && (
              <label>
                Starting relationship
                <select
                  value={s.relationship_id || ""}
                  onChange={(e) =>
                    update({
                      ...i,
                      settings: {
                        ...s,
                        relationship_id: e.target.value || null,
                      },
                    })
                  }
                >
                  <option value="">None</option>
                  {s.relationship_id &&
                    !world.relations.some(
                      (x) => x.id === s.relationship_id,
                    ) && (
                      <option disabled value={s.relationship_id}>
                        Unavailable — choose None or a replacement
                      </option>
                    )}
                  {world.relations.map((x) => (
                    <option key={x.id} value={x.id}>
                      {x.name}
                    </option>
                  ))}
                </select>
              </label>
            )}
          </div>
          <Connections {...props} />
        </>
      )}
    </>
  );
}
export function Details(props: FormProps) {
  const { item: i, items, update } = props;
  const field = (key: keyof Item, label: string, large = false) => (
    <Field
      key={key}
      label={label}
      value={String(i[key] || "")}
      large={large}
      onChange={(v) => update({ ...i, [key]: v })}
    />
  );
  return (
    <>
      <div className="ns-fields">
        <Field
          label="Type · choose or invent"
          options={styles[i.kind]}
          value={i.style}
          onChange={(style) => update({ ...i, style })}
        />
        {["chapter", "scene", "plot"].includes(i.kind) && (
          <label>
            {i.kind === "plot" ? "Parent thread" : "Inside"}
            <select
              value={i.parent_id || ""}
              onChange={(e) =>
                update({ ...i, parent_id: e.target.value || null })
              }
            >
              <option value="">Top level</option>
              {items
                .filter(
                  (j) =>
                    j.kind === (i.kind === "plot" ? "plot" : "chapter") &&
                    j.id !== i.id,
                )
                .map((j) => (
                  <option key={j.id} value={j.id}>
                    {j.title}
                  </option>
                ))}
            </select>
          </label>
        )}
        {field(
          "objective",
          i.kind === "plot" ? "Objective" : "Narrative purpose",
        )}
        {field("conflict", "Conflict")}
        {field("emotion", "Emotional direction")}
        {field("description", "Description")}
        {i.kind === "plot" && (
          <>
            {field("opening", "Beginning state")}
            {field("turns", "Turning points")}
            {field("resolution", "Resolution")}
            {field("consequences", "Consequences")}
          </>
        )}
        {i.kind !== "timeline" && (
          <>
            <label>
              Timeline
              <select
                value={i.timeline_id || ""}
                onChange={(e) =>
                  update({ ...i, timeline_id: e.target.value || null })
                }
              >
                <option value="">Main chronology</option>
                {items
                  .filter((j) => j.kind === "timeline")
                  .map((j) => (
                    <option key={j.id} value={j.id}>
                      {j.title}
                    </option>
                  ))}
              </select>
            </label>
            <label>
              Chronological position
              <input
                type="number"
                value={i.moment ?? ""}
                onChange={(e) =>
                  update({
                    ...i,
                    moment:
                      e.target.value === "" ? null : Number(e.target.value),
                  })
                }
              />
            </label>
            {field("time", props.world.calendar + " · date or time")}
            {field("perspective", "Point of view")}
          </>
        )}
        {i.kind === "scene" && (
          <>
            {field("actions", "Actions")}
            {field("revelations", "Revelations")}
          </>
        )}
        {field("continuity", "Continuity notes")}
        {field("intentional", "Intentional contradiction or mystery")}
      </div>
      <Connections {...props} />
      {i.kind === "scene" && field("dialogue", "Dialogue", true)}
    </>
  );
}
