export type GettingStartedStatus =
  | "complete"
  | "available"
  | "informational"
  | "later";

export interface GettingStartedItem {
  label: string;
  href?: string;
  status: GettingStartedStatus;
  phase?: string;
}

export function deriveGettingStarted(
  universeTotal: number,
): GettingStartedItem[] {
  return [
    {
      label: "Create your first universe",
      href: "/universes/new",
      status: universeTotal > 0 ? "complete" : "available",
    },
    {
      label: "Review workspace settings",
      href: "/settings",
      status: "informational",
    },
    {
      label: "Define characters",
      status: "later",
      phase: "Available in a later phase",
    },
    {
      label: "Draft a storyline",
      status: "later",
      phase: "Available in a later phase",
    },
    {
      label: "Validate canon",
      status: "later",
      phase: "Available in a later phase",
    },
  ];
}
