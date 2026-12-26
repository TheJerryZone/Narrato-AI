import { useRouter } from "next/navigation";
import Link from "next/link";
import { useState, useEffect } from "react";
import { architectFetch } from "../architect/architect-client";
import {
  cast,
  locations,
  uid,
  replace,
  restorePart,
  type Desk,
  type Schema,
  type Look,
  type Board,
  type Asset,
} from "./board";
import {
  Field,
  NumberField,
  Select,
  ProjectFields,
  StyleFields,
  Upload,
  Refs,
  Picture,
  assetOptions,
} from "./fields";

export function ArtLab({ d }: { d: Desk }) {
  const [name, set] = useState("");
  const { board: b, change } = d;
  return (
    <div className="vp-split">
      <fieldset disabled={!d.edit} className="vp-form">
        <small>Creative brief</small>
        <ProjectFields b={b} update={change} />
        <h2>Visual language</h2>
        <StyleFields
          value={b.direction}
          set={(direction) => change({ direction })}
        />
        <Refs
          d={d}
          ids={b.direction.references}
          max={4}
          set={(references) =>
            change({ direction: { ...b.direction, references } })
          }
        />
        <Upload
          d={d}
          set={(id) => {
            if (b.direction.references.length < 4)
              change({
                direction: {
                  ...b.direction,
                  references: [...b.direction.references, id],
                },
              });
          }}
        />
      </fieldset>
      <aside>
        <small>Shared style profiles / {d.world.name}</small>
        <fieldset disabled={!d.edit}>
          <Field label="Profile name" value={name} set={set} />
          <button
            disabled={!name.trim()}
            onClick={() =>
              void d.action(async () => {
                await architectFetch(`universes/${d.world.id}/visual/styles`, {
                  method: "POST",
                  body: JSON.stringify({ title: name, direction: b.direction }),
                });
                set("");
              }, true)
            }
          >
            Store direction as profile
          </button>
          {d.studio.profiles.map((x) => (
            <div key={x.id} className="vp-note">
              <h3>{x.title}</h3>
              <p>
                {x.direction.style} / {x.direction.palette}
              </p>
              <button
                onClick={() =>
                  void d.action(async () => {
                    const live = await architectFetch<Asset[]>(
                      `universes/${d.world.id}/assets`,
                    );
                    const original = x.direction.references ?? [];
                    const references = original.filter((id) =>
                      live.some((a) => a.id === id),
                    );
                    if (
                      references.length !== original.length &&
                      !confirm(
                        "This profile includes unavailable images. Apply it without them?",
                      )
                    )
                      return;
                    change({ direction: { ...x.direction, references } });
                  })
                }
              >
                Apply profile
              </button>
            </div>
          ))}
        </fieldset>
        <div className="vp-grid">
          {b.direction.references.map((id) => (
            <Picture key={id} id={id} world={d.world} alt="Style reference" />
          ))}
        </div>
      </aside>
    </div>
  );
}
export function Locks({ d }: { d: Desk }) {
  const people = cast(d.world);
  const missing = new Set(
    d.board.looks
      .map((x) => x.character_id)
      .filter((k) => !people.some((x) => x.id === k)),
  );
  const [id, pick] = useState(people[0]?.id ?? "");
  const [person, set] = useState<Schema["CharacterDossier"] | null>(null),
    [error, fail] = useState("");
  useEffect(() => {
    let active = true;
    if (id)
      architectFetch<Schema["CharacterDossier"]>(
        `universes/${d.world.id}/characters/${id}`,
      )
        .then((x) => {
          if (active) set(x);
        })
        .catch(() => {
          if (active) fail("Unable to load character");
        });
    return () => {
      active = false;
    };
  }, [id, d.world.id]);
  const { board: b } = d;
  const refs =
    person?.references.filter(
      (r) => r.approved && d.assets.some((a) => a.id === r.asset_id),
    ) || [];
  function update(look: Look) {
    d.change({ looks: replace(b.looks, look) });
  }
  return (
    <div className="vp-split">
      <section>
        <Select
          value={id}
          set={(v) => {
            pick(v);
            set(null);
            fail("");
          }}
          label="Character"
          items={people}
        />
        {Array.from(missing).map((key) => (
          <div className="vp-note" key={key}>
            <p>
              Removed character ·{" "}
              {d.board.looks
                .filter((x) => x.character_id === key)
                .map((x) => x.label)
                .join(", ")}
            </p>
            {d.edit && (
              <button
                onClick={() =>
                  d.change({
                    looks: b.looks.filter((x) => x.character_id !== key),
                    panels: b.panels.map((p) => ({
                      ...p,
                      cast: p.cast.filter((c) => c.character_id !== key),
                    })),
                    vault: b.vault.map((a) =>
                      a.character_id === key ? { ...a, character_id: null } : a,
                    ),
                  })
                }
              >
                Clear removed character from production
              </button>
            )}
          </div>
        ))}
        {!id ? (
          <Link href={`/universes/${d.world.id}/characters`}>
            Create your cast first →
          </Link>
        ) : (
          <Link href={`/universes/${d.world.id}/characters/${id}`}>
            Manage and approve references in Visual Lab →
          </Link>
        )}
        {error && <p role="alert">{error}</p>}
        {person && (
          <>
            <p>{person.profile.identity.species_note}</p>
            {Object.entries(person.profile.appearance)
              .filter(([, v]) => v != null && String(v))
              .map(([k, v]) => (
                <p key={k}>
                  <b>{k.replaceAll("_", " ")}:</b> {String(v)}
                </p>
              ))}
            <h3>Approved references</h3>
            <div className="vp-grid">
              {refs.map((r) => (
                <figure key={r.id}>
                  <Picture world={d.world} id={r.asset_id} alt={r.slot} />
                  <figcaption>
                    {r.slot} · {r.look_label || r.description}
                  </figcaption>
                </figure>
              ))}
            </div>
            {!refs.length && (
              <p>
                No approved images. Descriptions alone cannot guarantee visual
                consistency.
              </p>
            )}
          </>
        )}
      </section>
      <aside>
        <p>
          Scene time selects an inclusive range, then an undated default.
          Explicit panel overrides take priority. Without a selection, the
          generator uses available unlabelled primary, face and full-body
          references.
        </p>
        <fieldset disabled={!id || !d.edit}>
          <button
            className="vp-main"
            onClick={() =>
              d.change({
                looks: [
                  ...b.looks,
                  {
                    id: uid(),
                    character_id: id,
                    label: "New appearance",
                    references: [],
                    rules: "",
                  },
                ],
              })
            }
          >
            + Appearance
          </button>
          {b.looks
            .filter((r) => r.character_id === id)
            .map((r) => (
              <div key={r.id} className="vp-note">
                <Field
                  label="Appearance"
                  value={r.label}
                  set={(label) => update({ ...r, label })}
                />
                <div className="vp-fields">
                  <NumberField
                    label="From"
                    value={r.start}
                    set={(start) => update({ ...r, start })}
                  />
                  <NumberField
                    label="Through"
                    value={r.end}
                    set={(end) => update({ ...r, end })}
                  />
                </div>
                <Field
                  large
                  label="Visual rules"
                  value={r.rules}
                  set={(rules) => update({ ...r, rules })}
                />
                {refs.map((x) => (
                  <label key={x.id}>
                    <input
                      type="checkbox"
                      checked={r.references.includes(x.id)}
                      onChange={(e) =>
                        update({
                          ...r,
                          references: e.target.checked
                            ? [...r.references, x.id]
                            : r.references.filter((k) => k !== x.id),
                        })
                      }
                    />
                    {x.slot} ·{" "}
                    {x.look_label || x.description || x.id.slice(0, 6)}
                  </label>
                ))}
                {r.references
                  .filter((k) => !refs.some((x) => x.id === k))
                  .map((k) => (
                    <button
                      key={k}
                      onClick={() =>
                        update({
                          ...r,
                          references: r.references.filter((v) => v !== k),
                        })
                      }
                    >
                      Remove unavailable reference
                    </button>
                  ))}
                <button
                  onClick={() =>
                    d.change({
                      looks: b.looks.filter((x) => x.id !== r.id),
                      panels: b.panels.map((p) => ({
                        ...p,
                        cast: p.cast.map((c) =>
                          c.look_id === r.id ? { ...c, look_id: null } : c,
                        ),
                      })),
                    })
                  }
                >
                  Remove appearance
                </button>
              </div>
            ))}
        </fieldset>
      </aside>
    </div>
  );
}
export function Vault({ d }: { d: Desk }) {
  const [query, filter] = useState(""),
    [id, pick] = useState(""),
    [local, only] = useState(false);
  const { board: b, assets } = d;
  const asset = assets.find((a) => a.id === id) ?? assets[0];
  const record = b.vault.find((v) => v.asset_id === asset?.id);
  function patch(delta: Partial<Schema["VaultEntry"]>) {
    if (!asset) return;
    const v = {
      ...(record ?? { asset_id: asset.id, category: "Artwork", notes: "" }),
      ...delta,
    };
    d.change({
      vault: [...b.vault.filter((x) => x.asset_id !== v.asset_id), v],
    });
  }
  const included = new Set([
    ...b.vault.map((x) => x.asset_id),
    ...b.panels.flatMap((p) => [p.asset_id, ...p.references]),
    ...b.pages.flatMap((p) => p.layers.map((l) => l.asset_id)),
    ...b.direction.references,
    ...d.studio.jobs.map((j) => j.result_id),
  ]);
  return (
    <div className="vp-split">
      <section>
        <Upload d={d} set={pick} />
        <Field label="Search vault" value={query} set={filter} />
        <label>
          <input
            type="checkbox"
            checked={local}
            onChange={(e) => only(e.target.checked)}
          />
          This project only
        </label>
        <div className="vp-grid">
          {assets
            .filter(
              (a) =>
                (!local || included.has(a.id)) &&
                [
                  a.title,
                  a.original_filename,
                  b.vault.find((v) => v.asset_id === a.id)?.category,
                ]
                  .join(" ")
                  .toLowerCase()
                  .includes(query.toLowerCase()),
            )
            .map((a) => (
              <button
                key={a.id}
                aria-pressed={a === asset}
                onClick={() => pick(a.id)}
              >
                <Picture world={d.world} id={a.id} alt={a.title} />
                {a.title}
              </button>
            ))}
        </div>
        {!assets.length && (
          <p>
            Upload artwork or approve a generated candidate to populate this
            universe’s library.
          </p>
        )}
        {b.vault
          .filter((v) => !assets.some((a) => a.id === v.asset_id))
          .map((v) => (
            <button
              key={v.asset_id}
              disabled={!d.edit}
              onClick={() =>
                d.change({ vault: b.vault.filter((x) => x !== v) })
              }
            >
              Remove missing entry
            </button>
          ))}
      </section>
      <aside>
        {asset && (
          <>
            <h3>{asset.title}</h3>
            <p>
              {asset.content_type} · {Math.ceil(asset.size_bytes / 1024)} KiB ·{" "}
              {asset.created_at.slice(0, 10)}
            </p>
            <fieldset disabled={!d.edit}>
              {!record && (
                <button onClick={() => patch({})}>Add to project</button>
              )}
              <Field
                label="Category"
                value={record?.category || ""}
                options={[
                  "Background",
                  "Location",
                  "Character",
                  "Prop",
                  "Equipment",
                  "Costume",
                  "Effect",
                  "Page composition",
                  "Art direction",
                  "Panel",
                  "Artwork",
                ]}
                set={(category) => patch({ category })}
              />
              <Field
                label="Asset notes"
                large
                value={record?.notes || ""}
                set={(notes) => patch({ notes })}
              />
              <Select
                label="Character"
                items={cast(d.world)}
                value={record?.character_id}
                empty="None"
                set={(v) => patch({ character_id: v || null })}
              />
              <Select
                label="Location"
                items={locations(d.world)}
                value={record?.location_id}
                empty="None"
                set={(v) => patch({ location_id: v || null })}
              />
              <Select
                label="Scene"
                items={b.scenes.map((x) => ({ id: x.id, name: x.title }))}
                value={record?.scene_id}
                empty="None"
                set={(v) => patch({ scene_id: v || null })}
              />
              <Select
                label="Previous asset version"
                items={assetOptions(assets.filter((a) => a !== asset))}
                value={record?.replaces}
                empty="First version"
                set={(v) => patch({ replaces: v || null })}
              />
              {record && (
                <button
                  onClick={() =>
                    d.change({ vault: b.vault.filter((x) => x !== record) })
                  }
                >
                  Unlink metadata
                </button>
              )}
            </fieldset>
          </>
        )}
        <h3>Compositions</h3>
        {b.pages.map((p) => (
          <button
            key={p.id}
            onClick={() => {
              d.choose(p.id);
              d.go(p.vertical ? "strip" : "canvas");
            }}
          >
            {p.title}
          </button>
        ))}
      </aside>
    </div>
  );
}
export function History({
  d,
  note,
  annotate,
}: {
  d: Desk;
  note: string;
  annotate: (v: string) => void;
}) {
  const router = useRouter();
  const [older, view] = useState<Board>();
  const { studio: s, board: b } = d;
  return (
    <div className="vp-split">
      <section>
        {d.edit && (
          <Field label="Note for next save" value={note} set={annotate} />
        )}
        {s.cuts.map((c) => (
          <div className="vp-row" key={c.version}>
            <small>v{c.version}</small>
            <span>
              {c.note} · {new Date(c.created_at).toLocaleString()}
            </span>
            <button
              onClick={() =>
                void d.action(async () =>
                  view(
                    await architectFetch<Board>(`${d.path}/cuts/${c.version}`),
                  ),
                )
              }
            >
              Inspect v{c.version}
            </button>
          </div>
        ))}
      </section>
      <aside>
        {older ? (
          <>
            <h3>{older.title}</h3>
            <p>
              Restore into your working draft, then save a new cut. Locked
              images cannot be replaced.
            </p>
            <fieldset disabled={!d.edit}>
              <button onClick={() => d.change(older)}>
                Restore entire cut
              </button>
              {older.panels.map((p) => (
                <div key={p.id} className="vp-note">
                  <Picture id={p.asset_id} world={d.world} alt={p.title} />
                  <h3>{p.title}</h3>
                  <p>{p.description}</p>
                  <p>{p.dialogue}</p>
                  <button
                    onClick={() => {
                      try {
                        d.change(restorePart(b, older, p, d.script));
                      } catch (e) {
                        alert((e as Error).message);
                        return;
                      }
                      d.pick(p.id);
                      d.go("story");
                    }}
                  >
                    Restore panel
                  </button>
                </div>
              ))}
              {older.pages.map((p) => (
                <button
                  key={p.id}
                  onClick={() => {
                    try {
                      d.change(restorePart(b, older, p, d.script));
                    } catch (e) {
                      alert((e as Error).message);
                      return;
                    }
                    d.choose(p.id);
                    d.go(p.vertical ? "strip" : "canvas");
                  }}
                >
                  Restore {p.title}
                </button>
              ))}
            </fieldset>
          </>
        ) : (
          <p>
            Inspect a revision to restore a panel, page or the complete board.
          </p>
        )}
        {d.world.can.approve && (
          <button
            disabled={d.dirty}
            onClick={() => {
              if (confirm("Archive this project?"))
                void d.action(async () => {
                  await architectFetch(d.path + "/review", {
                    method: "POST",
                    body: JSON.stringify({
                      version: s.project.version,
                      action: "archive",
                    }),
                  });
                  router.push(`/universes/${d.world.id}/visual`);
                });
            }}
          >
            Archive project
          </button>
        )}
      </aside>
    </div>
  );
}
