"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { architectFetch } from "../architect/architect-client";
import { addClip, clip, LIMIT, type Asset, type Schema, type Studio as Motion } from "../motion/reel";
import { Choices, Field, Select } from "../visual/fields";
import { assetUrl, audioUrl, people, send, type Desk } from "./desk";
import { measure, toReel, working, type Studio } from "./mix";

type Voice = Schema["VoiceRead"];
type Profile = Schema["VoiceProfileRead"];
const languages: Record<string, string> = {
  "en-US": "English (US)",
  "en-GB": "English (UK)",
  "ja-JP": "Japanese",
  "ko-KR": "Korean",
  "zh-CN": "Chinese (Mandarin)",
  "es-ES": "Spanish",
  "fr-FR": "French",
  "de-DE": "German",
  "hi-IN": "Hindi",
  "pt-BR": "Portuguese (Brazil)",
};

export function Voices({ d }: { d: Desk }) {
  const cast = people(d.world);
  const heard = new Set(d.studio.lines.map((l) => l.character_id));
  const sorted = [...cast].sort((a, b) => Number(heard.has(b.id)) - Number(heard.has(a.id)));
  const [who, pick] = useState("");
  const saved = d.studio.profiles.find((p) => (p.character_id ?? "") === who);
  const named = (id: string) =>
    d.studio.profiles.find((p) => (p.character_id ?? "") === id)?.voice_name ?? "no voice";
  return (
    <>
      <p>A saved voice is used for this speaker in every sound project in this universe.</p>
      <Select
        label="Speaker"
        value={who}
        empty={`Narrator · ${named("")}`}
        items={sorted.map((c) => ({ id: c.id, name: `${c.name} · ${named(c.id)}` }))}
        set={pick}
      />
      {d.studio.speech.configured ? (
        <VoiceForm key={who + (saved?.id ?? "")} d={d} who={who} saved={saved} />
      ) : (
        <p role="status">
          Voice generation is not set up. Add GEMINI_API_KEY and set
          AI_DEFAULT_PROVIDER=gemini on the API server to choose voices.
        </p>
      )}
    </>
  );
}
function VoiceForm({ d, who, saved }: { d: Desk; who: string; saved?: Profile }) {
  const [form, set] = useState({
    voice: saved?.voice ?? "",
    voice_name: saved?.voice_name ?? "",
    language: saved?.language ?? "en-US",
    delivery: saved?.delivery ?? "",
    pace: saved?.pace ?? "natural",
    pitch: saved?.pitch ?? "natural",
  });
  const [gender, choose] = useState("");
  const [search, look] = useState("");
  const [voices, list] = useState<Voice[] | null>(null);
  const [error, fail] = useState("");
  const [text, say] = useState("The night is quiet, but it will not stay that way.");
  useEffect(() => {
    let live = true;
    const timer = setTimeout(() => {
      const query = new URLSearchParams({ language: form.language, gender, search });
      architectFetch<Voice[]>(`${d.root}/sound/voices?${query}`)
        .then((v) => {
          if (!live) return;
          list(v);
          fail("");
        })
        .catch((e: Error) => live && fail(e.message));
    }, 350);
    return () => {
      live = false;
      clearTimeout(timer);
    };
  }, [d.root, form.language, gender, search]);
  const dirty =
    !saved || (Object.keys(form) as (keyof typeof form)[]).some((k) => form[k] !== (saved[k] ?? ""));
  const preview = d.studio.previews.find((p) => (p.character_id ?? "") === who);
  const chosen = voices?.find((v) => v.id === form.voice);
  const options = (voices ?? []).map((v) => ({
    id: v.id,
    name: [v.name, v.gender, v.accent].filter(Boolean).join(" · "),
  }));
  if (form.voice && !chosen) options.unshift({ id: form.voice, name: form.voice_name });
  return (
    <>
      {error && <p role="alert">{error}</p>}
      <fieldset className="ss-grid" disabled={!d.edit}>
        <Select
          label="Language"
          value={form.language}
          items={Object.entries(languages).map(([id, name]) => ({ id, name }))}
          set={(language) => set({ ...form, language })}
        />
        <Select
          label="Voice type"
          empty="Any"
          value={gender}
          items={["female", "male", "neutral"].map((id) => ({ id, name: id }))}
          set={choose}
        />
        <Field label="Search voices" value={search} set={look} />
        <Select
          label={voices ? `Voice (${voices.length} shown)` : "Voice (loading…)"}
          empty="Choose a voice…"
          value={form.voice}
          items={options}
          set={(voice) =>
            set({
              ...form,
              voice,
              voice_name: (voices?.find((v) => v.id === voice)?.name ?? voice).slice(0, 120),
            })
          }
        />
        <Field
          label="Usual delivery"
          value={form.delivery}
          set={(delivery) => delivery.length < 201 && set({ ...form, delivery })}
          options={["calm and measured", "warm", "gruff", "bright and quick", "tense"]}
        />
        <Choices
          label="Pace"
          value={form.pace}
          list={["slow", "natural", "fast"]}
          set={(v) => set({ ...form, pace: v as Profile["pace"] & string })}
        />
        <Choices
          label="Pitch"
          value={form.pitch}
          list={["low", "natural", "high"]}
          set={(v) => set({ ...form, pitch: v as Profile["pitch"] & string })}
        />
      </fieldset>
      {chosen?.description && <p>{chosen.description}</p>}
      <p>Pace and pitch are given to the voice as direction, so results vary a little.</p>
      {d.edit && (
        <>
          <div className="vp-tools">
            <button
              className="vp-main"
              disabled={!form.voice || !dirty}
              onClick={() =>
                void d.action(async () => {
                  await send(
                    `${d.root}/sound/profiles`,
                    { character_id: who || null, ...form },
                    "PUT",
                  );
                }, true)
              }
            >
              Save voice
            </button>
          </div>
          <Field label="Preview line" value={text} set={(v) => v.length < 301 && say(v)} />
          <div className="vp-tools">
            <button
              disabled={dirty || !text.trim() || (preview && working(preview))}
              onClick={() =>
                void d.action(async () => {
                  await send(`${d.root}/sound/profiles/preview`, {
                    character_id: who || null,
                    text,
                  });
                }, true)
              }
            >
              {preview && working(preview) ? "Preparing preview…" : "Preview voice"}
            </button>
          </div>
        </>
      )}
      {preview?.error && preview.status !== "ready" && <p>{preview.error}</p>}
      {preview?.status === "ready" && (
        <audio key={preview.id} controls src={audioUrl(d, preview.id)} aria-label="Voice preview" />
      )}
    </>
  );
}

