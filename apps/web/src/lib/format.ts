import type { components } from "@narrato/contracts";

type ActivityItem = components["schemas"]["ActivityItem"];

export function formatDate(value: string): string {
  return new Intl.DateTimeFormat("en", {
    month: "short",
    day: "numeric",
    year: "numeric",
  }).format(new Date(value));
}

export function formatRelativeTime(value: string, now = Date.now()): string {
  const elapsedSeconds = (new Date(value).getTime() - now) / 1000;
  if (!Number.isFinite(elapsedSeconds)) return "Date unavailable";

  const formatter = new Intl.RelativeTimeFormat("en", { numeric: "auto" });
  const units: Array<[number, Intl.RelativeTimeFormatUnit]> = [
    [60, "second"],
    [60, "minute"],
    [24, "hour"],
    [7, "day"],
    [4.345, "week"],
    [12, "month"],
    [Number.POSITIVE_INFINITY, "year"],
  ];

  let valueInUnit = elapsedSeconds;
  for (const [limit, unit] of units) {
    if (Math.abs(valueInUnit) < limit) {
      return formatter.format(Math.round(valueInUnit), unit);
    }
    valueInUnit /= limit;
  }

  return formatter.format(Math.round(valueInUnit), "year");
}

function text(value: unknown, fallback: string) {
  return typeof value === "string" && value.trim() ? value : fallback;
}

export function activitySentence(activity: ActivityItem): string {
  const meta = activity.metadata;
  switch (activity.action) {
    case "universe.created":
      return `created universe ${text(meta.name, "a universe")}`;
    case "organization.created":
      return `founded the studio ${text(meta.name, "")}`.trim();
    case "organization.updated":
      return "updated the studio profile";
    case "member.invited":
      return `invited ${text(meta.email, "a collaborator")} as ${text(meta.role_name ?? meta.role, "a member")}`;
    case "invitation.accepted":
      return `joined the studio as ${text(meta.role_name ?? meta.role, "a member")}`;
    case "invitation.declined":
      return "declined an invitation";
    case "invitation.revoked":
      return `revoked the invitation for ${text(meta.email, "a collaborator")}`;
    case "invitation.resent":
      return `resent the invitation for ${text(meta.email, "a collaborator")}`;
    case "member.role_changed":
      return `changed ${text(meta.member_name, "a member")}'s role from ${text(meta.from_name ?? meta.from, "a previous role")} to ${text(meta.to_name ?? meta.to, "a new role")}`;
    case "member.removed":
      return `removed ${text(meta.member_name, "a member")} from the studio`;
    default:
      return activity.action.replaceAll(".", " ").replaceAll("_", " ");
  }
}
