"use server";

import type { UniverseCreate, UniverseGenre, UniverseType } from "@narrato/contracts";
import { redirect } from "next/navigation";
import { createUniverse } from "@/lib/api/data";
import { ApiError } from "@/lib/api/errors";
import { mapApiErrorToFormState } from "@/lib/api/form-errors";
import type { UniverseFormState } from "@/lib/api/form-errors";
import { getWorkspaceContext } from "@/lib/workspace-context";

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
  };
  const context = await getWorkspaceContext();

  if (context.status !== "ready") {
    return {
      fieldErrors: {},
      formError: "Your workspace is not configured. Run make seed and try again.",
      values,
    };
  }

  const body: UniverseCreate = {
    name: values.name.trim(),
    description: values.description.trim() || null,
    genre: values.genre as UniverseGenre,
    universe_type: values.universe_type as UniverseType,
    primary_language: values.primary_language,
  };

  let universe: Awaited<ReturnType<typeof createUniverse>>;
  try {
    universe = await createUniverse(context.workspace.id, body);
  } catch (error) {
    if (!(error instanceof ApiError)) throw error;
    return {
      ...mapApiErrorToFormState(error),
      values,
    };
  }
  redirect(`/universes/${universe.id}`);
}
