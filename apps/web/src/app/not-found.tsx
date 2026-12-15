import { EmptyState } from "@/components/ui/empty-state";

export default function NotFound() {
  return (
    <main className="page-shell flex min-h-screen items-center justify-center">
      <EmptyState
        eyebrow="404"
        title="This page does not exist"
        description="The address may be incorrect, or the page may have moved."
        href="/"
        actionLabel="Go to home"
      />
    </main>
  );
}
