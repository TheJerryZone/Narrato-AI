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

export function activitySentence(activity: ActivityItem): string {
  if (activity.action === "universe.created") {
    const name = activity.metadata.name;
    return `created universe ${typeof name === "string" ? name : "a universe"}`;
  }

  return activity.action.replaceAll(".", " ");
}