export function Library({ d, kind }: { d: Desk; kind: "sound" | "music" }) {
  const stored = kind === "sound" ? "sound_effect" : "music";
  const files = d.assets.filter(
    (a) =>
      a.content_type.startsWith("audio/") && (a.kind === stored || a.kind === "other"),
  );
  async function place(id: string, title: string) {
    const at = Math.min(d.transport.time, LIMIT - 1000);
    const length = Math.max(40, Math.min(LIMIT - at, await measure(assetUrl(d, id))));
    const c = clip(title, at, length, {
      asset_id: id,
      volume: kind === "music" ? 0.4 : 0.8,
      fade_out: kind === "music" ? Math.min(1000, length) : 0,
    });
    d.change(addClip(d.reel, kind, c));
    d.select(c.id);
  }
  function add(file: File) {
    void d.action(async () => {
      if (file.size > 60 * 1024 * 1024) throw Error("Choose a file up to 60 MiB.");
      const data = new FormData();
      data.set("file", file);
      data.set("kind", stored);
      data.set("title", file.name.replace(/\.[^.]+$/, "").slice(0, 160));
      await architectFetch<Asset>(`${d.root}/assets`, { method: "POST", body: data });
    }, true);
  }
  return (
    <>
      {d.edit && d.upload && (
        <label>
          Import {kind === "music" ? "music" : "a sound effect"} (MP3, WAV or OGG, 60 MiB)
          <input
            type="file"
            accept="audio/mpeg,audio/wav,audio/ogg"
            onChange={(e) => {
              const file = e.target.files?.[0];
              if (file) add(file);
              e.target.value = "";
            }}
          />
        </label>
      )}
      {kind === "music" && (
        <p>Import music you have the rights to use. No AI music provider is connected.</p>
      )}
      <div className="ss-grid">
        {kind === "sound" &&
          d.effects.map((e) => (
            <div className="ss-cell" key={e.key}>
              <h3>{e.title}</h3>
              <audio
                controls
                preload="none"
                src={`/api/architect/${d.root}/sound/effects/${e.key}/audio`}
                aria-label={`${e.title} preview`}
              />
              <button
                aria-label={`Add ${e.title} at playhead`}
                disabled={!d.edit || (!e.asset_id && !d.upload)}
                onClick={() =>
                  void d.action(async () => {
                    const kept =
                      e.asset_id ??
                      (await send<{ asset_id: string }>(`${d.root}/sound/effects/${e.key}`))
                        .asset_id;
                    await place(kept, e.title);
                  }, !e.asset_id)
                }
              >
                Add at playhead
              </button>
            </div>
          ))}
        {files
          .filter((a) => !d.effects.some((e) => e.asset_id === a.id))
          .map((a) => {
            const title = a.title || a.original_filename;
            return (
              <div className="ss-cell" key={a.id}>
                <h3>{title}</h3>
                <audio controls preload="none" src={assetUrl(d, a.id)} aria-label={`${title} preview`} />
                <button
                  aria-label={`Add ${title} at playhead`}
                  disabled={!d.edit}
                  onClick={() => void d.action(() => place(a.id, title.slice(0, 120)))}
                >
                  Add at playhead
                </button>
              </div>
            );
          })}
      </div>
      {kind === "sound" && (
        <p>The built-in effects are simple synthesised sounds. Import recordings for finished work.</p>
      )}
      {kind === "music" && !files.length && <p>No music imported yet.</p>}
    </>
  );
}

