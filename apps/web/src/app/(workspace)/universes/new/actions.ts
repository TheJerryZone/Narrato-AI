"use server";

import type { UniverseCreate, UniverseGenre, UniverseType } from "@narrato/contracts";
import { redirect } from "next/navigation";
import { createUniverse } from "@/lib/api/data";
import { ApiError } from "@/lib/api/errors";
import { mapApiErrorToFormState } from "@/lib/api/form-errors";
import type { UniverseFormState } from "@/lib/api/form-errors";
import { getWorkspaceContext } from "@/lib/workspace-context";
import {
  isAuthenticationExpired,
  sessionExpiryHref,
} from "@/lib/auth/session-expiry";

function formValue(formData: FormData, key: string): string {
  const value = formData.get(key);
  return typeof value === "string" ? value : "";
}

export async function createUniverseAction(
  _previousState: UniverseFormState,
  formData: FormData,
): Promise<UniverseFormState> {
  const values = {
    name: formValue(formData, "name"),
    description: formValue(formData, "description"),
    genre: formValue(formData, "genre"),
    universe_type: formValue(formData, "universe_type"),
    primary_language: formValue(formData, "primary_language"),
    workspace_id: formValue(formData, "workspace_id"),
  };
  let context: Awaited<ReturnType<typeof getWorkspaceContext>>;
  try {
    context = await getWorkspaceContext();
  } catch (error) {
    if (isAuthenticationExpired(error)) {
      redirect(sessionExpiryHref("/universes/new"));
    }
    throw error;
  }

  const workspaceId =
    values.workspace_id ||
    (context.status === "ready" ? context.workspace.id : undefined);
  if (!workspaceId) {
    redirect("/organization/new");
  }

  const tagline = formValue(formData, "tagline").trim();
  const customGenre = formValue(formData, "custom_genre").trim();
  const worldConfig = formValue(formData, "world_configuration").trim();
  const coreConcept = formValue(formData, "core_concept").trim();
  const centralConflict = formValue(formData, "central_conflict").trim();
  const definingRules = formValue(formData, "defining_rules").trim();
  const calendarName = formValue(formData, "calendar_name").trim();
  const timeUnitLabel = formValue(formData, "time_unit_label").trim();

  const settingsPayload: Record<string, unknown> = {};
  if (worldConfig) settingsPayload.world_configuration = worldConfig;
  if (coreConcept) settingsPayload.core_concept = coreConcept;
  if (centralConflict) settingsPayload.central_conflict = centralConflict;
  if (definingRules) settingsPayload.defining_rules = definingRules;
  if (calendarName) settingsPayload.calendar_name = calendarName;
  if (timeUnitLabel) settingsPayload.time_unit_label = timeUnitLabel;

  const body: UniverseCreate = {
    name: values.name.trim(),
    description: values.description.trim() || null,
    genre: values.genre as UniverseGenre,
    universe_type: values.universe_type as UniverseType,
    primary_language: values.primary_language,
    ...(tagline ? { tagline } : {}),
    ...(customGenre ? { custom_genre: customGenre } : {}),
    ...(Object.keys(settingsPayload).length > 0
      ? { settings: settingsPayload }
      : {}),
  };

  let universe: Awaited<ReturnType<typeof createUniverse>>;
  try {
    universe = await createUniverse(workspaceId, body);
  } catch (error) {
    if (isAuthenticationExpired(error)) {
      redirect(sessionExpiryHref("/universes/new"));
    }
    if (!(error instanceof ApiError)) throw error;
    return {
      ...mapApiErrorToFormState(error),
      values,
    };
  }
  redirect(`/universes/${universe.id}`);
}
