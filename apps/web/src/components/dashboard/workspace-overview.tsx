import { Building2, Clock3, Layers2 } from "lucide-react";
import type { ActivityItem } from "@narrato/contracts";
import type { ReactNode } from "react";
import type { ReadyWorkspaceContext } from "@/lib/workspace-context";
import { formatRelativeTime } from "@/lib/format";
import { Surface } from "@/components/ui/surface";

export function WorkspaceOverview({
  context,
  universeTotal,
  latestActivity,
}: {
  context: ReadyWorkspaceContext;
  universeTotal: number;
  latestActivity?: ActivityItem;
}) {
  return (
    <Surface title="Workspace activity">
      <div className="space-y-5">
        <OverviewRow
          icon={<Layers2 size={15} />}
          label="Universes"
          value={String(universeTotal)}
        />
        <OverviewRow
          icon={<Building2 size={15} />}
          label="Workspace"
          value={context.workspace.name}
          detail={context.organization.name}
        />
        <OverviewRow
          icon={<Clock3 size={15} />}
          label="Last activity"
          value={
            latestActivity
              ? formatRelativeTime(latestActivity.created_at)
              : "No activity recorded yet"
          }
        />
      </div>
    </Surface>
  );
}

function OverviewRow({
  icon,
  label,
  value,
  detail,
}: {
  icon: ReactNode;
  label: string;
  value: string;
  detail?: string;
}) {
  return (
    <div className="flex items-start gap-3">
      <span className="mt-0.5 text-silver-500" aria-hidden="true">
        {icon}
      </span>
      <div className="min-w-0 flex-1">
        <p className="text-xs text-silver-500">{label}</p>
        <p className="mt-1 truncate text-sm font-medium text-silver-200">
          {value}
        </p>
        {detail && <p className="mt-0.5 truncate text-xs text-silver-500">{detail}</p>}
      </div>
    </div>
  );
}