export function Animation({ d }: { d: Desk }) {
  const { project } = d.studio;
  const [reel, choose] = useState(project.animation_id ?? "");
  const [found, load] = useState<Motion | null>(null);
  const [shot, pick] = useState("");
  const [captions, caption] = useState(false);
  const [sent, tell] = useState("");
  const [error, fail] = useState("");
  useEffect(() => {
    if (!reel) return;
    let live = true;
    architectFetch<Motion>(`${d.root}/motion/${reel}`)
      .then((m) => live && load(m))
      .catch((e: Error) => live && fail(e.message));
    return () => {
      live = false;
    };
  }, [d.root, reel, sent]);
  const current = found?.project.id === reel ? found : null;
  const link = `/universes/${d.world.id}/motion/${reel}`;
  return (
    <>
      <p>
        Send the saved timeline to an animation. Sending again replaces only the audio
        that came from this project.
      </p>
      {error && <p role="alert">{error}</p>}
      <div className="ss-grid">
        <Select
          label="Animation"
          empty="Choose…"
          value={reel}
          items={d.reels
            .filter((r) => !r.archived_at)
            .map((r) => ({ id: r.id, name: r.title }))}
          set={(id) => {
            choose(id);
            pick("");
            tell("");
            fail("");
          }}
        />
        <Select
          label="Start at"
          empty="Beginning of the animation"
          value={shot}
          items={(current?.reel.shots ?? []).map((s, i) => ({
            id: s.id,
            name: `${i + 1}. ${s.title}`,
          }))}
          set={pick}
        />
        <label>
          <input type="checkbox" checked={captions} onChange={(e) => caption(e.target.checked)} />{" "}
          Show dialogue as captions
        </label>
      </div>
      {!d.reels.length && (
        <Link href={`/universes/${d.world.id}/motion`}>Create an animation first →</Link>
      )}
      {d.dirty && <p>Save the timeline before sending it.</p>}
      <div className="vp-tools">
        <button
          className="vp-main"
          disabled={!d.edit || !current || d.dirty}
          onClick={() =>
            void d.action(async () => {
              const done = await send<Schema["Attached"]>(`${d.path}/attach`, {
                version: project.version,
                animation_id: reel,
                animation_version: current!.project.version,
                shot_id: shot || null,
                captions,
              });
              tell(`${done.clips} clips sent. Saved as animation version ${done.animation_version}.`);
            }, true)
          }
        >
          Send to animation
        </button>
        {(sent || project.animation_id === reel) && reel && (
          <Link href={link}>Open the animation →</Link>
        )}
      </div>
      {sent && <p role="status">{sent}</p>}
      <p>
        Lip-sync is not available: no lip-sync provider is connected, so characters’ mouths
        will not follow the dialogue.
      </p>
    </>
  );
}

export function Output({ d }: { d: Desk }) {
  const { project, cuts } = d.studio;
  const some = d.studio.mix.tracks.some((t) => !t.hidden && t.clips.length);
  return (
    <>
      <h3>Export</h3>
      {d.dirty && <p>Exports use the last saved version, not your unsaved changes.</p>}
      {some ? (
        <div className="vp-tools">
          {["mp3", "wav"].map((kind) => (
            <a key={kind} href={`/api/architect/${d.path}/export?kind=${kind}`} download>
              Download {kind.toUpperCase()}
            </a>
          ))}
        </div>
      ) : (
        <p>Add audio to the timeline and save it to export.</p>
      )}
      <h3>Saved versions</h3>
      {cuts.map((c) => (
        <div className="vp-row" key={c.version}>
          <span>
            v{c.version} · {c.note} · {new Date(c.created_at).toLocaleString()}
          </span>
          {d.edit && c.version !== project.version && (
            <button
              onClick={() =>
                void d.action(async () => {
                  const old = await architectFetch<Studio["mix"]>(`${d.path}/cuts/${c.version}`);
                  d.change(toReel(old));
                })
              }
            >
              Load into timeline
            </button>
          )}
        </div>
      ))}
    </>
  );
}
