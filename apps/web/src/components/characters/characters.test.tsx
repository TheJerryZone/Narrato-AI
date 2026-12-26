import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { SuggestionRead } from "@/components/architect/architect-client";
import { Proposal } from "@/components/characters/assistant";
import type { CharacterDossier, FindingRead } from "@/components/characters/characters-client";
import { profileChanges } from "@/components/characters/evolution-arc";
import { StudioProvider, type Studio } from "@/components/characters/kit";
import { Finding } from "@/components/characters/identity-guardian";
import { MemoryVault } from "@/components/characters/memory-vault";

const memory = {
  id: "m1", version: 4, origin: "human", title: "The bridge", content: "She pushed him.", category: "secret",
  truth_status: "secret", actual_truth: null, emotional_impact: null, sort_key: null, display_date: null,
  event_entity_id: null, location_entity_id: null, created_at: "2026-01-01T00:00:00Z", updated_at: "2026-01-01T00:00:00Z",
};

function studio(can: Partial<Studio["can"]> = {}): Studio {
  return {
    universeId: "u1",
    dossier: { entity: { id: "c1", name: "Ira" }, memories: [memory] } as unknown as CharacterDossier,
    cast: [], entities: [], suggestions: [],
    ai: { available: false } as Studio["ai"],
    can: { create: true, edit: true, approve: true, upload: true, ...can },
    refresh: vi.fn().mockResolvedValue(undefined),
  };
}

function reply(status: number, body: unknown) {
  const fetchMock = vi.fn().mockResolvedValue(new Response(JSON.stringify(body), { status }));
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

afterEach(() => vi.unstubAllGlobals());

describe("MemoryVault", () => {
  it("keeps a secret covered until it is revealed", async () => {
    render(<StudioProvider value={studio()}><MemoryVault /></StudioProvider>);
    expect(screen.queryByText("She pushed him.")).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Reveal the secret" }));
    expect(screen.getByText("She pushed him.")).toBeInTheDocument();
  });

  it("sends the loaded version and explains a concurrent edit", async () => {
    const fetchMock = reply(409, { error: { code: "version_conflict", message: "stale" } });
    render(<StudioProvider value={studio()}><MemoryVault /></StudioProvider>);
    await userEvent.click(screen.getByRole("button", { name: "Edit" }));
    await userEvent.click(screen.getByRole("button", { name: "Save" }));
    expect(await screen.findByText(/Someone else changed this/)).toBeInTheDocument();
    expect(JSON.parse(fetchMock.mock.calls[0][1].body).expected_version).toBe(4);
  });

  it("offers no writing controls to a reader", () => {
    render(<StudioProvider value={studio({ create: false, edit: false, approve: false })}><MemoryVault /></StudioProvider>);
    expect(screen.queryByRole("button", { name: "Add memory" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Edit" })).not.toBeInTheDocument();
  });
});

describe("Finding", () => {
  const finding = { id: "f1", area: "age", severity: "high", summary: "Two ages", status: "open", evidence: [], explanations: [], correction: null, proposed_change: null, resolution_note: null } as unknown as FindingRead;

  it.each([[true, 1], [false, 0]])("offers resolution only with approval rights (%s)", (approve, count) => {
    render(<StudioProvider value={studio({ approve })}><ul><Finding finding={finding} onResolved={vi.fn()} /></ul></StudioProvider>);
    expect(screen.queryAllByRole("button", { name: "Dismiss" })).toHaveLength(count);
  });
});

describe("Proposal", () => {
  const suggestion = {
    id: "s1", kind: "create_memory", rationale: null,
    payload: { character_id: "c1", memory: { title: "A debt", content: "He owes her.", truth_status: "ai_suggestion" } },
  } as unknown as SuggestionRead;

  it("saves nothing until it is accepted", async () => {
    const fetchMock = reply(200, suggestion);
    const onDone = vi.fn().mockResolvedValue(undefined);
    render(<Proposal universeId="u1" suggestion={suggestion} canApprove onDone={onDone} />);
    expect(fetchMock).not.toHaveBeenCalled();
    await userEvent.click(screen.getByRole("button", { name: "Accept as draft" }));
    await waitFor(() => expect(onDone).toHaveBeenCalled());
    expect(fetchMock.mock.calls[0][0]).toContain("/ai/suggestions/s1/approve");
  });

  it("cannot be accepted without approval rights", () => {
    render(<Proposal universeId="u1" suggestion={suggestion} canApprove={false} onDone={vi.fn()} />);
    expect(screen.queryByRole("button")).not.toBeInTheDocument();
  });
});

describe("profileChanges", () => {
  it("lists only what differs", () => {
    expect(profileChanges({ identity: { age: "17", hair: "Black" } }, { identity: { age: "31", hair: "Black" } })).toEqual([{ label: "Age", before: "17", after: "31" }]);
  });
});
