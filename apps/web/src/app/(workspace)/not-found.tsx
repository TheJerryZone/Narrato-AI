import { EmptyState } from "@/components/ui/empty-state";

export default function WorkspaceNotFound() {
  return (
    <div className="page-shell flex min-h-[70vh] items-center justify-center">
      <EmptyState
        eyebrow="Not found"
        title="That universe is not available"
        description="It may have been removed, or it may belong to another workspace."
        href="/universes"
        actionLabel="Back to universes"
      />
    </div>
  );
}
