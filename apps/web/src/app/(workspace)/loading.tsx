import { Skeleton } from "@/components/ui/skeleton";

export default function WorkspaceLoading() {
  return (
    <div className="page-shell space-y-6" aria-label="Loading Narrato">
      <Skeleton className="h-6 w-40" />
      <Skeleton className="h-40 w-full rounded-[14px]" />
      <div className="grid gap-6 xl:grid-cols-12">
        <Skeleton className="h-72 xl:col-span-8" />
        <Skeleton className="h-72 xl:col-span-4" />
        <Skeleton className="h-72 xl:col-span-8" />
        <Skeleton className="h-72 xl:col-span-4" />
      </div>
    </div>
  );
}
