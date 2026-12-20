"use client";

import { ArrowLeft, ArrowRight, LoaderCircle } from "lucide-react";
import { useActionState, useState } from "react";
import { createUniverseAction } from "@/app/(workspace)/universes/new/actions";
import {
  GENRE_LABELS,
  PRIMARY_LANGUAGES,
  UNIVERSE_GENRES,
  UNIVERSE_TYPE_OPTIONS,
  UNIVERSE_TYPES,
} from "@/lib/universe-options";
import {
  type UniverseField,
  type UniverseFormState,
} from "@/lib/api/form-errors";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";

const initialState: UniverseFormState = { fieldErrors: {} };

export function UniverseForm({
  workspaceId,
  initialState: formState = initialState,
}: {
  workspaceId: string;
  initialState?: UniverseFormState;
}) {
  const [state, formAction, pending] = useActionState(
    createUniverseAction,
    formState,
  );
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [genre, setGenre] =
    useState<(typeof UNIVERSE_GENRES)[number]>(UNIVERSE_GENRES[0]);
  const [universeType, setUniverseType] =
    useState<(typeof UNIVERSE_TYPES)[number]>(UNIVERSE_TYPES[0]);
  const [primaryLanguage, setPrimaryLanguage] = useState<string>(
    PRIMARY_LANGUAGES[0].tag,
  );
  const fieldError = (field: UniverseField) => state.fieldErrors[field];

  return (
    <form
      action={formAction}
      className="space-y-7"
      onReset={(event) => event.preventDefault()}
    >
      <input type="hidden" name="workspace_id" value={workspaceId} />
      {state.formError && (
        <Alert variant="error">
          <p>{state.formError}</p>
          {state.requestId && (
            <p className="mt-1 font-mono text-xs">Request ID: {state.requestId}</p>
          )}
        </Alert>
      )}
      <Field
        id="name"
        label="Universe name"
        hint="Choose a clear name for the world you want to build."
        error={fieldError("name")}
      >
        {({ id, describedBy, invalid }) => (
          <Input
            id={id}
            name="name"
            value={name}
            onChange={(event) => setName(event.target.value)}
            maxLength={160}
            placeholder="e.g. The Glass Meridian"
            autoComplete="off"
            aria-describedby={describedBy}
            aria-invalid={invalid}
          />
        )}
      </Field>
      <Field
        id="description"
        label="Description"
        hint="A short orientation for collaborators. You can expand this later."
        error={fieldError("description")}
      >
        {({ id, describedBy, invalid }) => (
          <div>
            <Textarea
              id={id}
              name="description"
              value={description}
              onChange={(event) => setDescription(event.target.value)}
              maxLength={5000}
              placeholder="What makes this universe distinct?"
              aria-describedby={describedBy}
              aria-invalid={invalid}
            />
            <p
              className="mt-2 text-right text-xs text-silver-500"
              aria-live="polite"
            >
              {description.length} / 5000
            </p>
          </div>
        )}
      </Field>
      <Field
        id="genre"
        label="Primary genre"
        hint="Choose the closest fit. This can be changed later."
        error={fieldError("genre")}
      >
        {({ id, describedBy, invalid }) => (
          <Select
            id={id}
            name="genre"
            value={genre}
            onChange={(event) =>
              setGenre(event.target.value as (typeof UNIVERSE_GENRES)[number])
            }
            aria-describedby={describedBy}
            aria-invalid={invalid}
          >
            {UNIVERSE_GENRES.map((genre) => (
              <option value={genre} key={genre}>
                {GENRE_LABELS[genre]}
              </option>
            ))}
          </Select>
        )}
      </Field>
      <fieldset
        aria-describedby={fieldError("universe_type") ? "universe_type-error" : undefined}
        aria-invalid={Boolean(fieldError("universe_type"))}
      >
        <legend className="text-sm font-medium text-silver-200">
          Universe type
        </legend>
        <p className="mt-1 text-xs leading-5 text-silver-400">
          Choose how this universe relates to other creative work.
        </p>
        <div className="mt-3 grid gap-3 sm:grid-cols-2">
          {UNIVERSE_TYPES.map((type) => {
            const option = UNIVERSE_TYPE_OPTIONS[type];
            return (
              <label
                className="group flex cursor-pointer gap-3 rounded-xl border border-white/[0.08] bg-ink-900/70 p-4 transition has-[:checked]:border-electric-300/40 has-[:checked]:bg-electric-500/[0.08] hover:border-white/15"
                key={type}
              >
                <input
                  className="sr-only"
                  type="radio"
                  name="universe_type"
                  value={type}
                  checked={universeType === type}
                  onChange={() => setUniverseType(type)}
                />
                <span className="mt-0.5 grid size-4 shrink-0 place-items-center rounded-full border border-white/20 after:size-1.5 after:scale-0 after:rounded-full after:bg-electric-300 after:transition group-has-[:checked]:border-electric-300 group-has-[:checked]:after:scale-100" />
                <span>
                  <span className="block text-sm font-medium text-silver-100">
                    {option.label}
                  </span>
                  <span className="mt-1 block text-xs leading-5 text-silver-400">
                    {option.description}
                  </span>
                </span>
              </label>
            );
          })}
        </div>
        {fieldError("universe_type") && (
          <p id="universe_type-error" className="mt-2 text-xs text-danger">
            {fieldError("universe_type")}
          </p>
        )}
      </fieldset>
      <Field
        id="primary_language"
        label="Primary language"
        hint="The main language used in this universe."
        error={fieldError("primary_language")}
      >
        {({ id, describedBy, invalid }) => (
          <Select
            id={id}
            name="primary_language"
            value={primaryLanguage}
            onChange={(event) => setPrimaryLanguage(event.target.value)}
            aria-describedby={describedBy}
            aria-invalid={invalid}
          >
            {PRIMARY_LANGUAGES.map((language) => (
              <option value={language.tag} key={language.tag}>
                {language.label}
              </option>
            ))}
          </Select>
        )}
      </Field>

      <details className="rounded-2xl border border-white/[0.08] bg-ink-900/50 p-5" open>
        <summary className="cursor-pointer font-mono text-[11px] tracking-[0.2em] text-electric-300 uppercase">
          Birth of a Universe — Cosmology & Creative Foundation (optional)
        </summary>
        <div className="mt-5 space-y-5">
          <div className="grid gap-4 sm:grid-cols-2">
            <Field id="tagline" label="Tagline" hint="One evocative line capturing the world's promise.">
              {({ id }) => (
                <Input id={id} name="tagline" maxLength={200} placeholder="e.g. Where tides remember the dead" />
              )}
            </Field>
            <Field id="custom_genre" label="Original / hybrid genre label" hint="Define a completely original genre if you wish.">
              {({ id }) => (
                <Input id={id} name="custom_genre" maxLength={80} placeholder="e.g. Pelagic Mythpunk" />
              )}
            </Field>
          </div>

          <Field id="world_configuration" label="World configuration" hint="Choose the cosmological scale of this universe.">
            {({ id }) => (
              <Select id={id} name="world_configuration" defaultValue="">
                <option value="">Choose later...</option>
                <option value="single_planet">Single planet</option>
                <option value="multiple_planets">Multiple planets</option>
                <option value="multiple_dimensions">Multiple dimensions</option>
                <option value="galaxy">Entire galaxy</option>
                <option value="parallel_realities">Parallel realities</option>
                <option value="abstract">Abstract fictional world</option>
                <option value="custom">Custom configuration</option>
              </Select>
            )}
          </Field>

          <Field id="core_concept" label="Core concept" hint="What makes this world unmistakably different?">
            {({ id }) => (
              <Textarea id={id} name="core_concept" rows={2} maxLength={4000} placeholder="The foundational premise..." />
            )}
          </Field>

          <div className="grid gap-4 sm:grid-cols-2">
            <Field id="central_conflict" label="Central conflict" hint="The enduring tension driving stories here.">
              {({ id }) => (
                <Textarea id={id} name="central_conflict" rows={2} maxLength={2000} placeholder="What forces collide?" />
              )}
            </Field>
            <Field id="defining_rules" label="Defining rules" hint="What laws or constraints govern reality?">
              {({ id }) => (
                <Textarea id={id} name="defining_rules" rows={2} maxLength={2000} placeholder="Physics, magic, or social axioms..." />
              )}
            </Field>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <Field id="calendar_name" label="Fictional calendar name" hint="Used to order your Chronicle timeline.">
              {({ id }) => (
                <Input id={id} name="calendar_name" maxLength={80} placeholder="Standard reckoning" />
              )}
            </Field>
            <Field id="time_unit_label" label="Time unit" hint="e.g. year, cycle, tide, age.">
              {({ id }) => (
                <Input id={id} name="time_unit_label" maxLength={40} placeholder="year" />
              )}
            </Field>
          </div>
        </div>
      </details>

      <div className="flex flex-col-reverse gap-3 border-t border-white/[0.06] pt-5 sm:flex-row sm:justify-between">
        <Button href="/universes" variant="ghost">
          <ArrowLeft size={15} aria-hidden="true" />
          Cancel
        </Button>
        <Button type="submit" disabled={pending}>
          {pending ? (
            <>
              <LoaderCircle size={16} className="animate-spin" aria-hidden="true" />
              Creating universe
            </>
          ) : (
            <>
              Create universe
              <ArrowRight size={15} aria-hidden="true" />
            </>
          )}
        </Button>
      </div>
    </form>
  );
}
